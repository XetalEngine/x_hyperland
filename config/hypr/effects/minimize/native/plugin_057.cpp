#include "../../../runtime/native_057.hpp"
#include "../../../runtime/visual_policy_057.hpp"
#include <hyprland/src/render/pass/RectPassElement.hpp>
// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (c) 2026 XetalEngine.
#include <hyprland/src/plugins/PluginAPI.hpp>
#include <hyprland/src/Compositor.hpp>
#include <hyprland/src/desktop/view/window/Window.hpp>
#include <hyprland/src/desktop/view/Group.hpp>
#include <hyprland/src/desktop/view/LayerSurface.hpp>
#include <hyprland/src/workspace/HLWorkspace.hpp>
#include <hyprland/src/desktop/state/WindowState.hpp>
#include <hyprland/src/desktop/state/FocusState.hpp>
#include <hyprland/src/desktop/state/GlobalWindowController.hpp>
#include <hyprland/src/desktop/state/ViewState.hpp>
#include <hyprland/src/layout/target/Target.hpp>
#include <hyprland/src/state/WorkspaceState.hpp>
#include <hyprland/src/state/MonitorState.hpp>
#include <hyprland/src/keybinds/Manager.hpp>
#include <hyprland/src/ipc/s2/S2.hpp>
#include <hyprland/src/managers/SessionLockManager.hpp>
#include <hyprland/src/managers/input/InputManager.hpp>
#include <hyprland/src/managers/fullscreen/FullscreenController.hpp>
#include <hyprland/src/managers/eventLoop/EventLoopManager.hpp>
#include <hyprland/src/config/shared/actions/ConfigActions.hpp>
#include <hyprland/src/config/ConfigValue.hpp>
#include <hyprland/src/event/EventBus.hpp>
#include <hyprland/src/pointer/PointerManager.hpp>
#include <hyprland/src/protocols/XDGShell.hpp>
#include <hyprland/src/protocols/InputCapture.hpp>
#include <hyprland/src/xwayland/XSurface.hpp>
#include <hyprland/src/render/gl/GLFramebuffer.hpp>
#include <hyprland/src/render/ElementRenderer.hpp>
#include <linux/input-event-codes.h>
#include <hyprutils/utils/ScopeGuard.hpp>
#include <fstream>
#include <filesystem>
#include <set>
#include <map>
#include "graphics_057.hpp"
#include "settings.hpp"
#include "waybar_targets.hpp"
#include "symbols.hpp"
#include "dock.hpp"
#include "icons.hpp"
#include "client_requests_057.hpp"
#include "client_policy.hpp"
#include "popup_snapshot.hpp"
#include <hyprgraphics/image/Image.hpp>
#include <drm_fourcc.h>

namespace {
using Clock=std::chrono::steady_clock;
using Rect=Minimize::Rect;
HANDLE handle;
Minimize::Settings settings;
FusionVisuals::Policy visualPolicy;
uint64_t previewHover=0;
Minimize::Graphics graphics;
bool stopping=false, mutating=false, capturing=false, effectsHidden=false;
bool tickArmed=false;
uint64_t sequence=0, requests=0, restored=0, draws=0;
SP<CEventLoopTimer> timer;
SP<Fusion057::Command> statusCommand;
std::vector<CHyprSignalListener> listeners;
std::vector<CFunctionHook*> hooks;
Minimize::ClientRequests clientRequests;
using FocusFn=Config::Actions::ActionResult (*)(PHLWINDOW);
FocusFn ordinaryFocus;
std::map<MONITORID,int> scroll;
std::map<MONITORID,Minimize::DockState> docks;
std::set<uint32_t> consumedButtons;
struct Pending { PHLWINDOWREF window; bool minimize; };
std::vector<Pending> pending;

struct Record {
    SP<Render::ITexture> previewLabel;
    std::string previewLabelText;
    uint64_t id=0;
    std::vector<PHLWINDOWREF> members;
    PHLWINDOWREF primary;
    PHLWORKSPACE original, stash;
    PHLMONITORREF monitor;
    Fullscreen::SFullscreenMode fullscreen;
    bool pinned=false, floating=false, restoring=false, settled=false;
    Rect geometry, source, target, flight;
    std::optional<Rect> barSlot;
    Vector2D snapshotScreen;
    SP<Render::IFramebuffer> snapshot;
    SP<Render::ITexture> appIcon;
    std::filesystem::file_time_type iconStamp{};
    Clock::time_point iconCheck{};
    Clock::time_point born;
    uint32_t seed=uint32_t(Clock::now().time_since_epoch().count()) ^ uint32_t(sequence*2654435761U);
    Minimize::Fire fire{seed};
    Clock::time_point lastFrame=Clock::now();
    double effectTime=0;
};
std::vector<std::shared_ptr<Record>> records;
double nowSeconds(){return std::chrono::duration<double>(Clock::now().time_since_epoch()).count();}
bool animationsEnabled(){static auto enabled=CConfigValue<Config::INTEGER>("animations:enabled");return *enabled;}

PHLWINDOW member(const Record& r) {
    if (auto w=r.primary.lock(); w && w->mapped()) return w;
    for (const auto& weak:r.members) if (auto w=weak.lock(); w && w->mapped()) return w;
    return nullptr;
}
void refreshBarSlot(Record& r) {
    r.barSlot.reset();if(!settings.waybar)return;
    auto w=member(r);auto m=r.monitor.lock();const char* runtime=std::getenv("XDG_RUNTIME_DIR");
    if(!w || !m || !runtime)return;
    const auto path=std::filesystem::path(runtime)/"hypr"/g_pCompositor->m_instanceSignature/
        ("xetal-waybar-targets-"+std::to_string(m->m_id)+".json");
    r.barSlot=Minimize::waybarTarget(path,std::format("0x{:x}",reinterpret_cast<uintptr_t>(w.get())),m->m_size.x,m->m_size.y);
}
std::shared_ptr<Record> recordFor(PHLWINDOW w) {
    for (auto& r:records) for (auto& weak:r->members) if (weak.lock()==w) return r;
    return nullptr;
}
bool online(PHLMONITOR m) {
    const auto& monitors=State::monitorState()->monitors();
    return m && !m->m_mirrorOf && std::ranges::find(monitors,m)!=monitors.end();
}
PHLMONITOR fallback() {
    auto m=Desktop::focusState()->monitor(); if(online(m))return m;
    for(auto& monitor:State::monitorState()->monitors())if(online(monitor))return monitor;
    return nullptr;
}
bool plainWaybar() { return settings.waybar && settings.effect=="none"; }
bool visible(PHLMONITOR m) {
    return !stopping && !effectsHidden && online(m) && g_pCompositor->m_sessionActive &&
        !g_pSessionLockManager->isSessionLocked() && !PROTO::inputCapture->isCaptured() &&
        (std::ranges::any_of(records,[&](const auto& r){return r->monitor.lock()==m && ((!settings.dock && !settings.waybar) || !r->settled || r->restoring);}) ||
         (settings.dock && docks.contains(m->m_id) && (docks.at(m->m_id).reveal>.002 || docks.at(m->m_id).indicator>.002)));
}
Rect rect(CBox b) {return {b.x,b.y,b.width,b.height};}
CBox box(Rect r) {return {r.x,r.y,r.w,r.h};}
Rect windowBox(PHLWINDOW w, PHLMONITOR m, bool goal=false) {
    auto b=w->geometricBox(goal?Desktop::View::IGeometric::GEOMETRIC_GOAL:Desktop::View::IGeometric::GEOMETRIC_CURRENT);
    return rect(b.addExtents(w->getFullWindowExtents()).translate(-m->m_position));
}
double progress(const Record& r) {
    static auto animations=CConfigValue<Config::INTEGER>("animations:enabled");
    if(!*animations)return 1;
    return std::clamp(std::chrono::duration<double,std::milli>(Clock::now()-r.born).count()/settings.duration,0.0,1.0);
}
Minimize::Column column(PHLMONITOR m) {
    int count=std::ranges::count_if(records,[&](const auto& r){return r->monitor.lock()==m;});
    Minimize::Column c(m->m_size.x,m->m_size.y,m->m_reservedArea.left(),m->m_reservedArea.top(),m->m_reservedArea.right(),m->m_reservedArea.bottom(),
                       settings.size,count,scroll[m->m_id],settings.rightEdge,settings.bottomToTop);
    scroll[m->m_id]=c.offset; return c;
}
Minimize::Edge dockEdge(PHLMONITOR m) {
    using Minimize::Edge;
    if(settings.dockEdge=="top")return Edge::Top;
    if(settings.dockEdge=="bottom")return Edge::Bottom;
    if(settings.dockEdge=="left")return Edge::Left;
    if(settings.dockEdge=="right")return Edge::Right;
    // Use the mapped bar on this output, including independent multi-output bars.
    for(const auto& layer:Desktop::viewState()->layers())if(layer->mapped() && layer->m_monitor==m && layer->m_namespace=="waybar"){
        const auto b=layer->logicalBox().value_or(layer->m_geometry).translate(-m->m_position);
        if(b.width>=b.height)return b.y+b.height/2<m->m_size.y/2?Edge::Bottom:Edge::Top;
        return b.x+b.width/2<m->m_size.x/2?Edge::Right:Edge::Left;
    }
    return m->m_reservedArea.bottom()>m->m_reservedArea.top()?Edge::Top:Edge::Bottom;
}
Minimize::DockLayout dockLayout(PHLMONITOR m) {
    const int count=std::ranges::count_if(records,[&](const auto& r){return r->monitor.lock()==m;});
    Minimize::DockLayout result(m->m_size.x,m->m_size.y,m->m_reservedArea.left(),m->m_reservedArea.top(),
        m->m_reservedArea.right(),m->m_reservedArea.bottom(),settings.size,count,scroll[m->m_id],dockEdge(m),settings.proximity);
    scroll[m->m_id]=result.offset;return result;
}
Rect dockSlot(PHLMONITOR m,const Record& r,int index,const Minimize::DockLayout& layout) {
    auto& state=docks[m->m_id];
    Rect result=state.slots.contains(r.id)?state.slots.at(r.id):layout.slot(index);
    const double zoom=state.zoom.contains(r.id)?state.zoom.at(r.id):1.;
    result={result.x-result.w*(zoom-1)/2,result.y-result.h*(zoom-1)*.65,result.w*zoom,result.h*zoom};
    return layout.displayed(result,state.reveal,settings.burnHide);
}
std::optional<Rect> slot(const Record& r) {
    auto m=r.monitor.lock();if(!m)return {};
    if(settings.waybar){
        if(r.barSlot)return r.barSlot;
        // The taskbar owns parked icons and input. Only the travelling window
        // is drawn by the compositor, toward this output's actual Waybar.
        for(const auto& layer:Desktop::viewState()->layers())if(layer->mapped() && layer->m_monitor==m && layer->m_namespace=="waybar"){
            const auto b=layer->logicalBox().value_or(layer->m_geometry).translate(-m->m_position);
            const double size=std::clamp(std::min(b.width,b.height),16.,48.);
            return Rect{b.x+(b.width>=b.height?b.width*.25:(b.width-size)/2),
                        b.y+(b.width>=b.height?(b.height-size)/2:b.height*.25),size,size};
        }
        // The session supervisor can briefly restart Waybar during updates.
        return Rect{m->m_size.x*.25,0,32,32};
    }
    if(settings.dock){
        const auto layout=dockLayout(m);int index=0;
        for(const auto& item:records)if(item->monitor.lock()==m){
            if(item.get()==&r){
                if(!layout.visible(index) || docks[m->m_id].reveal<=.002)return {};
                return dockSlot(m,r,index,layout);
            }
            ++index;
        }
        return {};
    }
    auto c=column(m);int i=0;
    for(auto& item:records)if(item->monitor.lock()==m){
        if(item.get()==&r)return c.visible(i)?std::optional<Rect>(c.box(i)):std::nullopt;
        ++i;
    }
    return {};
}
Rect thumbnail(Rect b, const Record& r) {
    if(settings.waybar)return b;
    if(r.appIcon){const double size=b.w*(settings.dock?.52:.43);return {b.x+(b.w-size)/2,b.y+b.h*(settings.dock?.60:.72)-size/2,size,size};}
    double w=b.w*.29,h=std::min(b.h*.19,w*r.source.h/std::max(1.0,r.source.w));
    return {b.x+(b.w-w)/2,b.y+b.h*(settings.dock?.60:.72)-h/2,w,h};
}
void refreshIcon(Record& r) {
    if(Clock::now()<r.iconCheck)return;
    r.iconCheck=Clock::now()+std::chrono::seconds(1);
    const auto window=member(r);const char* runtime=std::getenv("XDG_RUNTIME_DIR");
    if(!window || !runtime)return;
    const auto directory=std::filesystem::path(runtime)/"hypr"/g_pCompositor->m_instanceSignature/"xetal-minimize-icons";
    for(const auto& name:{window->metadata().appID(),window->metadata().initialAppID()}){
        if(name.empty())continue;
        std::error_code error;
        const auto path=directory/Minimize::iconKey(name);
        if(!std::filesystem::is_regular_file(path,error) || error)continue;
        const auto stamp=std::filesystem::last_write_time(path,error);
        if(error)continue;
        if(r.appIcon && stamp==r.iconStamp)return;
        const auto bytes=std::filesystem::file_size(path,error);
        if(error || bytes>1024*1024)continue;
        Hyprgraphics::CImage image(path.string());
        if(!image.success())continue;
        auto surface=image.cairoSurface();
        if(!surface || surface->size().x>512 || surface->size().y>512)continue;
        g_pHyprRenderer->glBackend()->makeEGLCurrent();
        r.appIcon=g_pHyprRenderer->createTexture(DRM_FORMAT_ARGB8888,surface->data(),surface->stride(),surface->size());
        r.iconStamp=stamp;return;
    }
    r.appIcon.reset();
}
void damage(bool full=true) {
    for(auto& r:records)if(auto m=r->monitor.lock();visible(m)){
        if(full || !r->settled)g_pHyprRenderer->damageMonitor(m);
        else if(auto b=slot(*r))g_pHyprRenderer->damageBox(box(*b).expand(8).translate(m->m_position));
    }
}
void arm() {if(timer && !tickArmed){timer->updateTimeout(std::chrono::milliseconds(1));tickArmed=true;}}
void updateDocks() {
    if(!settings.dock || effectsHidden)return;
    const auto now=nowSeconds();const auto pointer=Pointer::mgr()->position();
    std::set<MONITORID> onlineIDs;
    for(const auto& m:State::monitorState()->monitors())if(online(m)){
        onlineIDs.insert(m->m_id);
        const int count=std::ranges::count_if(records,[&](const auto& r){return r->monitor.lock()==m;});
        if(!count && !docks.contains(m->m_id))continue;
        const auto layout=dockLayout(m);auto& state=docks[m->m_id];
        const bool wasVisible=visible(m);
        const auto old=layout.displayed(state.panel,state.reveal,settings.burnHide);
        const auto oldIndicator=layout.indicator(state.panel,m->m_size.x,m->m_size.y);
        const auto local=pointer-m->m_position;
        const bool inside=Minimize::contains({0,0,m->m_size.x,m->m_size.y},local.x,local.y);
        const bool hovered=inside && !g_pInputManager->isConstrained() && !g_pInputManager->hasHeldButtons() &&
            (Minimize::contains(layout.sensor,local.x,local.y) ||
             (state.reveal>.05 && Minimize::contains(Minimize::expand(old,24),local.x,local.y)));
        const bool arriving=std::ranges::any_of(records,[&](const auto& r){return r->monitor.lock()==m && !r->settled;});
        const double dt=state.initialized?std::clamp(now-state.last,0.,.1):.016;
        const double duration=animationsEnabled()?settings.dockDuration/1000.:.0001;
        state.update(layout,now,hovered,arriving,settings.autoHide,settings.hideDelay/1000.,duration,count);
        if(!animationsEnabled()){
            state.panel=layout.panel;state.reveal=count && (!settings.autoHide || hovered || arriving || now<state.holdUntil)?1:0;
            state.awake=false;
        }
        const bool parked=std::ranges::any_of(records,[&](const auto& r){return r->monitor.lock()==m && !r->restoring;});
        const double indicatorTarget=settings.burnHide && settings.fireIndicator && settings.autoHide && parked?1-state.reveal:0;
        state.indicator=animationsEnabled()?Minimize::approach(state.indicator,indicatorTarget,dt,.16):indicatorTarget;
        state.awake=state.awake || state.indicator!=indicatorTarget;
        std::set<uint64_t> present;int index=0;
        for(const auto& r:records)if(r->monitor.lock()==m){
            present.insert(r->id);const auto goal=layout.slot(index++);
            auto [at,added]=state.slots.try_emplace(r->id,goal);
            at->second=animationsEnabled()?Minimize::approach(at->second,goal,dt,duration):goal;
            const auto shown=layout.displayed(at->second,state.reveal,settings.burnHide);
            const double delta=Minimize::vertical(layout.edge)?local.y-shown.y-shown.h*.6:local.x-shown.x-shown.w/2;
            const double magnification=hovered?std::exp(-std::pow(delta/(layout.size*.8),2))*(settings.dockZoom/100.-1):0;
            auto [zoom,created]=state.zoom.try_emplace(r->id,1.);
            zoom->second=animationsEnabled()?Minimize::approach(zoom->second,1+magnification,dt,duration):1+magnification;
        }
        std::erase_if(state.slots,[&](const auto& item){return !present.contains(item.first);});
        std::erase_if(state.zoom,[&](const auto& item){return !present.contains(item.first);});
        if(wasVisible || visible(m)){
            // Damage both positions while sliding/resizing, including the last
            // slot disappearing. Hidden docks stop drawing and stop their timer.
            g_pHyprRenderer->damageBox(box(old).expand(settings.size*.6+12).translate(m->m_position));
            g_pHyprRenderer->damageBox(box(layout.displayed(state.panel,state.reveal,settings.burnHide)).expand(settings.size*.6+12).translate(m->m_position));
            g_pHyprRenderer->damageBox(box(oldIndicator).expand(2).translate(m->m_position));
            g_pHyprRenderer->damageBox(box(layout.indicator(state.panel,m->m_size.x,m->m_size.y)).expand(2).translate(m->m_position));
        }
        if(wasVisible!=visible(m))m->recheckSolitary();
    }
    std::erase_if(docks,[&](const auto& item){return !onlineIDs.contains(item.first);});
}
void enqueue(PHLWINDOW w, bool minimize) {
    if(stopping || mutating || !w)return;
    pending.push_back({w,minimize});arm();
}
void clientRequest(PHLWINDOW w, bool minimize) {
    if(!Minimize::ignoreClientMinimize(w,minimize))enqueue(w,minimize);
}

// Keep bounded previews instead of one full-resolution monitor texture per window.
SP<Render::IFramebuffer> capture(PHLWINDOW w) {
    struct Guard { Guard(){capturing=true;} ~Guard(){capturing=false;} } guard;
    auto renderer=g_pHyprRenderer.get();auto& ctx=renderer->context();auto data=ctx.m_data;
    renderer->glBackend()->makeEGLCurrent();
    GLint read=0,draw=0,viewport[4];
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&draw);glGetIntegerv(GL_VIEWPORT,viewport);
    const bool snapshotMode=ctx.m_renderingSnapshot;
    Hyprutils::Utils::CScopeGuard reset([&]{
        ctx.m_data=data;ctx.m_renderingSnapshot=snapshotMode;
        renderer->glBackend()->bindFramebuffer(GL_READ_FRAMEBUFFER,read);
        renderer->glBackend()->bindFramebuffer(GL_DRAW_FRAMEBUFFER,draw);
        renderer->setViewport(viewport[0],viewport[1],viewport[2],viewport[3]);
    });
    auto original=g_pHyprRenderer->makeSnapshotFB(w);if(!original)return nullptr;
    double scale=std::min(1.0,1024.0/std::max(original->m_size.x,original->m_size.y));
    if(scale==1)return original;
    auto small=g_pHyprRenderer->createFB("minimized preview");
    if(!small->alloc(std::max(1,int(original->m_size.x*scale)),std::max(1,int(original->m_size.y*scale)),DRM_FORMAT_ABGR8888))return nullptr;
    small->setImageDescription(original->imageDescription());
    Minimize::GLState restore(ctx);
    renderer->glBackend()->bindFramebuffer(GL_READ_FRAMEBUFFER,static_cast<Render::GL::CGLFramebuffer*>(original.get())->getFBID());
    renderer->glBackend()->bindFramebuffer(GL_DRAW_FRAMEBUFFER,static_cast<Render::GL::CGLFramebuffer*>(small.get())->getFBID());
    g_pHyprRenderer->glBackend()->setCapStatus(GL_SCISSOR_TEST,false);
    glBlitFramebuffer(0,0,original->m_size.x,original->m_size.y,0,0,small->m_size.x,small->m_size.y,GL_COLOR_BUFFER_BIT,GL_LINEAR);
    renderer->glBackend()->bindFramebuffer(GL_READ_FRAMEBUFFER,read);
    renderer->glBackend()->bindFramebuffer(GL_DRAW_FRAMEBUFFER,draw);
    return small;
}

// Avoid automatic grouping on either side of the temporary workspace move.
bool move(PHLWINDOW w, PHLWORKSPACE workspace) {
    const bool groupsLocked=Desktop::windowState()->groupsLocked();
    Desktop::windowState()->setGroupsLocked(true);
    const bool wasMutating=mutating;mutating=true;
    Hyprutils::Utils::CScopeGuard reset([&]{mutating=wasMutating;Desktop::windowState()->setGroupsLocked(groupsLocked);});
    const auto result=Config::Actions::moveToWorkspace(workspace,true,w);
    if(!result || w->m_workspace!=workspace)return false;
    for(auto& window:Desktop::windowState()->windows())if(window==w || (w->grouping().group() && w->grouping().group()->has(window))){
        window->presentation().alpha(Desktop::View::WINDOW_ALPHA_MOVE_TO_WORKSPACE)->setValueAndWarp(1.F);
        window->presentation().alpha(Desktop::View::WINDOW_ALPHA_MOVE_FROM_WORKSPACE)->setValueAndWarp(1.F);
        window->presentation().resetMonitorMovedFrom();
    }
    return true;
}
void minimize(PHLWINDOW w) {
    if(!settings.enabled || !w || !w->mapped() || w->isHidden() || recordFor(w) ||
       g_pSessionLockManager->isSessionLocked())return;
    auto m=w->m_monitor.lock();if(!online(m) || !w->m_workspace || !w->m_workspace->visible())return;
    // Override-redirect X11 menus/popups are not application toplevels.
    if(w->backend().isX11() && Fusion057::x11(w) && Fusion057::x11(w)->m_overrideRedirect)return;
    auto r=std::make_shared<Record>();r->id=++sequence;r->primary=w;r->monitor=m;r->original=w->m_workspace;
    r->geometry=rect(w->geometricBox(Desktop::View::IGeometric::GEOMETRIC_GOAL).translate(-m->m_position));
    r->source=windowBox(w,m);r->flight=r->source;r->snapshotScreen=m->m_size;
    if(r->source.w<=0 || r->source.h<=0)return;
    r->fullscreen=Fullscreen::controller()->getFullscreenModes(w);r->pinned=Fusion057::pinned(w);r->floating=w->isFloating();
    r->members=w->grouping().group()?w->grouping().group()->windows():std::vector<PHLWINDOWREF>{w};
    refreshBarSlot(*r);r->snapshot=capture(w);
    refreshIcon(*r);r->born=Clock::now();
    // Share a hidden workspace per original workspace, so the taskbar can
    // group minimized apps by their home workspace. Never allocate per window.
    for(auto& existing:records)if(existing->stash && existing->stash->m_monitor==m && existing->original==r->original){
        r->stash=existing->stash;break;
    }
    if(!r->stash){
        r->stash=State::workspaceState()->createSpecial("xetal-minimized-ws-"+r->original->addressableName(),m);
        if(r->stash)r->stash->ready();
    }
    if(!r->stash)return;
    records.push_back(r);
    for(auto& weak:r->members)if(auto item=weak.lock())Fusion057::setPinned(item,false);
    Fullscreen::controller()->setFullscreenMode(w,Fullscreen::FSMODE_NONE,Fullscreen::FSMODE_NONE);
    // Save normal floating geometry after leaving fullscreen, so restoring a
    // maximized window does not replace its later unmaximize size.
    if(r->floating)r->geometry=rect(w->layoutTarget()->position().translate(-m->m_position));
    if(!move(w,r->stash)){
        std::erase(records,r);
        for(auto& weak:r->members)if(auto item=weak.lock())Fusion057::setPinned(item,r->pinned);
        Fullscreen::controller()->setFullscreenMode(w,r->fullscreen.internal,r->fullscreen.client);
        return;
    }
    for(auto& weak:r->members)if(auto item=weak.lock();item && Fusion057::x11(item))Fusion057::x11(item)->setMinimized(true);
    int count=std::ranges::count_if(records,[&](const auto& item){return item->monitor.lock()==m;});
    const int capacity=settings.dock?dockLayout(m).capacity:column(m).capacity;
    scroll[m->m_id]=std::max(0,count-capacity);
    if(settings.dock)docks[m->m_id].hold(nowSeconds(),(settings.duration+settings.hideDelay)/1000.);
    ++requests;m->recheckSolitary();damage();arm();
}

void finish(const std::shared_ptr<Record>& r, bool focus) {
    auto w=member(*r);auto m=r->monitor.lock();
    std::erase(records,r); // allow rendering/focus before any callback can observe the window
    if(w && r->restoring)w->setHidden(false);
    if(w && focus && !g_pSessionLockManager->isSessionLocked()) {
        Desktop::windowState()->raise(w);
        Desktop::focusState()->fullWindowFocus(w,Desktop::FOCUS_REASON_DISPATCH_FOCUSWINDOW);
    }
    if(m){g_pHyprRenderer->damageMonitor(m);m->recheckSolitary();}
    ++restored;
    // A synchronous restore-all or close can remove the last record while the
    // dock's frame timer is asleep. Its collapse still needs a frame.
    arm();
}
void restore(const std::shared_ptr<Record>& r, bool animate=true, bool focus=true) {
    if(r->restoring){if(!animate)finish(r,focus);return;}
    auto w=member(*r);if(!w){finish(r,false);return;}
    auto dock=r->monitor.lock();auto m=r->original?r->original->m_monitor.lock():nullptr;
    if(!online(m))m=fallback();
    if(!m)return; // retain the record until an output returns
    auto c=column(m);
    refreshBarSlot(*r);Rect origin=slot(*r).value_or(c.box(c.offset));
    if(settings.dock && dock){
        const auto layout=dockLayout(dock);int index=0;
        for(const auto& item:records)if(item->monitor.lock()==dock){if(item==r)break;++index;}
        origin=dockSlot(dock,*r,std::clamp(index,layout.offset,layout.offset+layout.capacity-1),layout);
        docks[dock->m_id].hold(nowSeconds(),(settings.duration+settings.hideDelay)/1000.);
    }
    if(!r->settled)origin=Minimize::travel(r->flight,thumbnail(origin,*r),progress(*r));
    else origin=thumbnail(origin,*r);
    r->restoring=true;r->settled=false;r->flight=origin;r->monitor=m;
    auto destination=r->original;
    if(!destination || !online(destination->m_monitor.lock()))destination=m->m_activeWorkspace;
    if(!destination){r->restoring=false;return;}
    if(!move(w,destination)){r->restoring=false;return;}
    for(auto& weak:r->members)if(auto item=weak.lock()){
        Fusion057::setPinned(item,r->pinned);
        if(Fusion057::x11(item))Fusion057::x11(item)->setMinimized(false);
    }
    if(r->floating)w->layoutTarget()->setPositionGlobal(box(r->geometry).translate(m->m_position));
    Fullscreen::controller()->setFullscreenMode(w,r->fullscreen.internal,r->fullscreen.client);
    // The snapshot supplies the transition; do not run Hyprland's move animation as well.
    w->layoutTarget()->warpPositionSize();
    r->target=windowBox(w,m,true);r->born=Clock::now();
    w->setHidden(true);
    if(focus && !g_pSessionLockManager->isSessionLocked()) {
        if(Fusion057::special(destination))m->setSpecialWorkspace(destination);
        else {m->setSpecialWorkspace(nullptr);m->changeWorkspace(destination,false,true,true);}
    }
    if(dock && dock!=m)g_pHyprRenderer->damageMonitor(dock);
    if(!animate || effectsHidden || !focus || !r->snapshot || dock!=m)finish(r,focus);
    else {damage();arm();}
}
void restoreAll() {
    auto copy=records;for(auto& r:copy)restore(r,false,false);
}
void toggleVisibility() {
    effectsHidden=!effectsHidden;
    // Finish any restore already in flight: its real window must become visible
    // even when the snapshot animation has just been hidden.
    auto copy=records;
    for(auto& r:copy){
        r->lastFrame=Clock::now();
        if(effectsHidden && r->restoring)finish(r,true);
        else if(!effectsHidden && settings.dock)if(auto m=r->monitor.lock())docks[m->m_id].hold(nowSeconds(),settings.hideDelay/1000.);
    }
    // Damage explicitly when hiding, since damage() only visits visible effects.
    for(auto& m:State::monitorState()->monitors())if(online(m)){
        g_pHyprRenderer->damageMonitor(m);m->recheckSolitary();
    }
    arm();
}

void snapshot(Render::CRenderContext& ctx,const Record& r, PHLMONITOR m, Rect destination, float alpha) {
    if(!r.snapshot || alpha<=0)return;
    const double sx=destination.w/r.source.w,sy=destination.h/r.source.h;
    CTexPassElement::SRenderData data;data.tex=r.snapshot->getTexture();data.a=alpha;
    data.box=box({destination.x-r.source.x*sx,destination.y-r.source.y*sy,r.snapshotScreen.x*sx,r.snapshotScreen.y*sy}).scale(m->m_scale);
    data.clipRegion=CRegion{box(destination).scale(m->m_scale)};
    data.round=std::min(8.0,destination.w*.12)*m->m_scale;
    g_pHyprRenderer->draw(ctx,data,ctx.m_data.damage);
}
class MinimizePass:public IPassElement {
    PHLMONITORREF monitor;
  public:
    explicit MinimizePass(PHLMONITOR m):monitor(m){}
    bool needsLiveBlur(Render::CRenderContext&)override{return false;}
    bool needsPrecomputeBlur(Render::CRenderContext&)override{return false;}
    const char* passName()override{return "XetalMinimize";}
    ePassElementType type()override{return EK_CUSTOM;}
    bool disableSimplification(Render::CRenderContext&)override{return true;}
    std::vector<UP<IPassElement>> draw(Render::CRenderContext& ctx)override{
        auto m=monitor.lock();if(!visible(m))return {};
        const auto pointer=Pointer::mgr()->position()-m->m_position;
        static const auto epoch=Clock::now();
        const double seconds=animationsEnabled()?std::fmod(std::chrono::duration<double>(Clock::now()-epoch).count(),3600.0):0;
        if(settings.dock){
            const auto layout=dockLayout(m);auto& state=docks[m->m_id];
            if(state.reveal>.002){
                graphics.dock(ctx,m,layout.displayed(state.panel,state.reveal,settings.burnHide),settings.dockStyle,settings.rgb,settings.background,
                    settings.light,seconds,std::min(1.,state.reveal*4),Minimize::vertical(layout.edge),0,0,
                    settings.burnHide?state.reveal:1,int(layout.edge));
                for(const auto& r:records)if(r->monitor.lock()==m)if(auto b=slot(*r)){
                    const float hover=box(*b).containsPoint(pointer)?1:0;
                    graphics.dock(ctx,m,*b,settings.dockStyle,settings.rgb,settings.background,settings.light,seconds,
                        std::min(1.,state.reveal*4)*Minimize::ease(progress(*r)),false,1,hover,
                        settings.burnHide?state.reveal:1,int(layout.edge));
                }
            }
            if(state.indicator>.002){
                graphics.dock(ctx,m,layout.indicator(state.panel,m->m_size.x,m->m_size.y),settings.dockStyle,settings.rgb,settings.background,
                    settings.light,animationsEnabled()?seconds:0,state.indicator,Minimize::vertical(layout.edge),2,0,1,int(layout.edge));
                ++draws;
            }
        }
        for(auto& r:records) {
            if(r->monitor.lock()!=m || (settings.waybar && r->settled && !r->restoring))continue;
            auto b=slot(*r);if(!b && !r->restoring)continue;
            double t=progress(*r);Rect thumb=b?thumbnail(*b,*r):r->flight;
            Rect dest=r->restoring?Minimize::travel(r->flight,r->target,t):Minimize::travel(r->source,thumb,t);
            double burn=r->restoring?1-Minimize::ease(t):Minimize::ease(t);
            const float dockAlpha=settings.dock && settings.burnHide && r->settled && !r->restoring?
                std::clamp((docks[m->m_id].reveal-.08)/.85,0.,1.):1;
            // Flames travel with the shrinking window and keep burning at rest.
            Rect fire=b.value_or(Rect{r->flight.x,r->flight.y,double(settings.size),double(settings.size)});
            fire.x=dest.x+dest.w/2-fire.w/2;fire.y=dest.y+dest.h/2-fire.h*(settings.dock?.60:.72);
            fire.y+=r->settled?std::sin(seconds*2.2+r->id)*2:0;
            const bool hover=box(fire).containsPoint(pointer);
            if(animationsEnabled() && !plainWaybar())graphics.fire(ctx,m,fire,r->fire,settings.rgb,float(burn)*dockAlpha,hover);
            const double iconBlend=r->appIcon?std::clamp((burn-.5)*2.0,0.0,1.0):0;
            snapshot(ctx,*r,m,dest,float((1-burn*.25)*(1-iconBlend))*dockAlpha);
            if(r->appIcon && iconBlend>0){
                const double size=std::min(dest.w,dest.h);
                CTexPassElement::SRenderData data;data.tex=r->appIcon;data.a=iconBlend*dockAlpha;
                data.box=box({dest.x+(dest.w-size)/2,dest.y+(dest.h-size)/2,size,size}).scale(m->m_scale);
                g_pHyprRenderer->draw(ctx,data,ctx.m_data.damage);
            }
            ++draws;
        }
        // Use the same bounded snapshot as minimize/restore; no second capture
        // of a hidden window and no additional per-frame framebuffer allocation.
        if(visualPolicy.hover&&m->m_size.x>64)for(auto& r:records)if(r->id==previewHover&&r->settled&&!r->restoring&&r->monitor.lock()==m){
            auto anchor=slot(*r);if(!anchor||!box(*anchor).containsPoint(pointer))continue;
            const double width=std::min(double(visualPolicy.width),m->m_size.x-32);
            const double height=std::min(width*r->source.h/std::max(1.,r->source.w),m->m_size.y*.45);
            double x=std::clamp(anchor->x+anchor->w/2-width/2,8.,std::max(8.,m->m_size.x-width-8));
            double y=anchor->y-height-48;
            if(y<8)y=anchor->y+anchor->h+12;
            y=std::clamp(y,8.,std::max(8.,m->m_size.y-height-42));
            CRectPassElement::SRectData backing;backing.box=box({x-6,y-6,width+12,height+40}).scale(m->m_scale);
            backing.color=CHyprColor(.04,.06,.09,.97);backing.round=10*m->m_scale;
            g_pHyprRenderer->draw(ctx,backing,ctx.m_data.damage);
            snapshot(ctx,*r,m,{x,y,width,height},1);
            if(r->previewLabel){CTexPassElement::SRenderData label;label.tex=r->previewLabel;label.a=1;
                label.box=CBox{x*m->m_scale,(y+height+7)*m->m_scale,r->previewLabel->m_size.x,r->previewLabel->m_size.y};
                g_pHyprRenderer->draw(ctx,label,ctx.m_data.damage);}
            break;
        }
        return {};
    }
};

using RenderFn=bool (*)(Render::IHyprRenderer*,PHLWINDOW,PHLMONITOR);
using ScanoutFn=bool (*)(Monitor::CMonitor*);
using EventFn=void (*)(IPC::Socket2::CSocket2*,IPC::Socket2::SEvent&&);
using ClientModeFn=void (*)(Fullscreen::CFullscreenController*,PHLWINDOW,Fullscreen::eFullscreenMode,bool);
using UVFn=void (*)(Render::IElementRenderer*,Render::CRenderContext&,PHLWINDOW,SP<CWLSurfaceResource>,PHLMONITOR,bool,const Vector2D&,const Vector2D&,bool);
using PassFn=void (*)(Render::CRenderPass*,UP<IPassElement>&&);
RenderFn originalRender;ScanoutFn originalScanout;EventFn originalEvent;
ClientModeFn originalClientMode;
UVFn originalUV;
PassFn originalPass;
void surfacePassHook(Render::CRenderPass* passList,UP<IPassElement>&& element) {
    if(auto pass=dynamic_cast<CSurfacePassElement*>(element.get());pass&&!pass->m_data.mainSurface&&!pass->m_data.popup) {
        auto& data=pass->m_data;
        const auto w=data.pWindow;
        if(w&&Fusion057::xdg(w)&&w->wlSurface()->resource()) {
            const auto geom=Fusion057::xdg(w)->m_current.geometry;
            const auto size=w->wlSurface()->resource()->m_current.size;
            // The main surface is UV-cropped below. Firefox paints its browser
            // on a child surface inside that padding: translate children before
            // bounds, clipping and damage are calculated, without cropping their
            // own textures. Match window-memory's input/damage offset exactly.
            if(size.x>0&&size.y>0&&geom.w>0&&geom.h>0&&geom.x>=0&&geom.y>=0&&geom.x+geom.w<=size.x&&geom.y+geom.h<=size.y)
                data.localPos-=geom.pos();
        }
    } else if (pass && pass->m_data.popup && !pass->m_data.pWindow && !pass->m_data.pLS) {
        const auto& ctx = g_pHyprRenderer->context();
        if (ctx.m_renderingSnapshot && !ctx.m_renderingCapture) {
            if (const auto window = Minimize::popupSnapshotWindow(pass->m_data.surface)) {
                // Match the live popup origin before the monitor framebuffer clips it.
                const auto presentation = window->presentation().renderPresentation();
                pass->m_data.pos += presentation.workspaceOffset + presentation.floatingOffset - window->backend().geometry().box.pos();
            }
        }
    }
    originalPass(passList,std::move(element));
}
void uvHook(Render::IElementRenderer* renderer,Render::CRenderContext& ctx,PHLWINDOW w,SP<CWLSurfaceResource> surface,PHLMONITOR monitor,bool main,
            const Vector2D& projected,const Vector2D& unscaled,bool fixMisaligned) {
    originalUV(renderer,ctx,w,surface,monitor,main,projected,unscaled,fixMisaligned);
    if(!main||!w||!Fusion057::xdg(w)||!surface)return;
    const auto& state=surface->m_current;
    const auto geom=Fusion057::xdg(w)->m_current.geometry;
    const auto size=state.size;
    // Restoring the real maximized state can restore client-side shadow
    // padding. Core 0.56.2 deliberately skips xdg_geometry UV cropping because
    // it pretends every client is maximized. Crop the main surface and apply
    // the same geometry offset in the window-memory input adapter, rather than
    // clipping the right/bottom buttons or stretching the shadow as content.
    if(size.x<=0||size.y<=0||geom.w<=0||geom.h<=0||geom.x<0||geom.y<0||geom.x+geom.w>size.x||geom.y+geom.h>size.y)return;
    if(geom.x==0&&geom.y==0&&geom.w==size.x&&geom.h==size.y)return;
    Vector2D start{},end{1,1};
    if(state.viewport.hasSource){
        if(state.bufferSize.x<=0||state.bufferSize.y<=0)return;
        start=state.viewport.source.pos()/state.bufferSize;
        end=(state.viewport.source.pos()+state.viewport.source.size())/state.bufferSize;
    }
    const auto span=end-start;
    ctx.m_data.primarySurfaceUVTopLeft=start+(geom.pos()/size)*span;
    ctx.m_data.primarySurfaceUVBottomRight=start+((geom.pos()+geom.size())/size)*span;
}
void reportWindowState(PHLWINDOW w,Fullscreen::eFullscreenMode mode) {
    if(!w)return;
    if(auto xdg=Fusion057::xdg(w).lock();xdg&&xdg->m_toplevel){
        auto top=xdg->m_toplevel.lock();
        // 0.56.2 initially marks every client maximized to suppress CSD, then
        // updates only its fullscreen bit. Native title bars consequently keep
        // sending restore, or stop sending it until a minimize/remap resets them.
        top->setMaximized(mode==Fullscreen::FSMODE_MAXIMIZED);
        // Keep the compositor's existing decoration/edge policy. Changing it
        // here would also enable client shadows and alter window geometry.
        top->setSize(top->m_pendingApply.size);
    }else if(auto x11=Fusion057::x11(w).lock()){
        x11->m_maximized=mode==Fullscreen::FSMODE_MAXIMIZED;
        x11->setFullscreen(mode==Fullscreen::FSMODE_FULLSCREEN); // publishes both EWMH flags
    }
}
void clientModeHook(Fullscreen::CFullscreenController* controller,PHLWINDOW w,Fullscreen::eFullscreenMode mode,bool layoutAware) {
    originalClientMode(controller,w,mode,layoutAware);
    reportWindowState(w,mode);
}
Config::Actions::ActionResult focusHook(PHLWINDOW w) {
    // Restore before the core switches to the hidden stash workspace.
    if(w&&recordFor(w)){enqueue(w,false);return Config::Actions::SActionResult{};}
    return ordinaryFocus(w);
}
bool renderHook(Render::IHyprRenderer* renderer,PHLWINDOW window,PHLMONITOR monitor) {
    if(!capturing && !stopping && recordFor(window))return false;
    return originalRender(renderer,window,monitor);
}
bool scanoutHook(Monitor::CMonitor* monitor) {
    for(auto& r:records)if(r->monitor.lock().get()==monitor && visible(r->monitor.lock()))return false;
    return originalScanout(monitor);
}
void eventHook(IPC::Socket2::CSocket2* manager,IPC::Socket2::SEvent&& outgoing) {
    if(outgoing.event=="minimized" && !stopping && !mutating){
        const auto comma=outgoing.data.find(',');
        if(comma!=std::string::npos)for(auto& w:Desktop::windowState()->windows())if(std::format("{:x}",reinterpret_cast<uintptr_t>(w.get()))==outgoing.data.substr(0,comma)){
            const bool minimize=outgoing.data.substr(comma+1)=="1";
            // Do not announce an ignored minimize to taskbar/dock consumers.
            if(Minimize::ignoreClientMinimize(w,minimize))return;
            enqueue(w,minimize);break;
        }
    }
    originalEvent(manager,std::move(outgoing));
}
template<typename T> void hook(const std::string& name,const std::string& signature,const void* replacement,T& original) {
    for(const auto& match:HyprlandAPI::findFunctionsByName(handle,name)) {
        if(!Minimize::symbolMatches(match.signature,signature))continue;
        auto h=HyprlandAPI::createFunctionHook(handle,match.address,replacement);
        if(!h || !h->hook())throw std::runtime_error("Cannot install Minimize hook: "+name);
        original=reinterpret_cast<T>(h->m_original);hooks.push_back(h);return;
    }
    throw std::runtime_error("Unsupported Minimize API: "+name);
}

#include "stacking_057.hpp"

Minimize::Settings readSettings() {
    const char* overridePath=std::getenv("XETAL_MINIMIZE_CONFIG");
    auto path=overridePath?std::filesystem::path(overridePath):std::filesystem::path(std::getenv("HOME"))/".config/hypr/effects/minimize/settings.conf";
    const char* colors=std::getenv("XETAL_MINIMIZE_COLORS");
    visualPolicy=FusionVisuals::read(path.parent_path().parent_path().parent_path());
    return Minimize::readSettings(path,colors?std::filesystem::path(colors):path.parent_path().parent_path().parent_path()/"theme/current.colors");
}
std::shared_ptr<Record> hit(Vector2D position) {
    if(settings.waybar)return nullptr; // Native GTK task buttons own the bar.
    if(g_pInputManager->isConstrained() || g_pInputManager->hasHeldButtons())return nullptr;
    for(auto& r:records)if(!r->restoring && visible(r->monitor.lock()))if(auto b=slot(*r)){
        if(settings.dock && (docks[r->monitor->m_id].reveal<(settings.burnHide?.95:.2) || !r->monitor->logicalBox().containsPoint(position)))continue;
        if(box(*b).translate(r->monitor->m_position).containsPoint(position))return r;
    }
    return nullptr;
}
void updatePreviewHover() {
    auto r=visualPolicy.hover?hit(Pointer::mgr()->position()):nullptr;
    const auto next=r&&r->settled?r->id:0;
    if(next!=previewHover){damage();previewHover=next;}
    if(next)if(auto m=r->monitor.lock();m&&m->m_size.x>64){
        const auto window=r->primary.lock();
        const auto text=(r->original?"Workspace "+r->original->displayName()+" · ":"")+(window?window->metadata().title():"Minimized window");
        const double width=std::min(double(visualPolicy.width),m->m_size.x-32);
        const auto key=text+std::to_string(width)+std::to_string(m->m_scale);
        if(!r->previewLabel||r->previewLabelText!=key){
            // Prepare text outside the render pass, like the cube's label.
            r->previewLabelText=key;r->previewLabel=g_pHyprRenderer->renderText(text,CHyprColor(.92,.95,1,1),14*m->m_scale,false,"Inter",width*m->m_scale,32*m->m_scale);
            damage();
        }
    }
}
void tick(SP<CEventLoopTimer> self,void*) {
    tickArmed=false;
    if(stopping)return;
    clientRequests.prune();
    auto queue=std::move(pending);pending.clear();
    for(auto& p:queue)if(auto w=p.window.lock()){
        try{if(p.minimize)minimize(w);else if(auto r=recordFor(w))restore(r);}
        catch(const std::exception& e){Log::logger->log(Log::ERR,"Minimize: {}",e.what());}
    }
    auto copy=records;
    for(auto& r:copy){
        refreshIcon(*r);
        const auto now=Clock::now();
        const double dt=std::chrono::duration<double>(now-r->lastFrame).count();r->lastFrame=now;
        if(animationsEnabled() && visible(r->monitor.lock()) && (slot(*r) || !r->settled)) {
            const double step=std::clamp(dt,0.0,.1)*settings.speed/100.0;
            r->effectTime+=step;
            if(settings.effect=="fireball")r->fire.advance(step);
        }
        if(!member(*r)){finish(r,false);continue;}
        if(!online(r->monitor.lock())){r->monitor=fallback();r->settled=true;}
        if(r->restoring && progress(*r)>=1)finish(r,true);
        else if(progress(*r)>=1){
            if(settings.waybar && !r->settled)if(auto m=r->monitor.lock())g_pHyprRenderer->damageMonitor(m);
            r->settled=true;
        }
    }
    // Finish restores and prune closed windows before counting dock slots.
    // Otherwise removing the last record leaves a fully open, "idle" tray
    // and the timer stops before its empty-state transition ever begins.
    updateDocks();
    updatePreviewHover();
    damage(false);
    const bool playing=std::ranges::any_of(records,[](const auto& r){
        return !r->settled || r->restoring || (animationsEnabled() && visible(r->monitor.lock()) && (!settings.waybar && (!settings.dock || slot(*r).has_value())));
    });
    const bool movingDock=settings.dock && !effectsHidden && std::ranges::any_of(docks,[](const auto& item){return item.second.awake;});
    const bool embers=settings.dock && animationsEnabled() && std::ranges::any_of(docks,[](const auto& item){
        for(const auto& m:State::monitorState()->monitors())if(m->m_id==item.first && visible(m))return item.second.indicator>.002;
        return false;
    });
    if(!pending.empty() || playing || movingDock || embers){self->updateTimeout(std::chrono::milliseconds(playing || movingDock?16:33));tickArmed=true;}
}
void cleanup() {
    stopping=true;listeners.clear();clientRequests.clear();pending.clear();
    Order::stop();
    if(timer){timer->cancel();g_pEventLoopManager->removeTimer(timer);timer.reset();}
    restoreAll();
    for(auto h:std::views::reverse(hooks))h->unhook();
    hooks.clear();
    g_pHyprRenderer->context().m_pass.removeAllOfType("XetalMinimize");
    graphics.release();
    docks.clear();scroll.clear();tickArmed=false;
}
}

APICALL EXPORT std::string PLUGIN_API_VERSION(){return HYPRLAND_API_VERSION;}
APICALL EXPORT PLUGIN_DESCRIPTION_INFO PLUGIN_INIT(HANDLE h) {
    handle=h;stopping=false;effectsHidden=false;
    if(std::string(__hyprland_api_get_hash())!=__hyprland_api_get_client_hash())throw std::runtime_error("Rebuild Minimize for this Hyprland ABI");
    if(g_pHyprRenderer->type()!=Render::IHyprRenderer::RT_GL)throw std::runtime_error("Minimize needs the OpenGL renderer");
    settings=readSettings();
    try {
        graphics.init();timer=makeShared<CEventLoopTimer>(std::nullopt,tick,nullptr);g_pEventLoopManager->addTimer(timer);
        hook("setWindowFullscreenModeClient","CFullscreenController::setWindowFullscreenModeClient(",(void*)clientModeHook,originalClientMode);
        hook("calculateUVForSurface","IElementRenderer::calculateUVForSurface(",(void*)uvHook,originalUV);
        hook("add","CRenderPass::add(",(void*)surfacePassHook,originalPass);
        hook("shouldRenderWindow","CSharedPointer<Monitor::CMonitor>)",(void*)renderHook,originalRender);
        hook("attemptDirectScanout","CMonitor::attemptDirectScanout(",(void*)scanoutHook,originalScanout);
        hook("postEvent","IPC::Socket2::CSocket2::postEvent(",(void*)eventHook,originalEvent);
        Order::init();
        listeners.push_back(Event::bus()->m_events.config.reloaded.listen([]{
            try { settings=readSettings();updateDocks();damage();arm(); }
            catch(const std::exception& e){Log::logger->log(Log::ERR,"Visual profile: {}",e.what());}
        }));
        auto report=[](PHLWINDOW w){if(w&&w->mapped())reportWindowState(w,Fullscreen::controller()->getFullscreenModes(w).client);};
        listeners.push_back(Event::bus()->m_events.window.openLate.listen(report));
        listeners.push_back(Event::bus()->m_events.window.floating.listen(report));
        auto track=[](PHLWINDOW w){clientRequests.track(w,clientRequest);};
        listeners.push_back(Event::bus()->m_events.window.openLate.listen(track));
        for(const auto& w:Desktop::windowState()->windows()){report(w);track(w);}
        hook("focus","Config::Actions::focus(",(void*)focusHook,ordinaryFocus);
        listeners.push_back(Event::bus()->m_events.render.stage.listen([](const Event::SRenderStageEvent& event){
            if(event.stage!=RENDER_LAST_MOMENT || !event.context || capturing)return;
            auto& ctx=event.context->get();if(ctx.m_renderingSnapshot || ctx.m_renderingCapture)return;
            auto m=event.monitor;if(visible(m))g_pHyprRenderer->addPassElement(ctx,makeUnique<MinimizePass>(m));
        }));
        listeners.push_back(Event::bus()->m_events.input.mouse.button.listen([](IPointer::SButtonEvent e,Event::SCallbackInfo& info){
            if(e.state==WL_POINTER_BUTTON_STATE_RELEASED && consumedButtons.erase(e.button)){info.cancelled=true;return;}
            if(info.cancelled || e.button!=BTN_LEFT || e.state!=WL_POINTER_BUTTON_STATE_PRESSED)return;
            if(auto r=hit(Pointer::mgr()->position())){info.cancelled=true;consumedButtons.insert(e.button);enqueue(member(*r),false);}
        }));
        listeners.push_back(Event::bus()->m_events.input.mouse.axis.listen([](IPointer::SAxisEvent e,Event::SCallbackInfo& info){
            if(info.cancelled || e.axis!=WL_POINTER_AXIS_VERTICAL_SCROLL)return;
            if(e.delta==0)return;
            if(auto r=hit(Pointer::mgr()->position())){
                auto m=r->monitor.lock();scroll[m->m_id]+=(e.delta>0?1:-1);
                if(settings.dock){dockLayout(m);docks[m->m_id].hold(nowSeconds(),settings.hideDelay/1000.);}
                else column(m);
                damage();arm();info.cancelled=true;
            }
        }));
        listeners.push_back(Event::bus()->m_events.input.mouse.move.listen([](Vector2D,Event::SCallbackInfo&){
            if(visualPolicy.hover&&!records.empty()){updatePreviewHover();arm();}
            if(settings.dock && !effectsHidden && !records.empty())arm();
        }));
        listeners.push_back(Event::bus()->m_events.window.active.listen([](PHLWINDOW w,Desktop::eFocusReason){
            if(auto r=recordFor(w);r && !r->restoring)enqueue(w,false);
        }));
        listeners.push_back(Event::bus()->m_events.window.close.listen([](PHLWINDOW){arm();}));
        listeners.push_back(Event::bus()->m_events.monitor.layoutChanged.listen([](){damage();arm();}));
        // Restore before the core removes outputs, including the last one. Its
        // normal workspace migration then keeps every app reachable on return.
        listeners.push_back(Event::bus()->m_events.monitor.preRemoved.listen([](PHLMONITOR){restoreAll();}));
        Fusion057::addDispatcher(handle,"xetalminimize:minimize",[](std::string selector){
            if(!settings.enabled)return SDispatchResult{.success=false,.error="Minimize is disabled"};
            auto w=selector.empty()?Desktop::focusState()->window():Desktop::viewState()->query().selector(selector).runWindow();
            if(!w||!w->mapped()||w->isHidden()||!w->m_workspace||!w->m_workspace->visible())
                return SDispatchResult{.success=false,.error="No visible window to minimize"};
            enqueue(w,true);return SDispatchResult{};
        });
        Fusion057::addDispatcher(handle,"xetalminimize:togglevisibility",[](std::string){toggleVisibility();return SDispatchResult{};});
        Fusion057::addDispatcher(handle,"xetalminimize:restoreall",[](std::string){restoreAll();return SDispatchResult{};});
        Fusion057::addDispatcher(handle,"xetalminimize:restore",[](std::string id){
            for(auto& r:records)if(id==std::to_string(r->id)){enqueue(member(*r),false);return SDispatchResult{};}
            return SDispatchResult{.success=false,.error="No minimized window with that ID"};
        });
        Fusion057::addDispatcher(handle,"xetalminimize:reload",[](std::string){
            try{
                auto next=readSettings();if(!next.enabled)restoreAll();damage();
                const bool changed=settings.dock!=next.dock || settings.waybar!=next.waybar || settings.dockEdge!=next.dockEdge;
                settings=next;if(changed)docks.clear();
                for(const auto& r:records)if(auto m=r->monitor.lock())docks[m->m_id].hold(nowSeconds(),settings.hideDelay/1000.);
                updateDocks();damage();arm();return SDispatchResult{};
            }
            catch(const std::exception& e){return SDispatchResult{.success=false,.error=e.what()};}
        });
        statusCommand=Fusion057::registerCommand(handle,{"xetal-minimize",true,[](Fusion057::OutputFormat,std::string){
            std::string items;for(auto& r:records){auto b=slot(*r);if(!items.empty())items+=",";
                items+=std::format("{{\"id\":{},\"workspace\":{},\"restoring\":{},\"visible\":{},\"icon\":{},\"box\":[{},{},{},{}]}}",r->id,r->original?Fusion057::numberedID(r->original):0,r->restoring,visible(r->monitor.lock()) && b.has_value(),bool(r->appIcon),b?b->x:0,b?b->y:0,b?b->w:0,b?b->h:0);
            }
            std::string trays;
            if(settings.dock)for(const auto& m:State::monitorState()->monitors())if(online(m) && docks.contains(m->m_id)){
                const auto layout=dockLayout(m);const auto& state=docks.at(m->m_id);const auto b=layout.displayed(state.panel,state.reveal,settings.burnHide);
                const auto indicator=layout.indicator(state.panel,m->m_size.x,m->m_size.y);
                if(!trays.empty())trays+=",";
                trays+=std::format("{{\"monitor\":{},\"edge\":\"{}\",\"reveal\":{},\"capacity\":{},\"offset\":{},\"indicator\":{},\"indicator_box\":[{},{},{},{}],\"box\":[{},{},{},{}],\"sensor\":[{},{},{},{}]}}",
                    m->m_id,Minimize::edgeName(layout.edge),state.reveal,layout.capacity,layout.offset,state.indicator,indicator.x,indicator.y,indicator.w,indicator.h,b.x,b.y,b.w,b.h,
                    layout.sensor.x,layout.sensor.y,layout.sensor.w,layout.sensor.h);
            }
            return std::format("{{\"enabled\":{},\"hidden\":{},\"effect\":\"{}\",\"edge\":\"{}\",\"order\":\"{}\",\"shape\":{},\"surface\":{},\"color\":[{},{},{}],\"active\":{},\"minimized\":{},\"restored\":{},\"draws\":{},\"presentation\":\"{}\",\"dock_style\":{},\"hide_animation\":\"{}\",\"fire_indicator\":{},\"timer_armed\":{},\"animations\":{},\"docks\":[{}],\"windows\":[{}]}}",settings.enabled,effectsHidden,settings.effect,settings.rightEdge?"right":"left",settings.bottomToTop?"bottom-to-top":"top-to-bottom",settings.shape,settings.surface,settings.rgb[0],settings.rgb[1],settings.rgb[2],records.size(),requests,restored,draws,settings.waybar?"waybar":settings.dock?"dock":"stack",settings.dockStyle,settings.burnHide?"burn":"slide",settings.fireIndicator,tickArmed,animationsEnabled(),trays,items);
        }});
    }catch(...){cleanup();throw;}
    return {"Xetal Minimize","Animated theme docks and Fireball edge stacks","XetalEngine","1.7.1"};
}
APICALL EXPORT void PLUGIN_EXIT(){cleanup();}

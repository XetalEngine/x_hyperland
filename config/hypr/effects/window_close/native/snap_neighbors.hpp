// SPDX-License-Identifier: GPL-2.0-or-later
// Shared by both compositor adapters inside KDESnap.
struct Saved {
    PHLWINDOWREF window;
    Box normal, snapped, outer;
    WP<Layout::CSpace> space;
    Zone zone;
    Box work;
};
std::map<uint64_t,Saved> saved;

struct Frame {
    Point topLeft, bottomRight, minimum, maximum;
    Box outer(Box content) const {
        return {content.x-topLeft.x, content.y-topLeft.y,
                content.w+topLeft.x+bottomRight.x, content.h+topLeft.y+bottomRight.y};
    }
    ResizeTile tile(Box bounds) const {
        const double width=topLeft.x+bottomRight.x, height=topLeft.y+bottomRight.y;
        return {bounds, {std::max(1.,minimum.x)+width, std::max(1.,minimum.y)+height},
                        {maximum.x>0 ? maximum.x+width : 0, maximum.y>0 ? maximum.y+height : 0}};
    }
    std::optional<Box> fit(Box bounds) const { return client(bounds,topLeft,bottomRight,minimum,maximum); }
};
Frame frame(PHLWINDOW w) {
    auto t=w->layoutTarget();
    const auto ext=w->getWindowExtentsUnified(Desktop::View::RESERVED_EXTENTS|Desktop::View::INPUT_EXTENTS);
    const auto low=t->minSize().value_or(Vector2D{MIN_WINDOW_SIZE,MIN_WINDOW_SIZE});
    const auto high=t->maxSize().value_or(Vector2D{});
    return {{ext.topLeft.x,ext.topLeft.y},{ext.bottomRight.x,ext.bottomRight.y},{low.x,low.y},{high.x,high.y}};
}
std::optional<Box> fit(PHLWINDOW w,Box bounds) {
    return w->layoutTarget() ? frame(w).fit(bounds) : std::nullopt;
}

void rememberTile(PHLWINDOW w,Box normal,Box snapped,Box outer,Zone zone,Box work) {
    auto space=w->layoutTarget()->space();
    for (auto& [id,prior] : saved) {
        if (prior.space.lock()==space && overlap(outer,prior.outer,true)>.5 && overlap(outer,prior.outer,false)>.5)
            prior.outer={}; // A newly placed tile occupies this slot. Keep the old window's restore size.
    }
    saved.insert_or_assign(windowID(w),Saved{w,normal,snapped,outer,space,zone,work});
}

struct ResizeMember { uint64_t id; Box start; };
struct ResizeDrag {
    std::vector<ResizeMember> members; // The grabbed window is first.
    bool changed=false, shared=false;
} resizing;

bool currentTile(const Saved& tile, const SP<Layout::CSpace>& space, bool checkPosition=true) {
    if (!valid(tile.outer) || tile.space.lock()!=space) return false;
    auto w=tile.window.lock();
    if (!usable(w)) return false;
    auto t=w->layoutTarget();
    return t && t->floating() && t->space()==space && (!checkPosition || same(tile.snapped,box(t->position())));
}
Box placement(const SP<Layout::CSpace>& space,Box work,Zone zone) {
    if (zone==NoSnap || zone==SnapGeometry::Maximize || saved.empty()) return region(work,zone);
    std::vector<OccupiedZone> occupied;
    for (const auto& [id,tile] : saved)
        if (same(tile.work,work) && currentTile(tile,space)) occupied.push_back({tile.zone,tile.outer});
    return availableRegion(work,zone,occupied);
}
void beginResize(PHLWINDOW w) {
    auto it=saved.find(windowID(w));
    if (it==saved.end()) return;
    auto space=w->layoutTarget()->space();
    if (!space || !currentTile(it->second,space)) { saved.erase(it); return; }
    resizing.members.push_back({it->first,it->second.outer});
    for (const auto& [id,tile] : saved)
        if (id!=it->first && currentTile(tile,space)) resizing.members.push_back({id,tile.outer});
}

void followResize(Saved& driver,Box requested,const SP<Layout::CSpace>& space) {
    // If a peer closes, moves away or changes mode, continue from the last
    // accepted rectangles. Surviving windows keep the split already on screen.
    const size_t before=resizing.members.size();
    const auto driverID=resizing.members.front().id;
    std::erase_if(resizing.members,[&](const ResizeMember& member) {
        if (member.id==driverID) return false;
        auto it=saved.find(member.id);
        return it==saved.end() || !currentTile(it->second,space);
    });
    if (before!=resizing.members.size())
        for (auto& member : resizing.members) member.start=saved.at(member.id).outer;

    struct Member { Saved* saved; PHLWINDOW window; Frame frame; std::optional<Box> client; };
    std::vector<Member> members;
    std::vector<ResizeTile> tiles;
    for (const auto& original : resizing.members) {
        auto& state=saved.at(original.id);
        auto w=state.window.lock();
        const auto metrics=frame(w);
        tiles.push_back(metrics.tile(original.start));
        members.push_back({&state,w,metrics,{}});
    }
    const auto result=resizeTiles(tiles,members.front().frame.outer(requested));
    for (size_t i=0; i<members.size(); ++i) {
        auto& m=members[i];
        if (i && same(result.boxes[i],m.saved->outer,.01)) continue;
        m.client=m.frame.fit(result.boxes[i]);
        if (!m.client) {
            // Constraints or decorations can change mid-grab. Keep the last complete layout.
            auto t=members.front().window->layoutTarget();
            space->algorithm()->floatingAlgo()->setTargetGeom(native(driver.snapped),t);
            t->warpPositionSize();
            return;
        }
    }
    resizing.changed=true;
    resizing.shared|=result.shared;
    for (size_t i=0; i<members.size(); ++i) {
        auto& m=members[i];
        if (!m.client) continue;
        auto t=m.window->layoutTarget();
        if (!same(box(t->position()),*m.client,.01)) {
            t->damageEntire();
            space->algorithm()->floatingAlgo()->setTargetGeom(native(*m.client),t);
            t->warpPositionSize();
            t->damageEntire();
        }
        m.saved->snapped=box(t->position());
        m.saved->outer=result.boxes[i];
    }
}

void syncResize() {
    if (resizing.members.empty()) return;
    auto it=saved.find(resizing.members.front().id);
    auto space=it!=saved.end() ? it->second.space.lock() : nullptr;
    if (!space || !currentTile(it->second,space,false)) { resizing={}; return; }
    auto t=it->second.window.lock()->layoutTarget();
    const auto requested=box(t->position());
    if (!same(requested,it->second.snapped,.01)) followResize(it->second,requested,space);
    if (g_layoutManager->dragController()->target()!=t) {
        if (resizing.changed && !resizing.shared) saved.erase(it);
        resizing={};
    }
}

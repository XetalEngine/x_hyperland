// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <hyprland/src/desktop/view/Popup.hpp>
#include <hyprland/src/desktop/view/WLSurface.hpp>
#include <hyprland/src/protocols/core/Compositor.hpp>
#include <hyprland/src/protocols/core/Subcompositor.hpp>

namespace Minimize {
// A detached popup snapshot submits a pass for each textured surface. Clients
// can paint the menu on a child wl_subsurface of the xdg_popup.
inline PHLWINDOW popupSnapshotWindow(SP<CWLSurfaceResource> resource) {
    if (!resource)
        return nullptr;
    if (const auto role = dynamicPointerCast<CSubsurfaceRole>(resource->m_role)) {
        const auto sub = role->m_subsurface.lock();
        resource = sub ? sub->t1Parent() : nullptr;
    }
    const auto surface = resource ? Desktop::View::CWLSurface::fromResource(resource) : nullptr;
    const auto popup = surface ? Desktop::View::CPopup::fromView(surface->view()) : nullptr;
    if (!popup || !popup->getMonitor())
        return nullptr;
    const auto owner = popup->getT1Owner();
    return owner ? Desktop::View::CWindow::fromView(owner->view()) : nullptr;
}
}

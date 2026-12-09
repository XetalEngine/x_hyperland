// SPDX-License-Identifier: GPL-2.0-or-later
// Called before Hyprland records the first held button and locks its owner.
template<class InputManager>
void refreshKDEPointerForClick(InputManager& input) {
    if (captured || titlebarCaptured || !available() || input.hasHeldButtons() ||
        input.isConstrained() || g_pSeatManager->m_seatGrab || !input.m_forcedFocus.expired())
        return;
    const auto window=Desktop::focusState()->window();
    if (!window || !kdeMode(window)) return;
    const auto pointer=g_pSeatManager->m_state.pointerFocus.lock();
    const auto owner=pointer?Desktop::View::CWLSurface::fromResource(pointer):nullptr;
    if (owner && owner->view()==window) return;
    const auto point=Pointer::mgr()->position();
    if (!window->geometricBox(Desktop::View::IGeometric::GEOMETRIC_CURRENT).containsPoint(point) ||
        !titlebarUncovered(window,point))
        return;
    // Mapping or raising a window can change what is under a stationary
    // pointer. Core skips its click refocus when this window already has
    // keyboard focus, then raises and delivers to the old pointer surface.
    if constexpr (requires { input.refocusPointer(); }) input.refocusPointer();
    else input.refocus(); // 0.56 only exposes the combined native hit test.
}

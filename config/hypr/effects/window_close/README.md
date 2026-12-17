# Window buttons

A full, draggable title bar is available in all four window modes. In KDE it is on by default for most applications. In Individual, Force tiling and Force floating, hold **Super** over a window, click its gear, choose the app or window scope and check **Add a title bar above the app**. Click **Apply** to save. Clear it to use an app’s built-in controls. KDE preferences are stored separately from the other three modes.


**Theme → Window effects → Window Behavior** has **title-bar protection**, on
by default. When a floating window's header goes above its monitor or behind
Waybar, the native adapter moves it back into the monitor's usable area after
the drag ends. It keeps the same size, workspace and focus, uses normal position
animation and hands the corrected destination to Wobbly. At least a draggable
header segment remains reachable for oversized or partially off-screen windows.
Fullscreen/maximized windows, tiled layouts, active grabs, lock/input-capture
sessions and surfaces with application-owned placement are excluded.

The adapter uses logical work-area coordinates and decoration extents, including
exclusive-zone changes, negative output origins and fractional scaling. A native
reachability scan is bounded to four per second, with no subprocess/IPC polling.
It runs independently of modifier-button visibility. The profile-local
`behavior-settings.json` default is `{"titlebar_protection": true}`; a saved false
choice persists across updates and logins and is independent of theme presets.
This new adapter activates at the next login; never replace a mapped plugin.

Hold **Super** while pointing at a window to reveal a gear, minimize,
maximize/restore, and close buttons at its top-right corner. Minimize uses Fusion's existing
Minimize effect and its restore icons. Close sends the application's normal
close request, so unsaved-work dialogs still work.

The middle button floats a tiled window, maximizes a normal floating window,
and restores a maximized window. Restore uses Hyprland's remembered floating
size, clamps it to the current display's usable area, and keeps the whole window
inside it. Without a useful remembered size it chooses a smaller rectangle.
This reuses the compositor's per-window memory. A newly tiled application's
initial size is not mistaken for an actual previous floating size. The existing
per-application window-memory service and launcher's per-shortcut memory remain
in charge of restoring geometry across launches.

By default, releasing the modifier hides the buttons; Super-drag elsewhere continues to
move windows. Moving or resizing hides the buttons until the drag and its final
wobble/geometry animation have settled, including native motion blur. They then
return at the final corner when the window's chosen visibility mode calls for
them. This follows the window's live animation state, with no fixed delay;
unrelated settling windows do not hide the hovered window's controls.

The **gear** opens an editor populated from this window's effective settings.
**All windows of this app · remembered** is the initial Apply-to destination;
changing that destination keeps the values being edited. Applying an app choice
also removes the edited window's old override so its saved result matches the
preview; explicit overrides on other windows remain independent.
Choose the modifier, always-visible, nearby-pointer, or Off display mode; adjust
button size, six corner/edge positions, insets and nearby distance with sliders
and optional exact pixel values. While the editor is open, all four buttons stay
visible **on the actual target window**, even with Super released or Off selected.
The preview follows changes without saving them. Apply saves; Close discards
unapplied changes. **Reset this window to defaults** previews the global defaults
for this window only, and Apply keeps that reset. Outside the editor, the gear
appears **only with Super held**, even in Off mode. An individual window
override lasts until it closes; application choices persist across launches and
logins. Window overrides take priority over app choices, then global settings.
**Use inherited settings**, followed by Apply, removes the selected override. App matching uses the
exact initial application class; live windows use compositor lifetime IDs, so
closing one cannot transfer its override to a replacement window.

Workspace choices take precedence over these individual settings. Right-click
a numbered taskbar workspace → **Force modifier buttons**: Individual keeps the
existing behavior; On shows shared controls on every window and makes its gear
edit one workspace layout with live previews; Off hides every artificial control,
including the gear and Super-triggered buttons. On can override the global enable
switch for that workspace. Switching back to Individual preserves app/window
choices. The gear editor's reset affects the workspace only while editing On.
In a forced-tiled workspace, maximize/restore stays within the tiled layout;
the Tile control is hidden where floating is forced. See `workspaces/README.md`.

**KDE mode** adds a real compositor title bar above ordinary application windows,
including apps with their own header controls. It contains the title, gear,
minimize, maximize/restore and close. The bar reserves space outside the client;
it is 30 logical pixels tall with the default 18-pixel buttons, or
`max(28, button size + 12)` for other sizes. Floating client content keeps its
size. Maximization reserves the bar inside the usable display area; true
fullscreen hides it. A new bar near the upper panel moves the floating window
down just enough to remain accessible. Its background follows the theme unless
a manual color is chosen.

Drag anywhere in the bar, including its top edge, without Super; double-click
the title area to maximize/restore. Mouse motion goes through the compositor's
native drag controller. Both press and release are captured together, with no
clicks sent through to the app. Menus, popups, tooltips, override-redirect windows
and windows with an explicit no-decoration rule are excluded.

Fresh installations give Fusion Files (including externally opened folders),
Control Panel, Fusion Settings and KVM Settings the added KDE title bar and hide
their built-in minimize/maximize/close buttons. These remain independent choices:
use the window gear's **Add a title bar above the app** switch and the app's
**Settings → Appearance → Show window buttons** (Files uses **Configure → Browsing
→ Appearance**). Setup and the factory-reset archive seed the same choices.
Existing saved app and window choices are retained. The Start menu keeps its
separate frameless popup rule.

In the gear editor, **Add a title bar above the app** defaults to on for ordinary
apps and the four desktop tools above; media players and dedicated popups keep
their own defaults. **Show overlay
controls** defaults to **Off** in KDE mode. This also keeps duplicate overlay
buttons off Fusion apps with built-in headers. Existing saved app and
window choices are preserved. All overlay options remain visible and editable
while the title-bar box is checked; they apply when the extra bar is absent.
Choose Automatic/Always/nearby/modifier to enable overlays, select **Only this
window** or **All windows of this app**, and Apply. Super reveals the gear even
when both the bar and fallback controls are hidden. Toggling the title bar keeps
the overlay visibility and position choices. Persistent app choices live in
`kde-rules.json`, and window-only choices in the session's
`xetal-windowbuttons-kde-rules.json`. Standard app/title rules and workspace
On/Off settings are preserved for the other modes. Previews and saves carry their
profile identity, so changing modes cannot apply a stale editor to another profile.

**Snap layouts operate only in KDE workspaces.** Drag an ordinary floating app
to a left/right edge for halves, or to a corner for quarters. Hold at the top
edge and release to **maximize**. The same gesture reveals the compact diagram
picker: move down into it to choose halves, quarters or thirds instead. Stay
over a target for at least 180 ms and release to place the window in the preview.
Top-edge maximize uses the app's normal maximize state; Restore returns it to
its pre-drag size and position, clamped onto the destination display.
Wobbly retains the normal maximize corner anchors during this placement, so it
uses the same spring transition as the maximize button.
Crossing a monitor boundary quickly does not snap. Escape cancels snapping;
holding Ctrl before starting a drag bypasses the layout targets. Drag the border
between snapped windows to resize both as you move the pointer. This works for
stacked quarters, side-by-side windows and a half beside two quarters. The divider
stops when an app reaches its size limit. The picker follows the adjusted edges
of occupied neighboring slots on that workspace. Drag a tile away to recover
its pre-snap size, including after a shared resize. Resizing a free edge
independently ends that window's snap state.

The gear editor's **Snap layouts · all KDE workspaces** group has its own
**Apply snap settings** button. Its `snap-settings.json` preference is kept by
updates. Native plugin changes load at the next login. Other workspace modes,
modal/transient dialogs, pinned/grouped windows and placement-owned shell
windows are excluded. Target rectangles use each output's logical work area,
reserved title-bar space and the app's minimum/maximum size. Layouts that cannot
accommodate those constraints are not offered as a preview.

The native adapter observes drag release and hooks drag initialization separately
from Wobbly's existing hooks. It samples native drag motion immediately, including
the first usable grab, rather than waiting for a repeatedly postponed pointer
timer. Output initialization or a monitor layout change recomputes the target
without discarding the active drag. Native release paths that finish their grab
before sending the button event retain the last valid drag threshold.
It draws through normal rectangle render passes;
there are no extra input windows or framebuffer captures. If its optional hooks
cannot attach, they are rolled back and the existing title bars/controls remain
available. `hyprctl xetal-windowclose` reports `snap_layouts_supported` and
`snap_layouts_enabled`, plus `snap_gesture` with the active threshold, zone and
preview/picker rectangles. Zone 10 is maximize; the existing 1–9 layout IDs are
unchanged. Pre-snap size is held only for the lifetime of that window;
the existing geometry-memory service still handles app relaunches.

`tests/check-snap-layouts.py PLUGIN DIRECTORY` exercises real input in a fresh,
private compositor session. `--first left|right|top|palette` chooses the first
gesture, `--titlebar` tests the Fusion title bar, and `--hotplug` changes the
monitor layout during that first grab. It checks maximize/restore, halves, the
picker, drag-away size restoration, Escape, Ctrl, short dwell and resize bypass.
`--wobbly-plugin PATH [--wobbly-first]` covers both plugin load orders. Optional
`--capture` records the preview when nested rendering supports screencopy; on
the NVIDIA test host that capture times out, so the native geometry/input results
do not claim compositor pixel validation.
The Wobbly fixture disables focus/map shivers and resets springs between test
grabs because that headless output does not advance render-driven physics. Its
grab, release, maximize and placement hooks still run in both load orders.

With the title bar disabled, Automatic mode uses the pinned compositor's Wayland decoration requests and
nonblocking X11 GTK/Motif property replies. It reads protocol state without
changing client decoration negotiation. These are frame-ownership hints, not a
universal list of visible buttons; frameless clients may need an Always override.
Without Wayland decoration negotiation the client owns its frame. X11 properties
are refreshed while evaluating controls; pending queries are discarded on window
close or unload. No synchronous X11 round trips run in the rendering path.

`native/titlebar.hpp` implements a sticky, reserved top decoration with mouse
input extents and `PART_OF_MAIN_WINDOW`. Its normal OVER pass participates in
Wobbly, snapshots, stacking and rendering on every intersecting output, below
popups. It is never drawn as a post-window overlay or hidden during movement.
Extent changes wait for motion/Wobbly to settle so the mesh source does not change
mid-drag. Existing KDE rules without a `titlebar` field default to enabled;
standard rules do not acquire that field. The editor checks the loaded adapter's
capability before sending it, so a code update remains usable before next login.

**Button background** defaults to **Auto**, which matches the predominant color
of the window directly beneath the controls. A continuous opaque backing covers
native icons and text in the gaps as well as under the buttons; the glow still
pulses above it. **Manual** provides a color dialog and **Pick from screen…**
eyedropper. Both preview on the actual window before Apply. Cancelling a color
dialog restores its previous draft color; Escape cancels a screen pick without
changing it. Background choices follow the same app/window scope, inheritance,
reset and save rules as position and size. Existing six-field rules automatically
gain Auto without changing their other choices or rewriting their files on load.
Screen picking uses `hyprpicker` when available, with the existing `slurp`/`grim`
tools as a fallback. It does not copy colors to the clipboard or save screenshots.

Configure or disable them in **Fusion Settings → Hotkeys → Window buttons…**:
enable switch, Super / Alt / Super+Shift, size, corner distance, and gentle pulse.
The accent follows `theme/current.colors`; theme application and rollback both
reload the renderer. These controls do not rewrite `keybindings.conf`.

Hyprland does not universally supply the title bars that another window manager
may have drawn. This adapter complements applications without window controls.
It does not replace application decorations or force unsupported decorations.

`model.py` validates `settings.conf`; `controller.py` checks for external edits,
saves atomically, activates the setting, and rolls back on failure. The updater
treats it, `rules.json` and `kde-rules.json` as personal preferences. Fresh installations enable the controls.
`page.py` supplies the themed Hotkeys dialog. `scripts/session.sh` starts the
controller for this compositor session; there is no persistent system service.
On Hyprland 0.57, the gear editor prepares its own local IPC adapter using the
running compositor's version. Direct native gear launches therefore support live
title-bar preview and Apply even without an inherited Fusion command PATH. The
0.56 session keeps its original command format.

`window_settings.py` supplies the gear editor; `rules.py` and `native/policies.hpp`
validate its overrides. Window-only overrides live under the compositor's runtime
directory. Saves check for external edits and roll back if the native reload fails.
Live previews exist only in compositor memory. They end when the editor or target
closes; a bounded heartbeat lease also removes them if the editor crashes or stops
responding. Preview updates are asynchronous and coalesce slider changes. Their
buttons still respect window stacking, locking, dragging and Wobbly settlement.

The **Floating title drag · all windows** section appears in both window-control
editors. A normal click passes straight through to the application. A no-Super
drag starts only after the left button has been held for 120 ms and moved at least
2 logical pixels. The two sliders adjust these global thresholds; **Apply drag
settings** saves them in `drag-settings.json` for the next gesture. The updater
preserves this preference. Text selection, native title-bar dragging, Super-drag,
and per-monitor Wobbly timing keep their existing paths.
The grip starts at the visible upper border with no vertical inset. It captures
the actual press position and keeps that window if quick motion leaves its
bounds during the hold delay; the original grab point follows the pointer.

`native/background.hpp` samples before drawing the controls, in their owning
window's render stack. It downsamples only the backing rectangle to 40×12 pixels,
at most four times per second when stationary. Fenced pixel buffers are read only
after completion, with zero-wait polling; no synchronous desktop screenshots or
GPU wait are used for Auto. A quantized histogram groups similar background
shades and rejects minority text/icon colors. Sampling accounts for output scale,
rotation and the working framebuffer's color description. Temporary GL state is
restored, caches are bounded and closing windows/unloading releases their buffers.

`native/plugin.cpp` uses cancellable compositor input events and a render-pass
element inserted in the owning window's stack, so other windows and panels cover
its controls naturally. Only a left-button press on a visible button is intercepted;
release must still be over the same visible button and window. It uses weak window
references, hides during locking, input capture and file drags, and sends
`CWindow::sendClose()` rather than terminating a process. Its timer sleeps when
there are no visible controls or settling windows to follow. No Hyprland function hooks are patched.

Separate native adapters support x86-64/OpenGL **Hyprland 0.56.2**
(`efb50993780079460b0cbed1363e2166a2de1d9f`) and **0.57.2**
(`11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`). A mismatched compositor,
headers, or renderer is rejected. Builds require the existing compositor
development dependencies plus Cairo, Pango and json-c headers/libraries (included
with the existing GTK development dependencies); each source/ABI build gets
a unique `.so` path so loaded libraries are never overwritten. Updating a loaded
native adapter takes effect on the next login; settings apply immediately.

Run `python3 test_window_close.py` for preference/rollback checks. From the
repository root, `python3 tests/check-file-drag-and-close.py OUTPUT_DIR FILES_BUILD`
tests real pointer/keyboard input, browser uploads, folder drops, ignored/accepted
close requests, disabling, changing the modifier, and preserving Super-drag.
It creates its own compositor, D-Bus session, browser profile and file fixtures,
with XWayland disabled. It never targets the parent compositor with test input.

`tests/check-window-buttons.py PLUGIN OUTPUT_DIR` checks tiled/floating restore,
maximization, screen fitting, addressed minimize/restore, cancelled clicks, and
normal close requests in a disposable compositor. The native geometry unit
checks include negative output coordinates, portrait work areas and size limits.
Add `--workspaces-only` to check workspace layout enforcement, native drag/release,
shared settings/previews, Off under Super, Individual restoration and GTK menus.
Add `--rules-only` to exercise the real gear editor, all display modes, app/window
inheritance, no-modifier actions, bounds, reload and window lifetime. Add
`--preview-only` to exercise the real editor's sliders, current-value loading,
app Apply, window-only reset, discard, crash recovery and preview expiry. Add
`--native-only` to exercise Chrome's own maximize/restore button and title-bar
double-click repeatedly without a minimize reset. All browser/toolkit preferences
are isolated beneath the test's `/tmp` directory.
Add `--background-only` for real rendering and eyedropper checks: a contrasting
toolbar/content fixture, bright native marks, changing dominant colors, covering
gaps, preview/Apply/discard, picker cancellation and saved-color reload.
Add `--titlebar-only` for reserved top geometry, sizes, cancelled clicks,
fullscreen/maximize, brim dragging, subsequent Super-drag, the real gear editor,
per-window opt-out and mode isolation. `--kde-only` exercises the opt-out's legacy
decoration-hint fallback. `test_titlebar.py` runs the production painter, native
rule reader and 1,320 geometry/hit-target cases without a compositor.

Run `QT_QPA_PLATFORM=offscreen python3 config/hypr/effects/window_close/test_drag_settings.py`
from the repository root for threshold persistence and slider checks.
`tests/check-floating-text-drag.py` also checks stationary clicks, 1-pixel slips,
fast moving taps, text selection, deliberate header drags, and both Wobbly switches.
Add `--files-only` to `tests/check-file-drag-and-close.py` for file transfers,
changing Ctrl mid-drag, replacement confirmation, view menus and real Ark ZIP/tar.gz
extraction. Its host-facing input devices are disabled only in the private test
compositor so ordinary desktop pointer movement cannot interfere with the checks.

The Window controls editor always opens as a centered, resizable floating dialog. Its `fusion-window-controls` rule owns placement, so stale tiled/maximized window-memory records cannot expand it across a KDE workspace. The bottom corner also provides a resize grip. Regression: `tests/check-window-controls.py` maps the real dialog in an isolated compositor with stale saved states.

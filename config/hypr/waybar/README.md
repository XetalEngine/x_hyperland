# Taskbar

The empty-bar context menu has icons for **Options**, **Show/Hide Update Ready**,
**Show/Hide Pinned Apps**, **Minimized Field Settings**, and **Start Menu Settings**.

One network shortcut sits at the start of the system tray area, before the
other tray apps, clock and Power. Every theme and bar arrangement keeps that
order, including after a theme switch. It opens the network quick panel and
the full Network settings page. The redundant NetworkManager tray icon is
hidden with `tray.icons["nm-applet"] = false`; the applet keeps running for
network authentication and notifications. Other apps retain their tray icons,
ordering, icon overrides and click behavior.

The network glyph follows the bar foreground instead of using a fixed dark
Ethernet image. Mystery 98 uses highlighted text for its green tray surface.

Check all theme/mode/scale combinations with:

```sh
xvfb-run -a env GDK_BACKEND=x11 python3 -m unittest discover -s tests -p test_tray_network.py -v
```

**Theme → Window effects → Minimize → Dock location → Inside Waybar** shows all
open apps on that display in a stable strip. A Fireball appears behind minimized
apps; restoring or renaming a window keeps its button in place. Optional window
titles appear beside the icons, and M1/M2 labels disappear. This mode never
auto-hides. Click to restore a minimized window or focus an already open app.
The + button and workspace mode selector precede the app strip in every layout.
**No effect** shows plain icons and stops flame timers, while retaining optional
titles and the same app buttons. It defaults to titles on and still animates
windows into their own icons. The actual focused app has a subtle theme-accent
background, cleared when no window is focused. Session-local icon geometry
guides the minimize/restore animation, including moved or scrolled app buttons.
Every theme and layout places the clock on the
right, after the system tray and immediately before Power. Explicit module
visibility choices remain respected.
Switching back restores the usual minimized-workspace labels and desktop dock.
Colors follow the Minimize theme/custom accent, and GTK's animation preference
controls the small flame animation. Unmapped and destroyed task buttons stop
their timers. `cffi/running-apps` uses `workspaces/taskbar.so`; it reads bounded
compositor snapshots off the GTK thread and retains widgets by address and PID.
The numbered workspace buttons use the same window identities and app artwork.
Waybar displays its native icons until the first compositor snapshot is ready.
Hover previews address the exact window, including apps with duplicate titles.

Drag an app icon beside a workspace number onto another workspace to move that
window. The whole destination button accepts the drop, including an empty
workspace or a workspace on another display. The icon lifts under the pointer,
its original dims, and the destination gains a theme-colored outline. Release
to move the window and stay on your current workspace. Dropping outside the
workspace buttons or pressing Escape cancels the move. A click focuses the
window as usual. To close that window, right-click its icon and choose **Close**
at the bottom of the menu. In **Inside Waybar** mode the app strip offers the
same Close action and supports dragging windows onto workspace buttons.

Drag open-app buttons to reorder them on their display. A lifted, theme-colored
tile follows the pointer while neighboring buttons glide aside with a short
ease-out animation. The dimmed original marks its prospective slot, and a solid
accent line keeps the insertion point clear. Holding near the edge scrolls a
crowded strip. Release settles the tile into place; Escape animates back to the
original order without saving the preview. GTK's animation preference also
controls this movement. Dragging does not activate or restore a window. Focus,
title changes, minimizing and restoring retain the order. New windows append
and closed windows disappear. Session-local order files also retain the layout
through theme changes and Waybar restarts; they are discarded with the login.
Minimize/restore targets follow the reordered buttons.

Right-click an open app to **Pin to Waybar** or **Change icon…**. Persistent,
icon-only pins sit directly after the workspace mode selector and before open
apps in every theme. Closing an app leaves its pin available; every click on a
pin launches the application again, so Kitty opens a new terminal each time.
Applications that enforce a single instance handle that launch themselves.
The separate open-app buttons still focus or restore their specific windows.
Drag a pin to lift its icon and slide neighboring pins aside, just like an open
window. The accent line marks the new slot. Dropping saves the order across
displays and logins. Escape or dropping outside the strip returns the pin to
its original position. With GTK animations disabled, pins move immediately.
Pins and running apps share their application icon, custom artwork and GTK icon
theme, including live theme changes. Pin menus offer **Unpin from Waybar** and
**Change icon…**. Matching dividers mark the ends of the pin strip and follow
its width as pins are added or removed. **Hide Pinned Apps** hides the strip and
both dividers on every display. **Show Pinned Apps** restores the saved order.
The settings links open the corresponding Theme section in Fusion Settings.
**Show/Hide Update Ready** follows the update button's actual visibility and
clears any older ready-only suppression when explicitly toggled.

Installed desktop IDs and StartupWMClass identify applications, never window
titles. Unrecognized apps can choose their launcher when pinned. Custom artwork
is copied into the profile and saved separately in `launcher/bar-apps.json`;
updates preserve it and `launcher/bar-pins.json`. All displays refresh together.
Popup dismissal handles lost grabs, unmapping, Escape and output crossings;
callbacks finish before the menu is destroyed, and later right-clicks can reopen.

On a fresh install, the taskbar sits at the top and **Mixer** is the only visible
audio control. CPU usage, RAM usage, temperature, disk usage, **Keep awake** and
the **Keys button** also start hidden. All other items in **Options** start
enabled. Right-click the taskbar to change individual items or choose **Show all
items**. The power popup also shows system metrics.

**Network & Bluetooth** is one icon with no label. It follows the active Wi-Fi
or Ethernet connection, preferring the physical default route when both are
connected. A VPN does not replace the underlying connection icon. Offline
connections use a dimmed icon; the tooltip shows connection and internet status.

Click it for the themed network popup: internet connectivity, Ethernet, Wi-Fi,
VPN and Bluetooth are together. Wi-Fi and Bluetooth have explicit radio switches;
the other buttons open connection settings and device management. Status refreshes
are read-only and do not scan, connect, disconnect or change radio settings.
The popup shares the power menu's placement, theme, Escape and outside-click
dismissal, including bottom taskbars and scaled monitors.

The shared snapshot is `quick_panel/network_status.py`;
`scripts/panel-status.py network` emits the icon for Waybar. The popup is opened through
`scripts/quick-panel.sh network`. Theme rearrangements retain this single module.

## Workspace transitions

Adding or closing an empty workspace uses a 220 ms slide-and-fade transition.
The horizontal row grows or contracts smoothly, including the + button and
controls beside it. Repeated changes continue from the current position.
GTK's animation-off setting skips the transition.

Cube faces keep their local 1–10 labels during compositor configuration reloads;
internal workspace IDs do not flash on screen. The workspace mode indicator
updates before painting too. The existing cube limits remain: at least four
workspaces and at most ten per display, with close controls only on empty sides.

`workspaces/button.c` prepares labels and metadata before the frame is laid out.
`workspaces/motion.h` retains presentation by workspace identity across Waybar's
button rebuilds, animates row width and positions, and fades snapshots of removed
buttons. Native buttons retain their app icons and click handlers. All callbacks
and snapshots are released when the module reloads. The regular installer build
in `workspaces/build.sh` includes this code.

After replacing these shared libraries locally, restart the session-owned Waybar
child so it loads the new binaries. A configuration reload alone can retain the
previous libraries in memory; the compositor and other apps need no restart.
An already open Settings process also caches its theme-layout code. Close and
refresh that process when updating the layout generator, preserving any draft
before retiring it, so subsequent theme changes use the updated pin order.

Native pointer/layout checks run in a disposable X server; the integration check
observes real Waybar frames on two isolated Hyprland outputs:

```sh
xvfb-run -a env GDK_BACKEND=x11 python3 config/hypr/waybar/workspaces/test_close.py
xvfb-run -a env GDK_BACKEND=x11 python3 config/hypr/waybar/workspaces/test_mode.py
xvfb-run -a env GDK_BACKEND=x11 python3 config/hypr/waybar/workspaces/test_motion.py
python3 tests/check-workspace-transitions.py /tmp/fusion-workspace-check-new
```

Run these commands from the repository root. The pointer suites require
`xdotool`; the integration check uses the shared nested-session isolation helper
and never clicks the real desktop's add/remove controls.

## Audio shortcuts

Right-click Waybar and open **Options → Audio** to show or hide **Output volume**,
**Volume slider** and **Mixer** independently. **Now playing** and **Microphone**
have their own checkboxes in the same section. If you previously hid
**Volume & slider**, all three output controls start hidden after an upgrade.

The **Mixer** button beside the output volume slider opens the app mixer popup.
The volume percentage opens the full Audio settings window. These bar shortcuts
focus and raise the exact requested window, including its pointer-input order
above a maximized window in KDE mode. They do not change the background window's
maximized state or either window's geometry. The handoff ends after activation
and cancels on user input; it is not an always-on-top or focus-stealing rule.

See the [audio guide](../../../docs/AUDIO.md) for devices, monitor outputs and the
fixed main-volume strip.

## Tray clicks

Left-clicking an application's tray icon reveals its most recently used window
on its existing monitor and workspace. A click on another monitor switches to
the window; it does not move the window or its workspace. Repeated clicks keep
the window visible. Minimized windows use the same restore path as taskbar clicks.

If the application is still running but has no window, the click asks it to
reopen one and focuses it when it appears. Right-click menus, middle-clicks and
scroll keep the application's native behavior. Menu-only applets without a
window also keep their normal menu. Items that cannot be identified uniquely
fall back to Waybar's normal handling.

The existing `cffi/bar-options` module includes `tray/activation.h`. It intercepts
left clicks before Waybar's app toggle, matches the attached D-Bus menu endpoint
(or an exact unique title for menu-less items), and calls `scripts/tray-activate.py`.
Window ownership comes from the item's D-Bus process, including its children and
process start time. No global focus policy or application-specific launch command
is changed. The helper runs only on clicks; unknown items, timeouts and bar
teardown have a bounded fallback. GTK double/triple-click notifications are
consumed to prevent an extra show/hide toggle.

The regular installer/update build already compiles this module. Check the real
tray, three monitors, native menus and widget teardown in a private session with:

```sh
python3 tests/check-tray-activation.py /tmp/fusion-tray-check-new
```

## Media indicator

Now playing shows the current title and elapsed playback time. It refreshes once
per second, follows pause/resume and seeking, and shows the full title and artist
in its tooltip. Click to pause/resume, right-click for the next track, or
middle-click for the previous track.

The `mpris` configuration in `config.json` deliberately sets `interval: 1`:
Waybar defaults to refreshing only on player events, which leaves the clock
stationary between clicks or metadata changes. Its `{dynamic}` field contains
only title/artist, with a matching 20-column title limit so long titles are
shortened rather than omitted. Elapsed time is outside that text budget.

Total duration is omitted because live streams can advertise an unknown length
as a very large integer. This prevents that value from occupying the title's
space or appearing in the tooltip. The player still supplies the elapsed time.

These settings use Waybar's built-in MPRIS module and survive theme changes.
See [Waybar's MPRIS options](https://github.com/Alexays/Waybar/wiki/Module:-MPRIS).

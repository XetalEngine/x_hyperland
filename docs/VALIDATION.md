# Validation

## Restart and power-off stalls — 6 December 2026

One previous boot spent 90 seconds stopping its login scope before systemd
killed four Python processes. The journal did not record their script names.
Another boot lost the tray before Echo received its stop request. Its user
service still had a pending stop job 53 seconds later when the forced restart
was recorded. The keyboard compiler warnings visible on the console came from
compositor startup. To investigate a recurrence, compare the timestamps for the
power request, the last pending stop job and any timeout in the previous boot.

```sh
journalctl -b -1 -o short-monotonic -g 'reboot|poweroff|Stopping|timed out|Killing|Ctrl-Alt-Del'
```

Fusion now listens for logind's confirmed shutdown notification. It gives
desktop-entry services belonging to that compositor up to 3.5 seconds to exit
with their display and audio available. Apps saving under their own shutdown
inhibitor keep control of that interval. On compositor exit, the session launcher
signals its own helpers in parallel and gives them a shared eight seconds. It
uses kernel process handles for any escalation and logs the helper name and PID.
Effect controllers unwind the signal handler before taking their thread-event
lock.
[logind shutdown notifications](https://systemd.io/INHIBITOR_LOCKS/)

Disposable guests booted from the online and offline 0.0.0.368 ISOs with
the revised scripts loaded into RAM. A fixture app saved through its display
socket before teardown. With a helper ignoring termination, QEMU recorded a
guest reboot in 8.57 seconds and a guest power-off in 8.76 seconds. A cooperative
helper allowed power-off in 0.60 seconds. Canceling a scheduled restart kept the
app running. The installed Echo binary exited cleanly in 0.16 seconds with a
private Waybar tray, Wayland display, PipeWire and an empty offline profile.
It also exited in the display-first control run. The precise cause of Echo's
53-second wait in the original session remains unknown.
Fresh installer staging, update activation and rollback also passed in a
temporary home.

```sh
python3 tests/test_session_shutdown.py
python3 tests/test_plugin_startup.py
```

## VPN setup and packaged support — 6 December 2026

The Network page passes 10 fixture tests, including native WireGuard routing,
literal filenames during import, canceled file selection, and editor launch
errors. The installer suite passes 46 tests and the update-dependency suite
passes nine: a service-only plugin does not satisfy GUI support, and missing
VPN editors request foreground Setup before any desktop activation.

With the packaged plugins installed, Xvfb/private-session checks opened all
four native editors (OpenVPN, OpenConnect, L2TP and WireGuard) and imported
disposable OpenVPN/WireGuard profiles into their review windows. All six passed;
no profile was saved or activated, and the saved connection list was unchanged.
The actual three plugin libraries also loaded through libNM/GTK. This verifies
editor availability and import, not a connection to a provider's VPN server.

The Arch/CachyOS package recipe includes the GUI packages and is shared by
fresh setup, foreground update setup and both ISO dependency paths. See
[Network and VPN connections](NETWORK.md) for packaging and rebuild requirements.

## Network tray readability and grouping — 6 December 2026

`tests/test_tray_network.py` renders the retained network shortcut with the full
GTK bar stylesheet and every built-in palette: 34 themes × three modes × 1×/2×
scale = 204 passing renders. It checks font glyph availability and measures
visible glyph ink against the actual painted background (at least 3:1 contrast).
GTK's offscreen capture returns logical pixels at both scales. The suite exposed
and fixed Mystery 98 light-mode tray foreground contrast.

Six bar-style tests pass, including all theme/arrangement orderings, preservation
of unrelated tray orders and stylesheet parsing across mixed theme palettes.
The single network shortcut precedes the tray; the clock remains after the tray
and immediately before Power. The duplicate NetworkManager applet icon is hidden
by its exact ID, without stopping the applet or changing other tray overrides.

## Shortcut exports, focus, monitor authorization and theme defaults — 6 December 2026

- Six native Proton CTest suites pass, including the new launcher-link tests
  and page actions. A real CLI fixture launches the same shortcut ID before and
  after arguments, environment and working-folder edits and sees the new values.
  Desktop/favorite exports are idempotent; user deletions and unrelated files are
  preserved. All 21 Start Menu shortcut tests pass, including dynamic desktop
  entries and refreshed names.
- All 31 wallpaper browser tests and 12 shared activation tests pass. The native
  `tests/check-wallpaper-focus.py` check uses a private compositor with
  `follow_mouse=0`: cold and cached windows become focused, and a virtual wheel
  changes selection before any click. The same session passes the native GTK
  Waybar menu suite; it never acquires the real login seat.
- The monitor suites pass 15 tests, and the administrator launcher passes nine.
  Rules are parsed by the installed `visudo` using private fixture files; tests
  cover validation failure, changed executable digests, revoke, canceled
  authentication, exact arguments and display permission cleanup. No test
  installs a rule on the host. TaskManagerOG 1.1.1 also rendered its administrator
  window under UID 0 in a private user/network namespace and Xvfb using AppImage
  extraction, both directly and using `fexecve` on an open executable descriptor.
  This confirms the root-mode GUI path, not host-level privileges.
- The preset suite passes 41 tests, including all 34 designs × three modes
  defaulting to Gallery sidebar while an existing explicit layout is preserved.
  The repo, ISO Studio source and extracted verified online/offline 0.0.0.366
  payloads already use the same sidebar default. Existing ISO files were not
  rewritten by these UI changes. The selection-marker preview was rendered with
  Off, Glass curve and Ink line using the actual Fusion Files stylesheet/icons.
- Settings-profile coverage includes Proton launcher registrations/artwork and
  monitor compatibility preferences. Machine-local monitor sudo approval is
  excluded from archives so loading preferences cannot grant root access.

```sh
ctest --test-dir config/hypr/control_panel/.build --output-on-failure -R '^proton_'
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/launcher -p test_shortcuts.py -v
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/wallpaper -p test_browser.py -v
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/theme -p test_presets.py -v
python3 tests/check-wallpaper-focus.py /tmp/new-focus-report
```

## Quick calendar button readability — 6 December 2026

The compact calendar's `min-height:0` style allowed Qt to compress its buttons
below their text height. In Modern, a footer button had only four pixels of
content height for a 17-pixel font. Added explicit calendar button dimensions,
14-pixel footer labels, readable focus/hover colors and enough preferred popup
height. Short displays scroll the calendar instead of crushing the controls.

`config/hypr/quick_panel/test_clock.py` renders the complete theme catalog in all
three modes and checks button font metrics, text content rectangles, viewport
visibility, focus/hover layouts, short-screen scrolling and both footer actions.
All 34 themes × 3 modes passed at 1× and 2× scale (204 rendered popups); the full
quick-panel suite passed all 35 tests at 2×. The Modern popup and footer contact
sheets for every theme/mode were also inspected. To retain PNGs and measurements,
set `HYPERFUSION_CLOCK_REPORT` to a report directory when running the suite.

```bash
QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= QT_PLUGIN_PATH= python3 -m unittest discover -s config/hypr/quick_panel -p test_clock.py -v
```

## Updater log following — 6 December 2026

The log now enters follow mode when update progress first appears after release
notes, not only when the window opens during an active update. Refreshed commit
notes no longer reset an active log to the top. Scrolling up still pauses
following, and returning to the bottom resumes it. The text cursor follows the
tail together with the scrollbar.

Both transition regressions failed before the fix. All 21 updater UI tests pass
with `QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= QT_PLUGIN_PATH= python3 -m
unittest discover -s config/hypr/updates -p test_ui.py -v`, including existing
manual-scroll, bounded-log-tail and release-note reading-position checks.

## Modern/Raw theme preparation — 6 December 2026

Reproduced the reported update preparation failure headlessly: 32 of 34 designs
rendered successfully; Modern and Raw failed because the renderer tried to
import intentionally nonexistent modules. Live Settings already supported
both designs. Shared compositor-default dispatch repairs the discrepancy while
retaining Raw templates and the actual renderer diagnostic.
See [the cause and maintenance requirements](UPDATES.md#theme-preparation-modern-and-raw).

The corrected [theme suite](../tests/test_theme_rendering.py) passed all 204
catalog/mode/fresh-or-update render cases, plus installer preservation and
diagnostic checks (three unittest methods). It also passed with no compositor
available on PATH. Real `0.0.0.360` → corrected `0.0.0.366` staged upgrades for
Modern and Raw completed merge, configuration validation and transaction
activation in disposable homes, retaining saved themes and custom Waybar CSS.

The rebuilt online and offline ISOs passed 136 packed-image checks. Both booted
to the graphical installer (online BIOS, offline UEFI) and reran the 204 theme
cases from shipped source. The initial guest attempt found a test-fixture
dependency on installed Hyprland; only version detection was isolated, and both
images were rebuilt and checked again. Results are recorded in each local
builder's `TESTING.md` and the `0.0.0.366` release's `validation.json`.
These checks did not repeat a full target-disk installation, physical-hardware
coverage or Secure Boot validation. Historical counts do not replace running
the catalog-driven suite for future releases.

## Pinned apps launch new instances — 6 December 2026

Every Waybar pin click now launches its desktop entry again instead of first
focusing a matching window. This lets Kitty open additional terminals while
retaining launcher overrides and each application's own single-instance rules.
Open-app buttons continue to focus/restore their specific windows. Removed the
unused pin activation helper and updated the launcher regression to verify
repeated launches with matching windows present on multiple displays.
The app identity/icon and pin suites pass (13 tests). Installed the Python
helpers directly; the next click uses them without restarting Waybar or
changing saved pin order, icons or launcher preferences.

## Proton uninstall button label — 6 December 2026

Downloads → Installed now labels its existing removal action **Uninstall
Selected**. Selection handling, confirmation, prefix/app preservation and
in-use protection are unchanged. Native build and the isolated `proton_page`
test pass. Installed the rebuilt panel and source with unchanged Proton
preferences; its existing process declined idle release, so the label takes
effect when that process restarts. Backup:
`~/.local/state/hyperfusion/manual-updates/proton-uninstall-label-20261206-035037/`.

## Animated Waybar app reordering — 6 December 2026

Open-app reordering now previews the destination during the drag. Existing
buttons glide to their new positions over 220 ms with cubic easing, while a
slightly lifted tile uses the actual app icon, title, bar background and theme
accent. The original tile dims; its insertion line stays fully legible. Input
regions move with the painted buttons, but insertion tests use final positions
to avoid oscillation. A stable strip-wide GTK destination prevents moving
buttons from breaking an active drag. Crowded strips still scroll at the edge.

Only a successful drop saves the order. Escape and rejected drops slide back
to the original order; the strip handles rollback rather than also running
GTK's return animation against a moving source. Hover previews are suppressed
during a drag. GTK's animation preference disables the movement. Frame-clock
callbacks stop at rest and are removed during teardown; minimize targets are
republished at the final allocation.

Validation passes: native module build, GTK lifecycle suite, and real-pointer
tests for intermediate animated positions with matching input regions, reduced
motion, the theme-colored line, edge scrolling, Escape rollback/retry, normal
click/menu behavior, minimized windows, restart persistence, closures, PID reuse
and teardown during a drag. The isolated Wayland suite verifies live preview,
Escape followed by another drag, exact minimize targets and restart retention.
`git diff --check` passes.

Installed the module/source into the live profile and refreshed Waybar through
its existing supervisor. Preference hashes, all three displays' saved app
orders and minimized windows remained unchanged; the new module is loaded and
Hyprland reports no configuration errors. Backup and verification manifest:
`~/.local/state/hyperfusion/manual-updates/waybar-drag-motion-20261206-034543/`.

## Reorder open Waybar apps and audit saved settings — 6 December 2026

Open-app buttons support dragging before/after another window, with a solid
theme-accent insertion line and edge scrolling for a crowded strip. Dragging
does not launch, activate or restore windows. Ordering uses window address/PID
identities, keeps duplicate titles independent, and retains positions through
focus, rename, minimize and restore. New windows append and closed windows are
pruned. Private atomic session files retain each display's order through theme
changes and Waybar restarts. The native minimize target geometry follows the
new button allocation. GTK teardown cancels pending drags safely.

Default Settings already registers the recent persistent preferences through
the shared update ownership registry. Its category descriptions now explicitly
identify System Monitor/sudo, Minimize controls, pin order/custom artwork,
Quick Access order and Recorder options. A real archive round trip restores
all of these together, including custom icon bytes and launcher associations.
Factory defaults now explicitly clear Waybar icon overrides/associations so
they cannot be copied from a personalized source profile. Running-window order
stays in the compositor session rather than exporting ephemeral process IDs.

Validation: native Waybar modules build cleanly; the GTK taskbar lifecycle and
real-pointer reorder suites pass, including both drag directions, the accent
line's pixels, crowded-strip scrolling/drop, canceled drags, normal clicks,
minimized windows, source closure, PID reuse and teardown during a drag. The
isolated Wayland menu suite also passes, verifies exact native minimize targets
after a real pointer drag, and confirms the order survives a Waybar restart.
Default Settings passes 31 backend/archive tests and 6 offscreen UI tests.
`git diff --check` passes.

Installed the taskbar module/source and settings catalog/factory changes into
the live profile. Waybar restarted under its existing supervisor and loaded
the new module; the inactive Settings cache was retired. All saved preference
hashes and minimized windows were unchanged, each display wrote a private
`0600` session order file, and Hyprland reported no configuration errors.
Rollback files and the verification manifest are in
`~/.local/state/hyperfusion/manual-updates/waybar-task-order-20261206-032816/`.
Existing factory archives were not rebuilt from the personalized live profile.

## Matching Waybar icons, settings links and pin order — 6 December 2026

Pinned and running apps now use the same canonical application icon and GTK
renderer. Explicit artwork overrides remain intact; both strips follow the
selected icon theme at the same size. Fusion Files, KVM Settings, Control Panel
and the root Fusion Settings launcher share the existing launcher icon mapping.
Pin drags show a solid insertion line in the theme's border color. Every theme
and variation retains workspace mode → pins → open apps across repeated changes.

The background menu's Show/Hide Update Ready action follows the actual update
button, including an existing ready-only suppression setting. Toggling clears
that legacy flag and shows/hides the button as labeled. Minimized Field Settings
and Start Menu Settings select their exact sections through both cold launches
and resident-window IPC without applying a theme or discarding drafts.

Validation: 13 launcher/pin checks, GTK taskbar lifecycle checks, actual forward
and backward pin drags with insertion-line pixels, warm IPC routing, page routing
and draft preservation passed. All theme/variation order checks passed. The
two-output Wayland integration verified matching pin/task icon identities and
sizes, update visibility toggles, settings menu entries, pin persistence, menu
reopening after output crossings, and the native Options suite. Evidence is in
`/tmp/fusion-waybar-icons-menu-2/` and `/tmp/fusion-waybar-icons-*.log`.
The complete five-test theme suite (including every palette's GTK CSS) and two
search-catalog checks also passed. The live built-in Settings entry exposed a
legacy Home icon, so its generated launcher default now uses the Settings icon;
the regression test uses that real generated entry instead of a mock.

Installed with a backup at
`~/.local/state/hyperfusion/manual-updates/waybar-icons-order-20261206-025604/`.
The previous Settings process closed normally, then its cache and the inactive
Start Menu cache were refreshed. The new Settings process uses the current
layout generator; live Start Menu and Minimize links selected the correct tabs.
The original Settings workspace, position and size were restored. The session
supervisor restarted only its Waybar child, which loaded all three updated
libraries. Live icon identities, configuration order, installed hashes and
unchanged preference hashes were verified; Hyprland reported no config errors.

## Persistent Waybar pins and popup recovery — 6 December 2026

An icon-only pin container follows the workspace mode selector and precedes
open apps across every theme/layout. Running-app menus expose Pin/Unpin and
Change icon only. Pins persist after closing their windows; clicking one
activates a matching window on the current display when possible, or launches
the installed application. Per-app icon overrides and explicit launcher
associations live in a separate, locked, atomic user file; custom artwork is
copied into the profile. Updates preserve this state and the existing pin order.

The old Options module reproduced a permanently stale menu when right-clicking
on alternating outputs after leaving a popup. The shared popup lifecycle now
handles deactivation, unmapping and lost grabs as well as selection completion.
It defers destruction until GTK activation handlers finish, clears owner slots
and resets the capture controller. Pins and workspace-mode menus use it too.

Validation: 12 launcher/pin checks, 18 update-preservation checks, all theme
arrangements, the fresh-install defaults check, GTK taskbar lifecycle tests and
real drag/reorder checks passed. The icon picker was exercised with custom image
accept/cancel. `tests/check-waybar-menus.py` reproduced the old failure and passed
the fixed behavior on two isolated Wayland outputs, including hover-only
crossings, alternating popup grabs, app-specific menus, pin ordering, persistence
after closing the app, and Unpin/Change icon actions. Screenshots were inspected.
Evidence: `/tmp/fusion-waybar-menu-before-3/` and
`/tmp/fusion-waybar-menu-after-3/`.
Installed live with a backup under
`~/.local/state/hyperfusion/manual-updates/waybar-pins-menu-20261206-023415/`.
The supervised Waybar child loaded all four updated modules; the inactive
launcher preload was refreshed. Both minimized windows and saved preferences
were retained, installed hashes matched, all six live windows resolved to
launchers, and Hyprland reported no configuration errors. No reboot was needed.

## Waybar defaults, focus background and exact minimize targets — 6 December 2026

Inside Waybar starts with No effect and window titles on. Its title checkbox is
the first control in a single Minimizer panel; the Dock behavior tab is hidden
for this mode. Defaults resets the selected mode, while explicit saved choices
survive mode switches. The app highlight uses the theme accent independently
of custom flame colors and follows the actual active window, clearing on a
desktop click rather than leaving the last-focused app highlighted.

No effect now controls flames only. Minimize and restore retain their eased
travel animation, with adjustable Travel time. Waybar publishes atomic logical
icon bounds per output, including margins and scrolling. The compositor reads
a bounded, fresh geometry snapshot at the start of each transition and targets
that app's exact icon. Stale/invalid geometry is rejected; stopped bars remove
their snapshots. No target-file reads occur during rendering, and settled bars
leave the native animation timer idle. Both supported native adapters include
the same behavior (Minimize 1.7.0).

Validation: 29 Minimize tests, GTK app-strip checks for active-window changes,
desktop deactivation and live theme colors, and the fresh-install defaults
check passed. Real top/bottom Waybar integration checks passed for exact targets
with titles off/on, plain-icon minimize/restore animation, idle rendering,
button stability and cleanup. Wide/narrow Settings previews were inspected.
Evidence: `~/.cache/hyperfusion/waybar-polish-20261206/` and `flight-1/` beneath it.
The tour pictures and instructions reflect the new defaults and motion; all six
tour checks and the offline Chrome gallery check passed. The native fallback
task-button checks passed too. Production files and binaries were installed
live, Waybar and the inactive Settings preload were refreshed, and Minimize
1.7.0 was activated while preserving both existing minimized windows. Saved
preferences and installed-file hashes were verified; no compositor config
errors were reported. This follow-up did not rebuild ISO images.

## Persistent Waybar apps, click focus and tour gallery — 6 December 2026

Inside Waybar now keeps every open app on its display in a stable button strip;
only minimized windows have Fireballs. Restore, rename and focus changes retain
button identity and position. + and the window-mode selector precede the strip.
Exact window addresses disambiguate hover previews for duplicate titles.
Inside Waybar also offers No effect: plain icons and immediate minimize/restore,
with optional titles and no animation timer. All theme/layout combinations keep
the clock on the right after the tray and immediately before Power.

Network Details has grouped Property/Value columns, readable labels and row
copying. Default Apps promotes File types & advanced defaults above its cards.
System Monitor has Configure, Set default and Run as sudo controls sharing the
existing hotkey action, validation, authentication and rollback path. Changing
or resetting that application preserves its shortcut and unrelated bindings.

The click-focus regression was reproduced with the real desktop's on-demand
keyboard layer: the layer gained keyboard focus while the previous app remained
active, so clicking that same app skipped refocusing. The native pointer adapter
now keeps keyboard focus on the active app when hovering over the desktop in
click mode, including after Waybar activation. Actual outside clicks clear
activation while retaining desktop keyboard input. Hover-focus mode, grabs and
modifier gestures retain their behavior.
The isolated test verifies the active window clears, desktop shortcuts work,
hovering back does not focus, and a content click restores typing in that same
window. Floating, KDE and tiled content-click tests pass with all native effects.

The offline tour includes pictures of all 35 dock choices, both Waybar effects
and the classic stack. All 38 pictures come from the existing Settings artwork/preview widgets.
Style names are searchable, and enlarged pictures work with mouse and keyboard.

Validation: 19 Settings tests, 28 theme-layout tests, 28 visual-service tests,
44 installer tests, 27 Minimize tests, 6 tour tests and 15 dashboard/tour-link
tests passed. GTK app-strip/fireball tests passed, including duplicate titles,
restoration, reduced motion, monitor filtering, failed reads and teardown.
The three updated module-order tests also passed across every theme/variation.
Real top/bottom Waybar checks passed in a private compositor, including No effect
minimize/restore with no new compositor draw frames. The new focus case
failed before the repair and passed afterward with desktop keyboard input.
The guide was checked in Chrome over file:// at desktop and phone widths, with
both reading modes, all pictures, search and lightbox; no JavaScript errors or
network requests. Settings screenshots were inspected with fixture data.

Evidence: `~/.cache/hyperfusion/waybar-running-apps-20261206/check-4/`,
`~/.cache/hyperfusion/settings-followup-20261206/` and
`/tmp/fusion-click-focus-13/`. No ISO rebuild was part of this follow-up.

## Settings pages, Quick Access and a dock inside Waybar — 6 December 2026

Fusion Settings Network now uses adapter icons with connection badges, selected
interface Connect/Disconnect actions, details, saved-connection editing and a
Control Panel Network shortcut. Wi-Fi selection retains the radio and BSSID.
Input and Recorder use illustrated cards and labeled sliders; Apply/Discard
still govern edits. Fresh recording profiles resolve the recipient's Videos
folder, falling back to `~/Videos` when XDG returns the home directory itself.
Quick Access draws the same insertion position that the drop saves.

Minimize has **Dock location → Inside Waybar**, with optional window titles.
Existing native task buttons show animated Fireballs without M1/M2 labels;
they keep their window-specific restore handlers. This mode does not auto-hide
or leave a second compositor dock. The previous desktop dock settings survive
switching modes. Old settings migrate without changing the selected mode.

Validation passed:

- 32 Settings tests, including adapter actions and Input drafts; the final
  network timer/selection adjustments also passed all 7 Network tests.
- 19 Recorder tests, including synthetic media validation and Videos fallbacks.
- 2 fresh-install checks for portable recorder and effect defaults.
- 5 native Files checks (three cases plus setup/cleanup): insertion positions,
  persisted order, cancellation, ordinary sidebar file transfers and selection.
- 25 Minimize model, controls and native helper tests; a final targeted preview
  check after the explanatory-text adjustment.
- GTK suites for Fireball painting/title toggles/lifecycle, workspace click
  routing, and workspace motion. A temporary extracted xdotool package supplied
  the pointer test dependency without installing a system package.
- Real top and bottom Waybars in a disposable Hyprland 0.57.2 session: two
  minimized windows, icon/title modes, pointer restore of the correct window,
  no separate dock, idle compositor rendering, mode switching and close cleanup.

Fusion Files, the Waybar workspace module and the native Minimize adapter built
successfully. Updated production files and binaries were installed into the live
profile. Cached Settings/Files and the session-owned Waybar were refreshed. The
new Minimize adapter was loaded while no windows were minimized. The user's
selected dock mode, input, theme, recording and RAM Cache preferences were retained.

Evidence and previews: `~/.cache/hyperfusion/settings-network-input-20261206/`;
the successful compositor run is `waybar-integration-4/`. Previous live files
and a hash manifest are in
`~/.local/state/hyperfusion/manual-updates/settings-network-input-20261206/`.
These changes are in the repository and live profile; this validation did not
rebuild or publish ISO images.

## Disk Visualizer selection and deletion — 5 December 2026

System Cleaner now accepts Delete and Shift+Delete in the disk tree and map,
with the existing permanent-deletion confirmation and Cancel as the default.
Ctrl-click toggles selected items and Shift-click selects a range; map ranges
are between sibling tiles. Right-clicking a selected tile preserves the batch.
The helper validates all selected targets before removal and eliminates nested
duplicates. The successful-operation path refreshes materialized rows by ID,
removes deleted branches, and updates cached totals and map contents without
resetting the tree. Expanded and collapsed rows, scroll position, and the
current map folder survive. Pagination excludes loaded IDs after size changes.

Validation passed: **30 Python scanner tests** and **7 Qt checks** (five test
cases plus initialization and cleanup). The complete native Control Panel also
built successfully. Disposable fixtures cover actual Ctrl/Shift clicks,
keyboard deletion and cancellation, path-editor shortcut isolation, batch
context-menu deletion from the map, retained row identities/expansion/scroll,
nested selection deduplication, invalid-batch rejection, hard-link ownership,
pagination after deletion, and the helper's pipe protocol. Personal files and
the ISO library were not used as deletion fixtures.

Build and checks:

```sh
cd config/hypr/control_panel
python3 -B -m unittest test_disk_scan
cmake -S backend -B .build -DBUILD_DISK_VISUALIZER_TESTS=ON
cmake --build .build --target disk_visualizer_tests CachyOsTools --parallel 4
QT_QPA_PLATFORM=offscreen dbus-run-session -- .build/disk_visualizer_tests
```

The updated helper, source and executable are installed in the live profile;
the previous files are backed up under
`~/.local/state/hyperfusion/manual-updates/disk-visualizer-20261205-193803/`.
Test logs and the fixture screenshot are in
`~/.cache/hyperfusion/disk-visualizer-fix-20261205/`.

## Samba shares after reboot and computers with the same name — 4 December 2026

The host and test VM both identify as `hyperfusion`. The VM advertised
`192.168.1.173`, but the host resolves that hostname to its own loopback address.
Fusion Files now uses the discovered address when opening a saved computer from
Network or its sidebar, while retaining its name as the saved identity. Copying
an address, opening a new tab and forgetting session logins follow that address.
A subsequent discovery can update it after an address change.

Control Panel's native Network page invoked `refreshNetworkShares` through Qt,
but the method was not invokable. Initial page entry and the main Refresh button
now dispatch correctly. While Shared folders is visible, a bounded status check
runs every five seconds without overlapping requests. It preserves selection,
reports configuration errors instead of presenting zero shares, and retains the
last successfully read rows during a temporary error.

The VM's terminal output additionally confirmed root-owned mode 0600 on
`/etc/samba/smb.conf`; normal-user `testparm` could not read it. New configurations
now receive mode 0644 explicitly. Existing unreadable configurations offer
**Repair share visibility…**, an administrator action that validates and backs up
the file before changing its permissions. Three regression cases exercise real
temporary file modes under umask 077, preserved contents/private credentials,
and a rejected validation that must leave the configuration private. Validator
responses are isolated fixtures; these tests do not require a Samba server.

Both native applications built successfully. Eight focused suites passed **87**
checks: Network 15, saved computers 11, navigation 20, credentials 8, first frame
8, Samba status 9, Network page 10 and share paths 6. Existing optional live
checks were skipped in those isolated suites. A separate native Control Panel
probe passed **9** checks covering initial entry, manual refresh, service stop
and restart, selection, read-error reporting and recovery. It used temporary
command fixtures and did not change the host's Samba configuration or services.

A separate real Fusion Files window, private D-Bus session and private settings
opened the actual VM through the saved Network sidebar. KIO listed both `home`
and `xetal`. Opening the protected `home` share displayed the authentication
dialog. No password was entered or saved, no shared files were changed, and a
successful authenticated login was not part of this check. Anonymous SMB share
enumeration independently confirmed both names and denied folder access.

Evidence, native probes and screenshots are in
`~/.cache/hyperfusion/samba-share-fix-20261205/`. The VM's existing shares did not
need to be recreated. Its supplied terminal captures confirm both the private
configuration mode and the normal-user read failure.

The changed sources and both executables were installed in the live profile.
The idle Files and Control Panel caches were retired gracefully and restarted;
the running executable hashes match the new builds. RAM Cache preferences were
restored, and the prior files are backed up under
`~/.local/state/hyperfusion/manual-updates/samba-share-fix-20261205-031113/`.
The subsequent configuration-permission fix was installed with an additional
backup ending `20261205-032148`; the refreshed panel binary was verified again.

## NAS discovery parity with Control Panel — 4 December 2026

Control Panel's direct NetBIOS query found `LS220DC8E` at `192.168.1.237`, while
Fusion Files' KIO listing missed it. Files now runs that query alongside KIO's
existing discovery. The helper uses literal arguments, a six-second timeout,
bounded output and cancellation that discards stale results. It accepts active
file-server names, excludes workgroups and merges with KIO's canonical host keys.
The discovered address is saved for online checks; a failed address check retries
the stable hostname. Concurrent updates preserve a newer address from another
instance. Browsing and saved logins retain their hostname URLs.

Native checks passed: NetBIOS helper **6**, Network **15**, saved computers **10**,
credentials **9**, navigation **20**, and first-frame startup **8**. The **43**
installer tests passed. Fixtures cover actual NAS reply structure, duplicate and
invalid names, missing/broken tools, literal arguments, timeout, cancellation,
immediate stop, address persistence and address/name retry with data-free
loopback sockets. The installer explicitly includes the distro's `nmblookup`
package and checks for the command.

The opt-in live discovery check also passed on the actual LAN: Fusion Files
found `LS220DC8E`, saved `smb://ls220dc8e/` and its discovered address, and reported
**1 online, 0 offline**. The NAS answered a TCP connection to port 445. No share
was opened or authenticated to during this check. Results and the native preview
are in `~/.cache/hyperfusion/nas-discovery-20261204/`.

After installation, the refreshed cached Fusion Files process independently
discovered and saved the NAS in the live profile. Its executable checksum
matches the build, and RAM Cache remains enabled. The previous executable and
changed files have a rollback backup under the manual-updates directory.

## Network layouts matching This PC — 4 December 2026

Network now shares This PC's section headings, tile dimensions, selection
painting and ME captions. It offers ME, 7, 10, 11 and all four D variants, with
its own saved style and per-style section expansion. Help is a permanent
connection icon that opens the existing offline guide. The upper section grows
with saved computers; the lower section fits two complete rows before adding
its own scrollbar. Narrow headers wrap their connection and style controls.

The Release executable built successfully. Native suites passed: Network
**14**, saved computers **8**, credentials **9**, This PC presentations **21**,
navigation **20**, and first-frame startup **8**. The four Python appearance
tests passed too. Optional live-network discovery and browser-launch checks
were skipped; Help activation was verified with an isolated opener, and password
service operations used a private test bus.

Network checks exercise every style, keyboard/middle-click destinations,
selection restoration, collapsed sections, independent preferences, sidebar
persistence, filtering and two-row resizing. Visual captures of all eight
layouts caught and verified the fix for Qt's default item sizing clipping the
tile contents. The MED label fits at the active theme's padding. Existing This
PC palette checks passed in dark, light and high-contrast modes. Its reopened
window test now waits for the asynchronous appearance renderer before asserting
control visibility, matching the existing first-frame startup behavior.

Sources and the executable were installed with a rollback backup. The cached
Network window and idle folder router were refreshed; the running executable's
checksum matches the new build, and the user's RAM Cache setting was preserved.
Checks and layout captures are in
`~/.cache/hyperfusion/network-layout-20261204/`.

## Network credentials and Help launching — 4 December 2026

The Network page now has Saved Credentials beside its connection/scan controls.
The dialog shows network login metadata from KWallet, removes only the selected
username's pair, compacts remaining KIO login entries and reports storage errors.
It also clears matching KPasswdServer authentication entries. A separate action
forgets temporary session logins, with SMB alias handling and no dependency on
a saved wallet entry. Already-open connections can remain authenticated until
Files is restarted; the dialog explains this.

Help now starts `xdg-open` asynchronously with the complete encoded local URI
and section. It reports missing files, a missing launcher and unsuccessful
launches, and removes stale cached activation/workspace tokens. The same helper
is compiled into Files and Control Panel. Both Windows and Linux sections
opened successfully in the actual default browser through the new helper.

Seven focused CTest suites passed: network, saved computers, credentials,
private-bus session removal, first-frame startup, navigation and file pickers.
Credential checks cover KIO key parsing, unrelated-secret exclusion, selected
username removal, preservation/renumbering of other users, concurrent additions,
read/write/removal errors and dialog routing. The D-Bus check runs with its own
password-service fixture, verifies the host/protocol/user arguments and aliases,
and exercises missing-service and error responses. The tests use disposable
credentials and do not remove existing user logins.

Native themed previews of the credentials dialog and Network page passed.
Help tests check actual opener arguments (including spaces, `#` and the Linux
section) and the visible failure message. Artifacts and the real-browser check
are in `~/.cache/hyperfusion/network-credentials-20261204/`.

Eight update-dependency checks passed. The installer suite passed 42 checks
initially and found a hardcoded `/home/xetal` example in the new sharing guide.
Replacing it with `/home/yourname` made the remaining portability check pass.
Arch, Fedora and Debian package sets now explicitly include KWallet development
support required by the credential backend.

The complete feature record is [Changes since 0.0.0.352](CHANGES-SINCE-0.0.0.352.md),
linked from the repository README. Calendar features belong to 0.0.0.353; the
subsequent network work is also included in that record.

Matching sources, guide assets and rebuilt Files/Control Panel binaries were
backed up and installed. The cached Files and Control Panel processes and the
resident file-manager router now use the new binaries. RAM Cache preferences
were preserved, installed hashes matched source, and the application log was
empty. The running Network page was visually checked with the new credentials
button, saved offline computer, expanded sidebar and complete connection rows.

## Network discovery and correct Back history — 4 December 2026

Network now starts asynchronous KIO SMB discovery directly on its landing
page. Computers arrive as cards, with filter, scan/stop controls, a manual
connection action and a separate section for existing connection types.
The scan has a 30-second limit and is cancelled when hidden or left. URL
validation rejects executable/local targets and password-bearing discovery
URLs; host aliases are deduplicated without replacing the working target URL.
No shares are opened or authenticated during discovery.

Network shortcuts previously added an alias and then its redirect as separate
history visits. Back reopened the alias and immediately redirected forward
again. Redirects now replace the current visit, retain its state and Forward
branch, and ignore stale signals after navigation. The folder error page's
Back button also uses the correct history bound.

The network suite passed nine checks, with two optional live/visual checks
skipped in the isolated run. Navigation passed 19 checks (the separate pinned
theme fixture was skipped), first-frame startup passed eight, and file pickers
passed all 43. The optional live scan and themed captures also passed. Tests
cover Windows/Linux-style discovery records, invalid replies, alias merging,
keyboard/middle-click routing, every existing connection type, scan lifecycle,
and restoring selection after asynchronous results. Layouts were inspected at
1170×760 and 650×580.

The actual KIO scan completed in approximately ten seconds with all five
connection categories and no advertised computers at that moment. The Windows
host from the user's screenshot resolved and accepted a TCP connection on port
445; no SMB login or file access was attempted. This distinguishes reachable
file sharing from discovery. Avahi was installed but inactive, so DNS-SD-only
Linux/NAS discovery additionally depends on enabling that system service.
No firewall, guest-access policy or remote sharing settings were changed.

The sources and rebuilt executable were backed up and installed. A new Network
window opened in the running desktop with its final theme and no startup errors.
Existing Files windows were retained. A session-bound helper waits for the old
cached process's windows to close before using its guarded idle-release path;
it preserves the user's cache preference and leaves active transfers alone.

## Editable calendar days and persistent reminders — 3 December 2026

The calendar now uses native editable day cells, a fixed 28-pixel weekday header
and a 36-pixel ISO week-number column. Multiline notes save on focus loss or
Ctrl+Enter; Escape cancels. A private SQLite store in XDG_DATA_HOME keeps content
separate from desktop preferences. Concurrent edits use revision checks;
failed saves keep the draft and block changing the day/month or closing Settings.

The session reminder helper operates independently of Settings and RAM Cache.
It checks on login, note edits, notification-server changes and every 30 seconds
for date/resume changes. Today's notes trigger a compact notification through
the same server and 400-pixel layout as captures. Dismissals persist across
restarts, opening the calendar preserves the reminder, editing replaces it,
and clearing a note removes it. Previously shown reminders remain pending until
dismissed; old journal notes never shown do not become a backlog.

SwayNC 0.12.6 substitutes its normal timeout for a requested zero timeout.
Calendar reminders therefore use its persistent critical priority, for which
this profile sets timeout-critical to zero, together with resident=true and
expire_timeout=0. Other applications' notification settings are unchanged.
See the [upstream timeout implementation](https://github.com/ErikReider/SwayNotificationCenter/blob/v0.12.6/src/notification/notification.vala#L713).

All 23 storage, reminder and Qt editor checks passed, including privacy,
conflicting edits, disk errors, multiline input, header geometry, leap days,
midnight, delivery failures, expiry and restart/dismissal behavior. Three
session-client checks passed, including calendar-date routing to cached Settings.
The themed calendar was also inspected at desktop size.

`tests/check-calendar-notes.py REPORT_DIRECTORY` passed all ten integration
checks in a private Hyprland login and D-Bus with no physical input seat. It
uses the real SwayNC daemon: the popup remained visible beyond the capture
timeout, its action reused preloaded Settings, closing it persisted dismissal,
restarting the helper did not reshow it, changing today's note showed a new
reminder, clearing it removed it, and logout ended the helper. Screenshots of
the popup and the calendar it opened were inspected.

Production files were backed up and installed in the active profile, preserving
its existing session-script customizations. The cached Settings and Quick Panels
were released through their guarded idle paths, their cache choices retained,
and the updated Calendar opened successfully. The reminder helper is running
in the current login; no logout was needed. Disposable test profile copies
were removed after their processes exited; screenshots and results were retained.

## Capture notifications open their saved folder — 2 December 2026

Reproduced the recorder's exact `file-manager.sh --select` request: the native
Files process exited with status 0 before mapping any window. These external
selection requests bypass the prepared browser. The recent first-frame theme
gate left the initial window hidden while a directory job could release the
last application quit lock, ending the process before appearance initialization.

A pending first show now holds a temporary application quit lock until the
window is actually shown or the request is hidden/cancelled. This preserves the
finished toolbar on the first frame without disabling normal job/close lifetime
handling. Three real-event-loop regressions failed before the change and passed
after it: delayed theme, failed renderer and a cancelled pending show. All eight
first-frame cases, 19 navigation cases and 43 picker cases passed, as did the
seven capture-notification and two cache-routing Python checks.

The `--capture-actions` mode of `tests/check-ram-cache.py` passed all 14 checks
in a disposable Hyprland login with private D-Bus and no physical seat access.
A test notification service receives the real broker's notifications and emits
history-expiry/action signals. Screenshot Show in folder, recording Show in
folder and the recording's default action each open the correct external Files
window with caching enabled and disabled, then exit normally on close. Literal
spaces, percent signs, shell-like characters and ampersands remain in the paths.
Captured windows were inspected to confirm the requested recording is selected.

The corrected sources and native executable were backed up and installed.
Repeating the originally failing request opened the user's Videos folder in the
running desktop; existing cached Files and folder-routing services were retained.
No logout was required. Reproduce the isolated integration check with:

```sh
python3 tests/check-ram-cache.py REPORT_DIRECTORY BUILT_FILES_BINARY --capture-actions
```

## Reachable Start-menu favorite columns — 2 December 2026

Reproduced the reported disappearing favorites using the actual group context
action in a 780-pixel-wide menu. Moving the only group from column 0 to column 1
left all ten tiles in the saved JSON but hid every tile: the board suppressed
columns beyond its viewport, disabled its horizontal scrollbar, and reset any
horizontal scroll position to zero. Column 1 is valid saved data; moving it
back to 0 was a workaround for the presentation bug.

A subsequent tester screenshot also showed "The saved favorite layout is not
supported." That is a separate format error: column 1 alone passes validation.
An unsupported-version fixture reproduced the warning and the temporary
single-column fallback with all ten pinned apps, while preserving the original
file and disabling layout writes. The tester's actual JSON is needed to identify
which format field was changed; the column fix does not overwrite invalid state.

Overflow columns now remain in the scrollable board. Group moves reveal their
header, keyboard navigation reveals off-screen tiles, and dragging near either
horizontal edge scrolls and updates the drop target. Reopening an existing
off-screen layout reveals an occupied column without rewriting saved favorites.
Resizing retains group coordinates and tile placement. Empty groups explicitly
moved right remain visible too.

All 80 targeted checks passed across favorite layout/persistence, favorites,
search focus, shortcut editing, outside clicks and dismissal. New coverage
includes the context-menu move in both directions, existing columns 1 and 63,
resize persistence, empty groups, keyboard activation across columns, drops into
scrolled columns and drag-edge scrolling. A separate private Xvfb check dragged
the real scrollbar in both directions, verified all ten tiles remained present,
and captured the corrected menu for visual inspection. Tests used temporary
favorite state; no personal pins or layout files were changed.

The two production launcher files were backed up and installed in the live
profile. Its cached menu was refreshed through the guarded idle-release path;
no logout or desktop restart was required.

## Opening benchmarks and live-only RAM — 2 December 2026

The RAM Cache table now has four columns: Keep in RAM, Cached opening, On demand
and Live RAM. The static idle estimate column was removed. Existing launch
benchmarks and the artwork-dependent Settings times are retained.

The four new entries were measured using the normal installed launchers in an
isolated Hyprland 0.57.2 session on the Ryzen 9 7950X3D, with the Integra dark
theme and a 2560 × 1440 headless output at 120 Hz. No physical login seat or
user clipboard was used. Timing starts immediately before invoking the launcher
and ends at the compositor's matching `openwindow` event. It excludes subsequent
asynchronous thumbnail/device loading. Filesystem/font caches are warm; one
warm-up per case and mode is discarded, followed by five alternating measured
pairs. Assertions verify the output, process reuse with caching enabled, and
fresh app processes on demand. Clipboard keeps its collector running in both
modes, using 20 synthetic text entries and two 640 × 360 PNGs.

All 70 measured openings and 14 warm-ups completed. Median cached/on-demand
times, rounded to the nearest 10 ms for the UI:

| Application | Cached | On demand |
| --- | ---: | ---: |
| Fusion Files | 60 ms | 230 ms |
| Wallpaper Switcher | 150 ms | 300 ms |
| Taskbar Quick Panels | 150 ms | 330 ms |
| Clipboard History | 140 ms | 160 ms |

Quick Panels pools 20 samples per mode: five each for Clock/Calendar, Audio,
Network and Power. Hovering its timing cells shows each panel's results.
Exact medians, ranges, all samples, environment and the Files executable hash
are saved in [the benchmark record](benchmarks/ram-cache-2026-12-02.json).
Reproduce with `python3 tests/check-ram-cache.py REPORT_DIRECTORY BUILT_FILES_BINARY --benchmark`.
All five RAM Cache UI checks passed, including artwork-dependent opening
times, preference persistence, live totals and small-window scrolling. The
displayed numbers were checked against the recorded medians, and the new
four-column layout was visually inspected. The installed page was updated and
Settings refreshed without restarting clipboard capture.

## Expanded RAM Cache and stable Files startup — 2 December 2026

Fusion Files now waits for its initial theme, polishing and layout before
mapping the window. A delayed-renderer regression verifies that the first
visible toolbar already has its final height. Cancellation of a pending show
and renderer failure are covered too. Navigation and file-picker tests pass
with the asynchronous first-show contract, including the existing theme,
sidebar, preview, selection and save-confirmation checks.

RAM Cache adds Fusion Files, Wallpaper Switcher, Taskbar Quick Panels and
Clipboard History. The first three default on and preload at login; clipboard
popup caching defaults off while capture, pinned/recent history and clipboard
ownership remain active. Defaults and opt-ins survive settings backup/restore
and factory reset. Live per-app and total proportional memory refresh only
while the page is visible. Missing measurements remain unavailable rather than
being reported as zero, and small windows scroll without collapsing controls.

All 18 native checks in `tests/check-ram-cache.py` passed in a disposable
Hyprland 0.57.2 login with a private home, runtime directory and D-Bus session,
without physical seat access. They cover hidden startup, real RAM readings,
opening the requested folder in the prepared process, repeated show/hide,
disabling caches while windows are open, idle retirement, a wallpaper click
during startup, and clipboard capture/copy preservation across popup release.
Qt checks also cover reusable wallpaper controls after applying and rebuilding
the clipboard UI without losing history or accumulating shortcuts. The RAM
Cache page and Files toolbar were visually inspected. Existing session-owner,
wallpaper, quick-panel, clipboard and settings-profile checks passed.

The source and live profile are updated, with the previous files backed up.
Files, wallpaper and quick panels were prepared in the running login, and
Settings was refreshed through its guarded idle-release path. The existing
clipboard collector is retained to preserve this login's unpinned history;
the new clipboard popup cache lifecycle begins at the next login.

## Start menu on Super release and click dismissal — 2 December 2026

The default Start shortcut now toggles on release of either Super key. The
Super+R alias remains available. The hotkey editor accepts the existing
transparent switcher release observers alongside these bindings and displays
the left/right release shortcuts explicitly. Fresh profiles, saved defaults,
the tour and the taskbar hint use the new shortcut.

Pointer movement and focus changes now leave the menu open. Outside dismissal
requires a confirmed mouse click, including when clicking wallpaper does not
deactivate the Wayland window. Editor and capture protection cancels pending
clicks instead of dismissing when those interactions finish. The focus-loss
regression reproduced the reported unwanted close before the fix.

All 52 native integration checks passed in `tests/check-start-menu-key.py`
against Hyprland 0.57.2 and the real preloaded menu. Coverage includes holding
versus releasing either Super key, repeated open/close, bound and unbound key
combinations in both release orders, additional modifiers, mouse gestures,
unchanged Super+Tab event sequences and the hotkey-recording submap. The pointer
checks cover hover focus onto another real window, inside/outside clicks, click
delivery to that window, Super/Start toggles after focus leaves, avoiding reopen
on a Start-button release, and wallpaper hover/clicks. Input was restricted to a
disposable compositor without access to the login seat. All 90 targeted Qt menu,
favorites, shortcut-editor, focus, activation and outside-click checks passed.
The 18 hotkey editor, 5 tour and 19 compatibility checks also passed; the latter
included all four native Lua validation checks using the installed compositor.

## Existing KWallet startup — 28 November 2026

**53 targeted checks passed:** 21 wallet startup/handoff checks, 23 login setup
and recovery checks, 8 login protocol/session discovery checks, and one fresh
installer-render check. Coverage includes KWallet 5/6, the newer `ksecretd`
backend, startup ordering, reuse of an active provider, disabled/malformed
configuration, absent helpers, a bounded hung helper, and continuing desktop
launch after an optional wallet failure. Bash syntax, Python compilation and
patch whitespace checks passed.

The installed distribution's real `pam_kwallet_init` passed its environment
handoff through a disposable Unix socket. Other daemon/PAM cases used isolated
homes and controlled fixtures; no real wallet contents or browser profiles were
accessed. This is not a fresh authenticated CachyOS login or browser persistence
test. The tester's KDE/HyperFusion switching check remains the end-to-end
confirmation. Existing ISO images and system-owned login files were not changed.

## Complete Control Panel deployment check — 25 November 2026

The first local Appearance hotfix was linked against an older installed object
cache, which temporarily removed the Boot preferences and UEFI boot option tabs
from that executable. Both features remained present in the repository and
installed source. The replacement was built from scratch in a new directory;
the stale local build cache was archived and the complete executable installed.

All 17 GRUB editor checks passed against the clean build. The actual production
executable and its installed copy each passed the isolated navigation check:
35 tools, no navigation errors, and all five GRUB tabs present. The full-panel
capture confirms both restored tabs. Preview settings and D-Bus were isolated;
no boot menu or firmware changes were made.

## GRUB theme loading after a busy menu read — 25 November 2026

Opening Appearance during the editor's initial GRUB operation could mark its
catalog as loaded before starting the reader. This left both the theme shelf
and preview empty, even after the operation finished or the tab was reopened.
The installed theme reader returned all 33 presets and valid background paths;
the issue was independent of the BMW desktop theme.

The native Qt regression reproduced the blank list before the fix in both
stay-on-tab and return-after-loading cases. All 17 editor checks now pass,
including those cases, cancelled authentication, draft preservation, explicit
apply/recovery review and private-menu handling. The production Control Panel
built successfully, and the HP4-styled host preview was visually checked.
Tests used fixture helpers and read-only theme loading; no host boot menu or
firmware settings were changed.

## Visible Yay and Paru setup — 25 November 2026

Yay & Paru now shows both install buttons directly above search. Yay has a
Recommended badge and a highlighted button; installed helpers show their status
in the same cards. The existing reviewed installer and management menu are reused.
All 10 native AUR page checks passed with fixture helpers and terminals, including
direct-button selection, cancellation, installed-state refresh and repository-only
mode. The final HP4 layout was checked at 1100 and 760 pixels wide, and the
production Control Panel built successfully. No host helpers were installed and
neither ISO was rebuilt.

## Fresh-install review changes — 25 November 2026

Fresh profiles and factory resets now select BMW S1000RR HP4 in dark mode,
Midnight Pit as the fallback wallpaper, the ordered HP4 monitor wallpapers,
and Carbon Apex cursors. Packaged colors were regenerated for the taskbar,
terminal, notifications, Dolphin and lock screen. Existing-theme preservation
and portable profile rendering passed the 40 installer tests and 27 settings
archive tests; the affected rendering/archive checks were repeated after adding
the XMusic title-bar default.

Welcome's X and native close requests now close its generated companion consoles
before closing the main window. Escape remains a hide action, and Super+D can
recreate the dashboard. The 38 startup tests passed, including close targeting,
unrelated-window exclusion, native/button close, and failure/retry handling.

Software's successful repository refresh now shows a green checkmark and a clear
success message. Logs are collapsed under Show details; failure output and Retry
remain visible. The native catalog suite reported 15 passes and one optional
real-data preview skip. Its successful-dialog capture was visually checked, and
the production Control Panel executable built successfully. Package commands in
these tests used fixtures; no host package refresh or installation was run.

XMusic's extra KDE-mode title bar defaults to disabled. The shipped app rules,
fresh profile renderer and factory archive use the same curated defaults;
explicit per-window choices can still enable it. All 23 window-rule and settings
dialog tests passed, including native policy helpers.

These changes are prepared in source. Neither ISO was rebuilt during this review.
No compositor was restarted or nested compositor launched for these checks.

## Workspace row transitions — 25 November 2026

Workspace labels and the mode indicator now update before painting, including
the native button rebuild triggered by a compositor configuration reload.
Horizontal rows animate width and pill positions over 220 ms, fade entering and
removed pills, preserve workspace identity, and honor GTK's animation setting.

Three native GTK suites passed for add/close pointer routing, empty-workspace
guards, cube limits and feedback, mode switching, frame-by-frame local labels,
growth/shrink, interrupted transitions, hide/show, teardown and reduced motion.
Thirteen Python workspace transaction tests and two isolation checks passed.
The real Waybar integration check passed on two isolated Hyprland outputs with
an app icon: initial labels, adding a fifth side, rebuilding existing buttons,
removing the fifth side, and reloading Waybar. Painted frames retained local
labels and the existing mode; the + button moved through intermediate positions.
The parent compositor stayed running throughout. See the commands in the
[taskbar guide](../config/hypr/waybar/README.md#workspace-transitions).

## Nested compositor isolation and Ctrl+C — 25 November 2026

All 27 disposable compositor checks now build their environment through
`tests/nested_session.py`. The pinned Hyprland/Aquamarine runtime can probe DRM
and acquire a physical logind seat despite `AQ_BACKENDS=wayland`. A private
Wayland socket and runtime directory alone did not prevent that acquisition.
The shared helper explicitly rejects libseat acquisition, removes inherited
session/seat/VT identifiers and disables systemd environment publication. This
environment is only for tests, never for starting the user's real desktop.

Two regression tests passed for environment isolation and harness coverage.
Twenty-three native clipboard checks passed, including Unicode URLs through
Wayland and XWayland, source exit, rich text, image bytes, large copies and
excluded formats. Four virtual-keyboard scenarios passed with the shipped
Kitty configuration: active history search, Escape, Ctrl+C cancellation and a
held Ctrl across a focus change. Each scenario also copied selected text with
Ctrl+C in a second application and verified continued compositor operation.

Both native checks verified that the disposable compositor inherited no login
identity, opened no physical login seat and held no input/VT/DRM-card device
descriptors. The original parent compositor remained alive after each test's
teardown. Physical-key reproduction on the active desktop was deliberately
not attempted. These results confirm the isolation defect and its correction;
they do not establish the exact signal behind the reported earlier logout,
which left no compositor crash report.

```sh
python3 -m unittest discover -s tests -p 'test_nested_session.py' -v
python3 tests/check-clipboard-persistence.py /tmp/fusion-clipboard-check-new
python3 tests/check-terminal-history.py
```

## Tray activation on multiple monitors — 23 November 2026

Left-clicks on Waybar tray items now focus the app's most recently used window
on its existing monitor/workspace through the taskbar's restore/focus helper.
The tray's D-Bus owner and process start time identify its windows; matching a
window title alone is insufficient. An existing window receives no application
show/hide toggle. With no mapped window, an activatable item receives one native
activation request, followed by bounded waiting for its new window. Unknown
items and menu-only applets retain native handling. Right/middle clicks and
scroll are not intercepted. GTK's additional double/triple-click notifications
cannot leak a second toggle to the application.

Nineteen Python checks passed for ownership, unique menu identity, process reuse,
last-used selection, minimized/closed windows, menu applets and activation
failures. Bar-options persistence and the installer profile-delivery check also
passed. The extension builds with `-Wall -Wextra -Werror` through the existing
Waybar options build, with no new package dependency or separate Waybar fork.

Eight integration scenarios passed in a private D-Bus/Hyprland session with
three headless monitors, the real Waybar and a real Qt tray application:
GTK fallback/deduplication/timeout/teardown, one reveal from each monitor,
repeated clicks, most-recent-window selection, reopening a closed window with
one activation, and preserved right-click behavior. The native menu screenshot
was inspected. The real Echo tray owner also matched its existing host window
in a read-only check. Host windows/workspaces were not used as test fixtures.

```sh
python3 -m unittest discover -s config/hypr/scripts -p test_tray_activation.py
python3 tests/check-tray-activation.py /tmp/fusion-tray-check-new
```

## GRUB appearance permissions and authentication — 23 November 2026

The authenticated helper now handles one operation and exits. Appearance and
firmware reviews allow only their matching confirmation/cancellation before
exit; another operation must start a new `pkexec` process. The system's
`org.freedesktop.policykit.exec` policy requests `auth_admin`, without retained
authorization. The Qt client queues a new request while the previous helper
exits, so a fast second action cannot reuse its authentication or lose the click.

Theme publication explicitly sets public design directories to `0755` after
creation, independent of the helper's `077` umask. Authenticated loading repairs
older `0700` Fusion theme directories after checking their marker, regular
assets, ownership and permissions. It leaves boot configuration contents,
private state/backups, other themes and linked assets unchanged.

The 106 Python tests passed, including restrictive-umask publication, reopening
and preparing a saved picture, scoped legacy repairs, symlink rejection and
authorization lifetime. All 14 native Qt checks passed, including distinct
helper processes for load/apply, a shared process only for a review and its
confirmation, authentication cancellation, recovery review and subsequent edits.
The Control Panel build also passed. Tests used disposable boot trees and GUI
helpers; they did not apply a design to the host or change its firmware.

```sh
cd config/hypr/control_panel
python3 -m unittest test_grub_editor test_grub_appearance test_grub_options_firmware
QT_QPA_PLATFORM=offscreen QT_QPA_PLATFORMTHEME= .build/grub_editor_tests
```

## Apps first opening on multiple monitors — 23 November 2026

The preloaded Apps menu now starts without the inherited
`HL_INITIAL_WORKSPACE_TOKEN`. On Hyprland 0.57.2, that token overrode the menu's
monitor rule on its first opening and sent it to the login workspace. The menu
still chooses its monitor from the pointer and retains the saved size and
top/bottom taskbar placement. Ordinary application workspace tracking is unchanged.

Twenty-two launcher tests passed, covering startup, placement, focus handoff
and taskbar toggling. A separate Hyprland instance with three private outputs
and real compositor-issued startup tokens passed twelve openings, including a
fresh preload opened first on each monitor. The same regression check with the
original entrypoint failed on its first opening (center requested, left used).
The test does not restart the user's compositor or move the host pointer.

```sh
python3 tests/check-launcher-placement.py /tmp/fusion-launcher-placement-new
```

## Desktop integrations and remote desktop — 23 November 2026

The desktop integrations are present in the repository, installer and live
profile. This record distinguishes completed checks from remaining hardware
validation; it does not imply a rebuilt online/offline ISO release.

| Area | Completed checks |
| --- | --- |
| **Settings and state** | Separate picture/video folders, remembered media selection, search destinations, fake-hardware power transactions and rollback, display preview restore and persistence |
| **Control Panel remote desktop** | 28 native RDP tests passed, covering existing profiles/wallet behavior, outgoing VNC arguments and private credential environment, protocol switching, hosting state, queued actions, stable polling, preserved drafts, visible errors and cleanup |
| **Desktop services and installer** | 51 Python tests with 12 subtests passed, plus seven routing/lifecycle integration checks |
| **Incoming protocols and video** | An isolated nested Hyprland session exercised a real video decoder and VNC/RDP authentication with correct and incorrect passwords |
| **Outgoing VNC** | The actual Control Panel launch path passed TLS authentication, rendered-pixel checks, text clipboard transfer and clean shutdown against private X servers |
| **Sharing logs** | Live server output and fixtures verified ANSI/color/control removal and bounded complete-line tails. Twelve remote tests with seven subtests passed after the fix; these overlap the broader service suite and are not an additional total. New server processes request plain text, while existing logs are cleaned when read. |
| **UI lifetime** | GRUB readers, dashboard probes, Favorites jobs and credential workers disconnect callbacks before destruction. Navigation previews avoid GRUB authentication; integration checks use private compositor sockets without the real display/session bus. |

The live RDP page has displayed **Listening · waiting for a connection**.
That status and successful private authentication do not establish physical
screen capture or Windows client input/audio behavior. Nested pixel capture was
not reliable on the NVIDIA test session. Physical video playback, monitor
hardware controls, phone pairing/SMS, laptop-only power behavior and Windows
RDP input/audio still need hands-on checks. Tests do not send messages or change
the test desktop's hardware power policy. These UI fixes do not establish that
an upstream Hyprland compositor crash has been resolved.

From the repository root, repeat the isolated protocol checks with:

```sh
python3 tests/check-desktop-services.py /tmp/fusion-services-check-new
python3 tests/check-vnc-client.py
```

See the [remote desktop build/tests](../config/hypr/control_panel/rdp/README.md#build-and-checks)
and [recent changes and remaining work](DESKTOP-ROADMAP.md) for component
requirements, feature scope and deferred work.

## Hyprland 0.57.2 migration — 21 November 2026

The candidate was extracted from verified signed Arch packages and run in a
disposable nested session. All eight native modules loaded and unloaded. The
expanded session passed Compiz shiver rendering, the minimize dock and restore,
cube capture/rendering, maximization, forced tiling/floating, KDE titlebars and
per-app titlebar toggles, X11 minimize/restore, and Burn on close. The native
wobble guard remained effective after an explicit enable request and reload.
Captured windows, titlebars, dock and cube were visually inspected.

All eight adapters also compile against the existing 0.56.2 headers. The Arch
runtime target is 0.57.2; Fedora 44 and Debian 13 retain their earlier contracts.
The runtime, recovery and distribution policy unit tests pass. Of 111 updater
tests, 110 pass here; the remaining lifecycle test needs a Unix socket forbidden
by the agent sandbox. The expanded nested session also passed real Super-drag,
Ctrl+Alt mouse-drag cube rotation, and both Wayland and X11 bell shivers. Its
report is `/tmp/hyperfusion-0572/session-20261121-053444/results.json` on the test
machine. The X11 listener observes the executable's XCB import without blocking
startup or consuming events separately from XWM. Standalone import-hook tests
verify forwarding, isolation from other libraries, cleanup and RELRO restoration.

The first full-upgrade rehearsal exposed a locally converted Discord package
whose version has no signed repository archive. The updater now preserves
unsigned local builds during this transaction while keeping dependency checks
and the required runtime contract. The revised full plan and database-only
restoration passed for 358 changed packages, with host versions and holds
unchanged. A subsequent file-ownership review found that the new `openssl-3`
must be removed while restoring the old OpenSSL package. Recovery now uses one
libalpm transaction for additions and removals. Five real libalpm tests in
temporary roots pass, including the split-library file collision, dependency
rejection, signature enforcement and restoration of install reasons. The new
combined recovery path also passed the complete package-set rehearsal, removing
both new packages and restoring all 358 old versions in the copied database.
Installed packages and holds remained unchanged during that rehearsal.

The actual coordinated upgrade then completed on the test machine: all 358
changed packages and two new packages installed, the NVIDIA DKMS module built
for the new kernel, and initramfs generation succeeded. The updater rebuilt the
desktop components, validated the complete merged configuration and activated
the matching profile. Installed runtime versions, holds and profile target were
verified; all nine locally built applications kept their previous versions.
A non-UTF-8 GPG signer name exposed an output-decoding error before the first
install attempt; tolerant display decoding and a subprocess regression test now
cover that case without weakening package identity or signature verification.
Reports and a read-only post-reboot check are retained under
`~/.local/state/hyperfusion/upgrade-0572/` on the test machine.

The first reboot exposed the separately installed greeter's old configuration
and adapter. The repository now migrates an enabled greeter with its compositor:
generated Lua, a matching root-owned plugin, the modern exit command and a
private greeter runtime directory for validation from sudo/TTY. Validation
failures retain the compositor diagnostic and restore the previous greeter.
Coordinated update tests verify desktop restoration before package recovery and
keep recovery active until greeter setup succeeds. All 170 targeted checks pass:
19 login/setup, 53 update activation/status, 44 runtime/package, 39 installer
and 15 compatibility checks, including the real 0.57 Lua validator.

The repaired system greeter successfully authenticated the account and started
the upgraded desktop. The real post-reboot check passed: Hyprland 0.57.2 and its
matching libraries and holds, no live configuration errors, all eight modules
loaded and responding, native wobble disabled, and three active physical
displays (1920×1080, 2560×1440, 2560×1440). The report is
`~/.local/state/hyperfusion/upgrade-0572/installed-check-20261121-061300.json`.
Extended physical-session interaction and offline/online ISO validation remain
pending. No release commit or push has been made during these tests.

Follow-up physical-session use exposed an abort in the automatic window-button
background sampler. Both crash reports identify `Backgrounds::sample`: the
0.57 adapter called `lock()` on a color description owned by Hyprland's unique
pointer registry. The corrected adapter passes the weak reference accepted by
the color-management API. `tests/test_background_057.py` exercises the actual
sampler with real Hyprutils ownership and deterministic GPU completion, checking
color updates, pending readback, export exclusion, allocation failure, cleanup,
and restoration of both GL bindings and the renderer's binding cache. The fix
was installed locally, and a new desktop login succeeded.

The cube's reduced-resolution captures also clipped surface damage a second
time, leaving blank strips inside each face. Capture now uses transformed-source
damage and disables monitor-space occlusion simplification. The cube, minimize
preview and button sampler use 0.57's cache-aware framebuffer bindings; failed
cube capture also aborts its private render session. The original 0.56 adapters
are unchanged. The sampler regression, 10 cube, 31 window-control and 23 minimize
checks pass, and all three changed native modules build against 0.57.2.

`tests/check-cube-render.py` uses an isolated nested compositor and private
1920×1080 and 2560×1440 outputs. Its edge-inclusive image checks reproduce the
old cube's clipping on both outputs and pass for the repaired cube. Flat and
panoramic artwork remain visible and stationary when motion is disabled. The
test also exercises automatic button color sampling and, when given a minimize
module, large-window capture, minimize/restore and subsequent cube rendering.
Fixtures, logs and screenshots stay outside the repository. Existing cube and
wobble preferences and the chosen artwork are preserved.

The complete repaired-renderer run passed all 20 integration checks, including
both actual output sizes, all face edges, three automatic button-color changes,
and two 1500×900 minimize/restore cycles followed by another cube capture. The
passing modules were installed with a backup, unchanged settings and no live
configuration errors; subsequent desktop use was confirmed working. The report
is `~/.local/state/hyperfusion/upgrade-0572/cube-install-20261121-064303/result.json`.

The final delivery audit compared the repository's native/runtime release
sources against that working installation and the system greeter helper against
`installer/system_login.py`. All matched before the additional HDR-default
change. All 23 modern adapter sources/headers are included by the installer and
update inventory and are not Git-ignored. The 12 bundled Arch packages and their
detached signatures match their manifest hashes. No production fix depends on
the temporary test or repair scripts.

### Native browser minimize requests

Brave's own minimize button exposed a request path not covered by the earlier
dispatcher tests. The pinned 0.57 binary inlines `CWindow::onUpdateState` into its
backend listener, bypassing a detour on that exported function. The adapter now
subscribes directly to each window backend's state-request signal, including
already-open windows. Weak references and RAII listeners prevent retaining closed
windows and disconnect every subscription before unloading the module.

The original module failed all six real Brave minimize cases across Wayland and
XWayland in `tests/check-browser-minimize.py`. The candidate passes all 20 checks:
repeated native minimize/restore, maximize/restore, newly opened windows and
unload recovery. The fixture waits for Chromium to acknowledge its initial
Wayland configuration before issuing state changes. A first run exposed that
startup race: no maximize request was emitted for the premature test command.
The production subscription test uses real Hyprutils signals and weak ownership;
it and the existing 23 minimize tests pass. The repaired binary and sources were
installed with a backup, unchanged preferences and no live configuration errors.
Report: `~/.local/state/hyperfusion/upgrade-0572/minimize-install-20261121-071253/result.json`.
The 0.56 adapter is unchanged; no release commit or push has been made.

### HDR defaults and display controls

Fullscreen automatic HDR switching is now off by default (`render:cm_auto_hdr =
0`). Fresh display rules explicitly use SDR. The Lua reader also supplies the
default before reading personal settings, so retaining an older main config
during an update does not inherit upstream's automatic HDR default. Explicit
personal configuration remains an override. Existing saved monitor arrangements
and manually chosen color modes remain personal settings.

Displays & arrangement offers per-output HDR Off, On, and On with display-reported
colors, with SDR brightness/saturation controls in HDR mode. Reported non-HDR
outputs cannot newly enable HDR; older/unknown capability reports allow the
guarded preview. Color, depth and SDR tuning participate in dirty detection,
driver verification and timeout/cancel/save-failure restoration. Geometry edits
preserve existing color tuning. Three offscreen UI tests and real 0.57 Lua
configuration checks cover the controls; no hardware HDR enable was automated.

The final focused audit passed 238 checks: 39 installer, 19 greeter, 22 runtime,
22 Arch, five real libalpm recovery, six toolchain, 16 Fedora, 14 Debian, 53 updater,
17 configuration/Lua, 22 display/primary-output, and three HDR UI checks. The
live HDR repair also passed with automatic HDR off, all three physical outputs
in SDR, no configuration errors and unchanged layout/effect preferences. Its
report is `~/.local/state/hyperfusion/upgrade-0572/hdr-install-20261121-065326/result.json`.
Physical HDR-on behavior and the online/offline ISO rebuilds still need separate
validation. No commit or push has been made.

### Screen-sharing portal after TTY login

Echo's black monitor previews were traced to a portal activated before the
graphical login. Its process had no Wayland display or desktop identity, and
the Hyprland backend had failed its service environment condition. Echo logged
the missing `org.freedesktop.portal.ScreenCast` interface and fell back to X11:
individual XWayland apps remained capturable, while whole monitors were black.
The later Hyprland activation environment was correct, but the existing portal
did not reread it. This follows the portal's
[activation-environment model](https://github.com/flatpak/xdg-desktop-portal/blob/main/doc/system-integration.rst).

The session now verifies portal ownership and monitor-capture capabilities before
launching startup applications. It starts the matching Hyprland backend before
repairing an unbound or stale portal. Healthy services, another live compositor,
another desktop and unidentified owners are preserved. Service PID/start-time
checks reject owner changes; shared environment, saved service configuration and
enablement are not modified. The check has 14 passing regressions covering these
boundaries, capability parsing and startup ordering.

The live repair passed with ScreenCast version 6 and source mask 7 at both the
frontend and Hyprland backend. The installed sources match the repository and
desktop preferences are unchanged. Report:
`~/.local/state/hyperfusion/upgrade-0572/portal-install-20261121-072109/result.json`.
Echo must fully exit and reopen to discard its cached X11 fallback. The user
subsequently confirmed that actual screen sharing works after the repair. This
is a manual functional check in addition to the portal capability checks above.
No Echo source, package or account settings were changed.

### KDE title-bar editor launched from the gear

The native gear launcher bypasses translated config exec bindings, so the editor
could inherit a PATH without the 0.57 IPC adapter. Its raw preview command reached
the Lua parser and failed; Apply also failed and rolled back the edited rules.
The editor now checks the running compositor and prepares its own process-local
IPC environment before constructing the controls. It does not rely on the
installed binary version or change systemd/D-Bus activation environments.

Nineteen compatibility/config checks and 31 window-control tests pass. These
cover direct launches without the adapter PATH, quoted preview payloads, reload,
legacy-session handling and unknown-version rejection. The two repaired Python
files were installed with backups and unchanged saved rules. The user confirmed
both adding and removing the KDE title bar work after reopening the gear editor.
Report: `~/.local/state/hyperfusion/upgrade-0572/titlebar-editor-install-20261121-074340/result.json`.

### Clipboard persistence after closing the source app

The previous clipboard service recorded history but did not retain the active
selection. An isolated baseline reproduced copy being available until its source
app closed. A separate session-owned keeper now captures every offered format of
eligible text/images before taking clipboard ownership, preserving rich text as
well as Unicode text. Pausing history does not drop the current clipboard. File
offers, password-manager hints, oversized and incomplete copies retain their
original owner; explicit clear is respected. Capture and paste transfers have
size, count and time bounds and use nonblocking pipes. No content is logged or
saved by the keeper, and no additional package is required.

The actual Wayland/XWayland test passed all 22 checks, including source exit,
Unicode and legacy encodings, HTML, images, large transfers, newer copies,
duplicate-service exclusion, explicit clearing and sensitive/file/size exclusions.
The first X11 assertion requested its legacy Latin-1 representation but compared
UTF-8; the corrected test verifies the advertised Unicode representation and the
unchanged bytes of each legacy representation separately. The production keeper's
pipe test covers cancellation, memory bounds, partial writes, receiver exit and
backpressure. History/UI checks and the 39 installer checks also pass.

The passing keeper was installed without restarting history or changing saved
preferences. Report:
`~/.local/state/hyperfusion/upgrade-0572/clipboard-install-20261121-075034/result.json`.
The clipboard startup code, native source and builder are included in the normal
installer/update payload; the temporary repair helper is not required at login.

### Input readback, cursor layout and Echo overlay follow-up

The Input page now reads the `bool` values returned by Hyprland 0.57, along
with the previous integer representation. CSS gap values are also retained.
Readback, Apply and Reload regression tests pass with both compositor formats;
unknown option responses stop with an error instead of silently becoming blank.
The eight cursor model/controller tests pass. An offscreen check of the complete
Fusion Settings window at 1300, 1460 and 1800 pixels wide verifies that all 25
cursor choices remain inside the page and gain columns as the window widens.
The cursor page uses no scroll area and preserves its current selection.

A narrow rule for the X11 `Echo Overlay` helper disables blur, decorations and
focus without matching Echo's main window. Native validation accepts the complete
profile with this rule. `tests/check-echo-overlay.py OUTPUT_DIRECTORY` checks
transparent pixels, visible overlay content and click-through to Wayland and
XWayland windows in a private compositor, including reload and reopening the
overlay. It uses synthetic fixtures and does not launch Echo. Both backends pass
all 14 checks. The baseline reproduces blur on both and blocked clicks to the
Wayland window; with the rule, transparent pixels match the clear desktop exactly,
the roster stays visible, and clicks reach both window types. The fixture uses
real pointer motion and monotonic timestamps so the X server receives valid
motion and button events after switching windows.

The three fixes were installed successfully with saved preferences unchanged and
no live configuration errors. The installed cursor/Input sources and single Echo
rule match the repository. Report:
`~/.local/state/hyperfusion/upgrade-0572/settings-overlay-install-20261121-143803/result.json`.
The user also confirmed that the actual Echo overlay is fixed.

### VM recovery download timeout

The older-installation VM stopped during recovery preparation because fetching
the installed `appstream 1.2.2-1` timed out. This occurred before the compositor
package transaction. Recovery now retries transient package/signature downloads,
discards truncated responses and reuses completed archives from previous Setup
attempts. Every reused archive still goes through signature and exact identity
verification. The runtime and Arch transaction suites pass all 52 checks,
including eight new cases covering retries, incomplete transfers, permanent
HTTP errors, bounded failure, cache reuse and signature rejection. The VM rerun
remains necessary; these local changes do not update its downloaded Setup copy.

### Optional Arch package rollback

The next revision makes package rollback off by default for normal Arch
installation and updates. The default transaction test completes the matched
runtime/hold update while treating any historical-package fetch as a test
failure. Forward dependency and package-signature checks remain mandatory.
Opted-in failures are collected for the Retry/Cancel/Continue dialog. Tests
cover cancellation and noninteractive defaults, exact identities on a waiver,
additional missing packages, Python restart state, and refusal to attempt a
partial downgrade. Fresh-install and update greeter-failure tests retain the
new matching desktop when package rollback is disabled and preserve the old
profile backup. A VM upgrade and first reboot remain necessary.

All 167 tests pass across the recovery-choice, Arch/runtime setup, Debian and
Fedora runtime, installer, installer-source and login-setup suites. The native
GTK smoke test could not open its private Xvfb display because the sandbox
refused listener sockets; the popup still needs a graphical VM check.

### Remaining release validation

The live Arch installation was upgraded and then received the greeter, rendering,
minimize, HDR and portal repairs incrementally. Those fixes are now in the source
used by the installer and updater, but that does not validate the entire final
migration in one run. Before release, test an untouched older installation through
the real Update button, foreground runtime setup and administrator authentication,
then its first reboot into the custom greeter and desktop. Confirm the effects,
native application controls, saved preferences and screen sharing after that login.
The runtime setup performs the coordinated full system upgrade; users should not
need a separate package-manager upgrade to complete this migration. Online/offline
ISO builds and their boot/install checks remain separate pending work.

## Default Apps and file selection — 1 November 2026

The new Control Panel page passed eleven association-helper checks with real Gio
and `xdg-mime` queries in disposable homes. Coverage includes grouped browser and
media associations, individual MIME types, desktop-specific overrides, literal
folder paths, unrelated-setting preservation, stale-write rejection, atomic
failure recovery and Undo. Eight native Qt checks passed in all twelve design
and palette combinations. The complete panel found all 35 tool routes, including
Default Apps, with no navigation errors. The installed Binary Knife page was
visually inspected without changing the account's defaults during testing.

Fusion Files passed twenty native checks using mouse selection in all five
views, F2, Delete, copy/cut/paste, Undo, unknown-file and script menus, and Ark's
actual ZIP action. Numbered pastes preserve existing files, nested directories,
dotfiles, compound extensions and dangling symlinks. Separate private D-Bus
checks sent a real 64 MiB folder copy through Fusion's Binary Knife JobView UI:
progress, pause/resume, successful completion and cancellation all passed;
cancellation preserved the source files. The progress-specific native case is
skipped in the ordinary suite and run by these two dedicated checks.

The 33 installer checks, 15 Control Panel adapter checks, 10 desktop-menu checks,
seven screenshot-action checks, 23 transfer model/preferences checks and shared
scrollbar layout check passed. Native Hyprland configuration validation passed
before deployment; the live reload reported no errors and Super+E resolved to
the selected-file-manager helper. Installation used private backups and kept
unrelated local settings. Test screenshots, app inventories and default-app
history are excluded from the public changes.

## Fireball Minimize and window ordering — 31 October 2026

The native adapter was compiled against the pinned Hyprland 0.56.2 ABI and tested
in a disposable nested compositor with Cube and Burn loaded. Actual Qt Wayland
and XWayland minimize requests, virtual-pointer fireball clicks, repeated
minimize, external activation, column scrolling, groups, closing a minimized
app, disabling the effect, restore-all and plugin unload passed. Floating
geometry, maximized/fullscreen state and pins survived restoration. Removing
an output returned its minimized app before normal workspace migration.

A maximized viewer and a floating settings window reproduced the relevant
stacking arrangement. Front/Back changed the floating-over-fullscreen state,
and three workspace round-trips kept the chosen order. No VM was used or changed.
Reduced-motion recovery also passed. See `tests/check-minimize.py` for the
reproducible integration check.

Seven settings/UI/native-math checks, 33 updater checks, 31 installer/source
checks and the Burn controls suite passed. The socket lifecycle test needs an
environment that permits local Unix sockets. Full installed-profile
`Hyprland --verify-config` validation passed before activation.

## Pinned compositor and graphical Setup — 31 October 2026

The current release requires the development machine's Hyprland **0.56.2**,
commit `efb50993780079460b0cbed1363e2166a2de1d9f`. The official Arch
`0.56.2-4` package and signature matched the manifest checksums, and the
system Arch keyring accepted the package signature. The developer computer
already had this version; the new helper successfully installed and verified
its dedicated pacman hold, with a backup of the previous package configuration.

A complete separate profile built all native components with 32 available CPU
threads for the Control Panel, including both Cube and Burn, and passed native
Hyprland configuration validation. The installer, archive, compatibility and
runtime suites ran **49 checks: 46 passed and three optional 0.57 binary checks
were skipped**. All **33 updater tests passed**. Coverage includes checksum
rejection, hold preservation, signed-package recovery, same-revision compositor
repair, background mismatch detection without package writes, activation gates,
settings preservation, rollback, logout cleanup and unpublished developer
revisions without a false update badge.

The GTK installer also passed an isolated Xvfb interaction run covering welcome,
downgrade review, back/forward navigation, progress, cancellation, retry and
completion. Its welcome and review screens were visually inspected. These
checks did not replace the local compositor with 0.57 or perform a remote
downgrade on the recipient PC; that downgrade runs when its user opens Setup.

The older 0.57 results below describe the retained compatibility layer. They
do not override the current release's exact compositor requirement.

## Installer retries and CPU usage — 31 October 2026

The Control Panel no longer caps compilation at two jobs. Its builder used all
32 CPUs available to this process and completed an incremental native build.
The installer prints its source revision and validates the configuration before
compilation, retaining the final validation before activation. The 27 installer
and archive checks, 10 compatibility checks, and the 22 installer checks repeated
with the real Hyprland 0.57 executable passed. Invalid configurations stopped
both installation modes before compilation and preserved the existing profile.
The `5e4cea8` source ZIP was also extracted afresh: its unmodified installer
selected `hyprland.lua`, and the resulting profile passed native 0.57 validation.

## Hyprland 0.57 fresh installation — 31 October 2026

The fresh Arch failure `unexpected symbol near '#'` came from 0.57 parsing
the legacy `.conf` entry as Lua. The installer now selects the matching entry
point and validates the actual staged Lua reader as well as its settings.
The reader reports unsupported syntax rather than discarding it.

Validation used the official Arch Hyprland 0.57.0 executable, extracted into
a temporary directory without replacing the development desktop's 0.56.2.
A clean recipient profile completed all native component builds and full
configuration validation. Native libraries were built against this workstation's
installed headers; Burn/Cube remain gated to their existing 0.56.2 ABI and were
not loaded into 0.57.

The installer/archive and compatibility checks passed (36 tests). The 30 hotkey
and desktop-settings checks passed with both compositor versions. The 25 updater
checks and 18 floating-window checks passed. Lua regression coverage includes
complete sourced settings, candidate edits, rejection without writes, escaped
commands, capture submaps and verification without running startup/reload commands.

A disposable nested 0.57 session with a real Qt Wayland window also passed
workspace switching, capture submap entry/exit, option updates, named-rule batches,
floating launch rules, focus, move, resize, tags, silent workspace moves, close and
reload. A batch containing quoted semicolons retained its command arguments.
The test used a separate home/runtime directory, excluded DRM devices and disabled
systemd/D-Bus environment updates. All 133 recorded shared/KDE hashes and both
saved KVM profile hashes remained unchanged. No VM was launched.

## Taskbar crash recovery — 28 October 2026

A live Waybar 0.15.0 crash after `SIGUSR2` reload reached the media-player
callback in `libplayerctl` and crashed while notifying a GLib dispatcher. Restoring the Waybar
process restored all three monitor bars without restarting Hyprland or effects.
Avoid module hot reloads with this build; CSS and taskbar options already update
live. For module-configuration changes, restart the owned bar process instead.

`scripts/waybar-session.py` now owns the bar. A crash triggers a fresh process;
repeated failures back off from one to thirty seconds. A private per-instance
lock prevents duplicate supervisors. Closing Hyprland's event socket or stopping
the supervisor terminates only its owned bar, with no respawn after logout.

Five real-process regression checks cover crash/restart, repeated-failure
backoff, logout with stale socket files, duplicate owners, stopping a stubborn
child without touching an unrelated process, and session closure before launch.
They use private Unix sockets and fake bars, never the live desktop.

The follow-up passed **44 session-helper checks, 22 updater checks and 17
installer checks**. The update badge is empty while current/checking and stays
visible for an available, preparing or ready update, including actionable update
failures. A live capture verified the idle button disappears. Exactly one
supervised bar mapped on each of the three monitors; all 582 protected setting
hashes remained unchanged.

## Compiz Burn — 28 October 2026

The Burn port passed the **374-check desktop suite** and **15 installer checks**.
Two additional regression cases then passed for a damaged Burn configuration and
an unavailable optional adapter: the resulting suites contain **375 desktop
checks and 16 installer checks**. The compiled engine tests compare the original
particle-update math, RGBA channels, directions, constant-speed scaling, complete
particle cleanup and valid duration/timestep boundary combinations. Python tests
compare all defaults and ranges against the extracted Compiz metadata, exercise
atomic rollback and external-edit protection, and check that controls fit.

Native tests ran in disposable nested Hyprland 0.56.2 sessions before live
activation. Captured frames were inspected for every direction, orange and custom
blue fire, Mystical Fire, smoke, 1.25× scaling and a rotated monitor. Tests also
covered Wayland and Xwayland clients, tiled and floating windows, the global
animations switch, disabling during a burn, 10000 particles, active plugin
unload/reload, dim-around bounds, display-mode changes and loader shutdown when
its compositor exits. Visual checks found and corrected both GL scissor-cache
restoration and the rotated-monitor particle transform.

All three themes render the new controls. The installed Control desk's actual
Preview Burn button opened a centered, floating **540×320** sample window; its
close animation completed and released its snapshot. The full live Hyprland
configuration validates. The audit of **582 existing protected paths** found
no KDE/shared-setting changes. The original Compiz texture was verified byte for
byte apart from the C++ array declaration (its extra string terminator is never
uploaded). A fresh source checkout contains no prebuilt native objects.

The initial package was checked on 26 October 2026 on the original Arch Linux desktop. Preparation and tests used disposable directories; the export did not replace or reload the running desktop's configuration.

## Automated checks

**175 tests passed**, including the subsequent hovered-app force-kill, grouped favorites, free tile placement and focus-dismissal fixes:

| Suite | Tests |
| --- | ---: |
| Installer | 13 |
| Control desk, hotkeys, audio and display settings | 46 |
| Application launcher, favorite groups, shortcut editing, pins and hotkeys | 59 |
| Theme, wallpaper and window controls | 14 |
| Application switcher | 2 |
| Screen-sharing picker | 10 |
| Workspace, screenshot and hovered-app force-kill helpers | 31 |

Installer coverage includes a different home directory, HDMI/eDP connectors, fractional scaling, offline automatic monitor configuration, the optional original monitor layout, disabled login animation, backup/restore, restoration after a failed activation, symlinked existing profiles, concurrent configuration edits, and asset checksums. Existing KDE settings and changes made after installing are retained in the install/restore tests.

GUI tests use Qt's offscreen backend. Tests do not log out, change live display modes, install packages, or replace the real user profile.

XWayland socket recovery follow-up: **29 session recovery/logging checks, 12 distribution checks and 33 installer checks passed**. The 13 new socket tests use disposable sockets outside the real X11 directory and cover read-only diagnosis, verified recovery, stale/wrong-process listeners, conflicting files/FIFOs/symlinks, concurrent replacement and compositor disconnect. In the affected live session, the canonical display pathname had disappeared while Hyprland's alternate listener remained alive. Its credentials matched the active compositor; the process that removed the pathname could not be established. VLC 3.0.24 opened with both automatic selection and explicit xcb in isolated settings, then opened normally through its installed desktop entry. The recovery helper was started without restarting XWayland, and the live Hyprland config verified successfully. Shared KDE/settings hashes remained unchanged.

Administrator display, file dragging, and close-button follow-up: **15 socket recovery, 7 administrator-launch, 16 shortcut, 4 close-settings, 17 hotkey, 36 theme, 11 log-guard, 5 session-logging, 2 session-UI, 33 installer, and 59 updater checks passed**. The administrator failure was reproduced even with temporary root display authorization: Linux returned EACCES when root followed the user-owned X11 symlink. A verified socket hard-link migration restored authenticated `xdpyinfo` and Taskman. Taskman opened again through the installed helper; the added root display grant disappeared when that launch exited. Its independent font-cache warning remains and did not prevent opening. These checks do not disable protected-symlink rules or grant permanent display access.

The new Files regression failed with dragging disabled before the fix, then passed across all five view modes and repeated mode switches. A real native Wayland drag sent a file containing spaces, accents, `#`, and `%` into a private Chromium upload page; the page received the exact filename and contents. Ctrl-drag copied the same file into a folder without removing its source. The disposable compositor used XWayland disabled, private files, a private browser profile, and a D-Bus daemon created with the private environment. No upload reached an external service.

The same native gesture check verified the close overlay, normal close requests that an application can refuse, accepted closes, release-to-hide, disabling, an alternate modifier, a live blue-to-red accent change, and unchanged Super-drag behavior outside the button. Native test captures were inspected. The live close plugin was activated and the live configuration verified successfully. New Files processes use the rebuilt binary; hidden Apps and Settings caches were refreshed. Workstation-specific Taskman paths were saved only in live shortcut overrides, outside the public tree. The recorded KDE and shared MIME-setting hashes remained unchanged. The developer guide documents all three changes.

Floating-header text-selection follow-up: **12 drag/cursor, 33 installer and 59 updater checks passed**. `tests/check-floating-text-drag.py` exercised actual pointer input in a disposable native Wayland compositor, with XWayland disabled and private HOME, runtime and D-Bus directories. A frameless editable address field occupied the same top strip as the automatic grip. Both named I-beam cursors and client-supplied cursor bitmaps allowed text selection without moving the window, including a held gesture leaving the text field. Empty-header dragging and Super-drag still moved the fixture. The cursor-image check uses Hyprland's existing CPU cache after SHM buffers have been released, including the pinned GL renderer's unset texture-format metadata. Unknown cursor images are not treated as permission to drag. The read-only cursor adapter and updated helper were installed in the live profile; configuration verification passed and the recorded shared KDE/MIME hashes remained unchanged. The installer builds the adapter, and updates preserve its compatible build cache.

Drive accent follow-up: the release and test builds completed, and the existing native view/screenshot check passed separately with BreakPoint and Binary Knife in private settings and private D-Bus sessions. Rendered drive cards show the bright theme accent, gradient and halo; the rebuilt Fusion Files window was also opened in the live session. The normal bar remains themed when selected; usage over 90% retains its warning color. These checks do not claim to resolve unrelated application, driver or portal failures.

Favorite-layout coverage includes migration without rewriting existing favorites, persistent group/order/size changes, four-small-to-one-medium packing, fixed columns across resizing, keyboard navigation, search, cancelled drags, and conflicting or malformed saved state. Native pointer tests in a private Xvfb display also verified tile reordering, moves between groups, dragging group headers between columns, and clicking small tiles. Dropping tiles did not launch applications. Dark and light layouts were rendered and visually checked.

The follow-up tile placement checks cover vertical stacks with empty adjacent cells, saved gaps, resizing occupied tiles, collision handling and invalid positions. A real pointer drag placed the second small tile directly below the first without filling the neighboring cell. Screenshot tests use fake capture tools to verify that Apps stays visible during selection/capture, with the guard released on success, cancellation, capture failure and clipboard failure. The notification broker cannot retain that guard.

After compacting the launcher header, the 55 launcher checks passed again. Rendered windows at 1140×723, 1140×600 and 740×480 were checked for overlapping controls, independent sidebar/tile scrolling and saved shorter heights. Existing favorite groups and positions remained unchanged.

Four focus-dismissal regressions cover an outside click during the opening delay, capture completion without a second focus event, editor protection, and returning focus before dismissal. Three reproduced failures passed after replacing the single check with a retry timer. A private Xvfb window-manager session also verified actual outside clicks and capture protection/release.

Floating-launch follow-up: **75 launcher tests passed**, including checks for Ctrl+click without changing saved launch preferences, normal clicks and keyboard activation, Ctrl+drag, centered first-launch defaults, persistent per-app sizes, current floating geometry, intentionally tall windows, ignoring tiled/maximized/fullscreen sizes, reused windows, slow launches, atomic storage, and session-bound helper cleanup. Native Wayland probes in an unopened test workspace verified default size, centered placement, manual resizing, restoration after closing/reopening and restarting the tracker, preserved full-height sizes, and reused-window placement. The probes used a temporary size store and did not change existing application windows. Temporary Xvfb tests from the earlier checks have been retired after a live XWayland socket failure; the newer checks use offscreen Qt or disposable native Wayland windows.

Startup mascot follow-up: **12 companion tests and all 13 installer tests passed**. Coverage includes saved view selection in both directions, failed atomic saves, damaged preferences, fragmented mouse reports, drag/scroll/right-click filtering, Escape handling, image cleanup, missing artwork and bounded idle motion across terminal sizes. A disposable native Wayland Kitty instance on an unopened workspace verified ASCII → PNG → ASCII through mouse reports, transparent image rendering, idle movement, resizing from 1000×1000 to 720×680, and restoring the PNG choice after closing/reopening. Native screenshots were inspected at both sizes. The check used temporary preferences and closed its own windows. The shipped mascot's checksum matches the supplied PNG byte for byte.

The PNG mascot was subsequently made static at the user's request. Its placement now changes only with the window dimensions or view selection. The 12 companion checks passed again with the motion expectations updated; animated ASCII, click switching and saved selection remain supported.

The hover-kill tests cover a pointer target different from keyboard focus, empty desktop, floating/fullscreen/special workspaces, pinned windows, rotated/scaled displays, bars/overlays, invalid process identities and a target changing before dispatch. The dry-run path cannot send a signal.

A disposable Qt window in an unopened special workspace also verified the real compositor signal path. It ignored a normal close, survived the helper's dry-run, and was removed by the force-kill helper. That check supplied a synthetic pointer over the disposable window; it did not target existing applications.

Independent Start menu styles: **339 desktop checks and 15 installer checks passed**. Coverage includes both mixed combinations, the default following the desktop, persisted choices, per-menu transparency and artwork drafts, unchanged favorite positions, transaction rollback and invalid settings. The theme illustrations and both menu layouts were rendered and inspected. Both native Qt plugins rebuilt successfully; the palette regression was also run with the compiled Qt 6 plugin to verify that its live watcher respects the menu’s process-local style in Dark, Light and High contrast modes.

Immediate search focus adds three regressions: the first keystroke reaches search in either menu style, immediate Down-arrow navigation retains focus, and showing the menu again restores search focus. These reproduced the initial sidebar focus and delayed focus theft before the fix.

## Native build and configuration validation

Two complete `--prepare` builds succeeded: one with no compositor connection, exercising the automatic display fallback, and one reading the original desktop's three connected displays. Each built these components from the copied repository source:

- Qt 5 and Qt 6 platform theme plugins.
- Waybar draggable app pins and workspace controls modules.
- Wayland screen-sharing preview helper and protocol bindings.

The staged Python and JSON files parsed successfully, shell syntax checks passed, and `Hyprland --verify-config` accepted the complete staged configuration and its included files. No source files were borrowed from the live profile for that validation.

| Build component | Version used |
| --- | --- |
| Hyprland | 0.56.2 |
| Waybar | 0.15.0 |
| Kitty | 0.49.2 |
| Hyprpaper | 0.8.4 |
| Qt 5 | 5.15.19 |
| Qt 6 | 6.12.0 |

The bundled wallpaper's SHA-256 matches the original desktop image byte for byte. Wallpaper and font checksums are recorded in [`assets-manifest.json`](../assets-manifest.json).

## Reproduce

Startup project showcase (28 October 2026): **19 startup tests and 16 installer
tests passed**. Offscreen checks cover bundled icon checksums, safe project URLs,
keyboard activation, non-overlapping one/two/three-column layouts, animation
controls and migration from the mascot console. Rendered previews were inspected
in Raw, Modern and BreakPoint, including the full desktop panel size.

A disposable Wayland compositor verified all four panels map, Super+D toggles
reuse their existing windows, hidden cubes stop animating, Escape hides the
dashboard, and a 600×500 resize reflows the gallery. A real Qt mouse click ran the
navigation helper, hid the special workspace, and passed the exact Echo page URL
to a test browser stub. Tests did not launch a browser into the working session.


Cube background motion fix (28 October 2026): **9 Cube tests and 16 installer
tests passed**. The new `tests/check-cube-sky.py` probe failed against the previous
plugin because rotating with picture motion enabled left the background pixels
unchanged. The corrected build passed pixel comparisons for pictures and
panoramas with motion on/off, independent drift, two monitors, a full turn, and
a rotated output at 1.25 scale. Unrelated monitor backgrounds stayed unchanged.
The existing nested Wayland integration also passed real Ctrl+Alt drag/release,
Escape cancellation, workspace isolation, empty faces, 3D windows, Burn
coexistence, disabling, output removal and unload/reload. Native geometry tests
check aspect preservation, bounded sampling and continuity over complete turns.
Native settings checks cover all sky modes, switches, drift, malformed JSON,
invalid types/ranges, artwork paths and bounded input. The compositor reader now
uses json-c: unloading json-glib had left registered types behind and stalled a
live plugin update. The working session was recovered without restarting it;
the revised build passed an old-to-new replacement and three further replacements
at distinct paths in a disposable compositor.

```bash
python3 tests/check-cube-sky.py /path/to/xetal-cube.so /tmp/xetal-cube-sky-check
```

This probe creates and closes its own nested compositor with Xwayland disabled;
the output directory must be new. It does not load into the working compositor.

File picker previews (28 October 2026): **390 desktop tests and 16 installer
tests passed**. A complete prepare build compiled the GTK preview module,
both Qt platform themes, the bar modules, sharing helper, Burn and Cube, and
passed full Hyprland configuration validation. The 36 theme tests also passed
with the newly compiled Qt 6 plugin, including live palette updates.

Native Qt 5 and Qt 6 probes verified automatic panes, image aspect ratio,
text selection, all dialog modes, static picker acceptance, closing during
loading and reopening without duplicate panes. A private GTK Broadway display
verified the GTK module's image/text updates, open/save/folder modes, repeated
shows and preservation of an application's existing preview. Python regressions
cover bounded text/folder reads, special-file rejection, stale background
results, destruction during loading and filenames rendered as plain text.
All three desktop designs were rendered, including the close-header integration.
The pane scrolls independently of the dialog's acceptance buttons. Coverage
limits for custom and portal dialogs are documented in [FILE-PREVIEWS.md](FILE-PREVIEWS.md).

The native preview checks are reproducible with:

```bash
python3 tests/run-file-preview-checks.py
```

They build in temporary directories and use offscreen Qt plus a private local
Broadway socket for GTK. The GTK runtime probe reports a skip if `broadwayd` is
unavailable; the module build still runs. They never use or restart Xwayland.

Desktop Cube / 3D follow-up (28 October 2026): **383 desktop checks and 16
installer checks passed**. The complete prepare build compiled both Burn and
Cube from the copied source and passed full Hyprland configuration validation.
Cube coverage includes strict option/image validation, portable artwork,
transaction rollback, external edits, controls at reduced height, and compiled
workspace isolation, face selection, geometry and window-layer calculations.
The hotkey regression verifies the narrow Ctrl+Alt mouse exception, conflict
checks, and continued protection of application keyboard shortcuts.

A disposable nested Wayland Hyprland with two outputs and real virtual pointer/
keyboard events verified repeated Ctrl+Alt drags, release-to-select, Escape,
unchanged cursor position during rotation, per-output workspace selection, and
creating an empty face without taking another monitor's workspace. Visual checks
covered custom ceiling/floor artwork, panorama and fitted-image backgrounds,
three raised windows, and a rotated output at 1.25 scale. Mode changes and output
removal cancelled the scene. Disabling, unloading while active, and reloading
were checked. Burn was loaded alongside Cube and a disposable client was closed
while the cube was visible. The nested compositor exited normally; Xwayland was
disabled in this test session.

The controls were rendered with the BreakPoint theme; Apply/Discard remain
outside the scroll area. These checks target the documented Hyprland 0.56.2
OpenGL adapter; they do not establish compatibility with other compositor ABIs
or every GPU/color-management mode.

```bash
./x_hyperinstall.sh --check
python3 -m unittest discover -s tests -v
./tests/run-desktop-tests.sh
./x_hyperinstall.sh --skip-packages --prepare /tmp/xetal-build-check
# Exercise the live Qt palette watcher with the freshly built plugin as well.
(cd config/hypr/theme && XETAL_TEST_PLUGIN_PATH=/tmp/xetal-build-check/theme/qt6 QT_QPA_PLATFORM=offscreen python3 -m unittest test_theme -v)
```

Use a new destination for each prepare run. These checks cover packaging, native compilation and automated behavior; they are not a full login test on every distribution or GPU. Fedora and Debian/Ubuntu dependency recipes are included but have not been executed here. Their package versions must still pass the same checks before installation.


Hyper Fusion updater and presentation (28 October 2026): **419 desktop checks
and 17 installer checks passed**. The 20 updater checks include real disposable
Git histories, a private session socket, a network worker with a detached child,
logout cleanup, killed-process transaction recovery, completed-journal recovery,
rollback conflict protection, settings merges, exact source verification, rate
limits and GTK badge CSS in all nine palette combinations.

A disposable recipient profile completed source preparation, native builds, full
Hyprland configuration validation, login activation and rollback. Personal theme
choices, hotkeys, an unmanaged file and a separate KDE guard remained intact.
The live profile received only the reviewed updater files and taskbar integration,
with a backup and complete config validation before reload. README screenshots
were captured from real widgets in a temporary copy of the profile; the file
progress card uses a sample job. No tests close the user's real applications.


## KVM captured baseline and binary updates — 2026-10-30

- Compared both captured profiles against the master's current vmstart_2 sessions, allowing relocated paths and first-run metadata. Included SMBIOS/template, 12 AML tables, two GPU ROMs, Windows/Mac NVRAM and public TPM identity properties. A fresh offline install resolved all managed runtime paths, verified asset hashes, and opened the configured Mac boot image.
- Seventeen focused package, boot-edit, activity and setup checks passed. Eleven publisher/server checks passed, including a real localhost HTTP round trip and rejection of signed source inventories. OpenCore draft restoration preserved boot-image and NVRAM hashes.
- The broader backend checks passed 140 cases initially; two wizard-progress assertions were updated for the Downloads step and passed on rerun. One existing upstream narrow-window test still expects 1100 pixels although the toolbar has a 1153-pixel minimum; the same failure was reproduced from the preceding commit.
- On Hyprland, the main KVM window maximized, a child dialog remained 307×150, restore returned to 1720×1000, and close saved immediately without a confirmation. Full config verification passed, and all 133 recorded protected settings remained unchanged.
- Published binary-only release 1.0.4, verified its signed public feed, and downloaded/installed OVMF from the public server into a disposable directory. No live guest boot, GPU handoff, kernel-module load or bootloader change was performed during these checks.

## KVM launch audit, bridge setup and terminal emblem — 2026-10-30

- **445 backend checks passed** across Single, Virtual and Dual GPU configuration, lifecycle, disks, passthrough validation, Windows/Mac profiles, OpenCore, memory and firmware handling. The initial run passed 444 and skipped the firmware/display combination; rerunning that case with the matching downloaded OVMF passed too. Disposable diskless QEMU guests used software emulation and localhost sockets, including a verified 1600×900 UEFI display, clean viewer disconnect and immediate restart.
- **30 setup and bridge checks passed**, covering missing-bridge NAT fallback, bridge selection, running-guest guards and failed NetworkManager transaction rollback. Generated bridge/port profiles also passed real libNM validation; a read-only system-bus check recognized the workstation's existing bridge. The host network was not reconfigured.
- The SMBIOS row buttons were measured and clicked in eight design/light-dark combinations. Each changed only its selected guest field, with the original template value preserved. Existing navigation tests were corrected for the toolbar-only wizard and the actual toolbar minimum width.
- **18 installer checks and three terminal checks passed**. The theme-colored Arch SVG rendered through Qt SVG and was inspected in a real Kitty window using scrolling Unicode image placements. ASCII and narrow-terminal fallbacks remain available.
- Generated Single GPU shell scripts were executed against inert hooks and disposable process/sysfs fixtures for success, failed preparation, failed QEMU, termination and restoration of an unbound AMD device. No physical GPU was detached, no real guest disk was opened, and no kernel module, bootloader or host network settings were changed by these tests. Physical handoff and guest operating-system startup still require testing on the target PC.

## Fusion Files — 2026-11-01

Fusion Files and Control Panel compiled successfully with the shared volume
command helper. The native file manager suite passed 11 checks in a private
D-Bus session with disposable files, configuration and Trash. Coverage includes
F2 rename, copy and cut/paste, Trash and undo, cancelling overwrite and permanent
deletion, literal paths, address-bar navigation, tabs, view and column settings,
private bookmarks, and mount arguments exercised against mock executables.
LUKS and BitLocker volumes remain visible without offering direct mount.

All 33 installer checks and 59 updater checks passed. The launcher suite passed
120 checks initially; its two favorite-default expectations were updated for
My Computer and passed on rerun. Ten desktop-menu and seven screenshot-action
checks passed. Native Qt 5, Qt 6 and GTK preview probes still passed after the
shared preview pane gained a generic parent-widget constructor. Appearance
checks cover every Fusion design in dark, light and high contrast.

The broader root suite ran 188 checks with three skips and one existing failure:
the legacy Hyprland 0.57 Lua converter rejects the packaged `layerrule` setting.
The same error was reproduced using the unchanged baseline configuration; this
does not affect the pinned 0.56.2 configuration or the file manager checks.

The local development preview opened on Hyprland with the active BreakPoint
palette and discovered mounted and unmounted volumes. Both desktop entries
passed validation, and My Computer was added without replacing existing
favorites. No real volume was mounted, unmounted or repaired during validation;
live network-share authentication and file operations remain untested. Fedora
and Debian package recipes were reviewed but not installed on those systems.

The This PC follow-up passed **16 native checks** plus all design/palette
combinations. Mounted internal partitions group by their physical disk; mounted
and unmounted USB volumes occupy the middle section, including USB SSDs with
`RM=0`. Checks cover sidebar placement, divider dragging and persistence,
selection and scrolling during refresh, mount-state transitions, drive properties
and Alt+Enter. Property figures distinguish used, available and filesystem-reserved
space, and unmounted/disconnected volumes never report fabricated free space.

Real copy and cut/paste jobs into disposable directories were initiated from the
This PC USB cards and the drive context menu. Stale/unmounted targets rejected
paste. The file menu displayed a private fixture's default application name,
Open with, Cut, Copy and Paste. Ark's installed plugin supplied the archive
options and created a ZIP through its menu action; Python read back the archive
and verified its contents. These checks use a private D-Bus session and desktop
configuration; they do not mount or alter physical drives. The updated local
preview and penguin artwork were installed with a private backup.

The compact properties/sidebar follow-up passed **18 native checks**, the
**33 installer checks**, all design/palette appearance combinations and both
session UI routing checks. New interaction coverage reopens windows after
collapsing sidebar sections, disconnects/reconnects the drive inventory, and
clicks System Cleaner against a private command fixture to verify the exact
Control Panel section arguments. Copy/cut/paste, Ark archive creation and the
existing drive interactions remain covered by the same native run.

The updated dialog was inspected on the live desktop at 560 × 624 pixels with
the active theme. The System Cleaner route opened the correct Control Panel
page without running a scan or cleanup. The live Hyprland configuration passed
validation and reloaded without errors; the active Super+E binding points at
`scripts/files.sh` and the directory MIME default reports `xetal-files.desktop`.
The installer checks verify that fresh profiles retain these defaults and the
file-manager service entry. Development backups and screenshots stay outside
the repository.

The tab strip also suppresses Qt's document-mode baseline, which drew a stray
line at a different height beneath the new-tab corner button. The targeted
native view check passed and its current-theme capture shows a clean tab edge.


## Software catalog — 2026-11-23

- The native Control Panel and both Software Qt suites built successfully.
  Python catalog checks passed (15), Qt catalog checks including the real-data
  preview passed (10), and existing Installed/Repair page checks passed (5).
  Existing update dependency checks (8) and distribution checks (15) also passed.
- Fixtures cover repository priority, disabled repository exclusion, local
  AppStream names/descriptions/icons, installed package aliases, hidden desktop
  overrides, warm-cache reuse and invalidation, failed-refresh retention, bounded
  AUR responses and offline fallback. Qt checks cover immediate featured order,
  source defaults/persistence, local search without network requests, explicit
  AUR refresh, stale-query isolation, and the reviewed Pacman transaction.
- Vendor fixtures cover all four products, Linux-only choices, product/version/
  architecture validation, malformed metadata and download response limits.
  The actual Echo, Linux Studio, XMusic and Xetal Video Editor host feeds returned
  current Linux download choices. Browser-link activation used a captured URL
  handler in tests; no test installed a package or executed a downloaded program.
- The complete native panel smoke check reported zero navigation errors. Polaris
  screenshots were inspected at 1600×900 and 900×700, and the deployed Control
  Panel was inspected at its saved 1709×1130 size. Existing package maintenance
  remains in Installed/Repair. The live panel alone was reloaded.
- On this host, the warm catalog reached the UI in **275 ms**, including
  decoding and filtering; initial widgets took **16 ms**. Development
  filtering took **5 ms**, and All packages took **18 ms** for
  **15,775** enabled Pacman packages. The grid had five child widgets, independent
  of the number of apps. These are local measurements, not a cross-machine or
  competing-store benchmark.
- The existing ISO's offline package set already contains Arch AppStream data,
  and its installer enables multilib. This catalog change updates the desktop
  source and live profile; it does not rebuild the previously produced ISO files.

## Network sharing help and home sharing — 2026-12-04

- Added the same offline HTML guide to Files (Other Connections → Help) and
  Control Panel (Network Shares → Help, opening the Linux section). Twelve
  original user screenshots cover Windows profiles, sharing, accounts,
  permissions, discovery and sign-in, plus the Linux sharing page.
- Browser checks passed for Windows, Linux and troubleshooting sections at
  1440, 760 and 390 px widths: all images loaded, no horizontal page overflow,
  correct navigation, image enlargement/Escape and copy buttons. Sources and
  screenshots are local; only optional documentation links use the network.
- `fusion-network`, `network_share_paths` and `network_page` passed. The share
  checks cover `/home`, the personal home, tilde expansion, invalid input and
  protected system paths, including aliases. Mount-point protection is unchanged.
- A native Control Panel probe clicked the real Help control and My home button,
  checked the Linux help URL and generated form values, then cancelled. Both the
  page and expanded dialog fit their content. No share was created for testing.
- Installed both binaries and guide assets atomically with backups. A final
  read-only live scan found `WIN-CSOK1P1RK4G` via WS-Discovery. Browser/native
  artifacts are under `~/.cache/hyperfusion/network-help-20261204/`.

## Saved network computers and connection layout — 2026-12-04

- Discovered SMB computers persist between sessions in a private, atomically
  written `file_manager/state/network-computers.json`. Windows/processes merge
  changes and observe each other. Transient WSD aliases, credentials and online
  status are not persisted. A corrupt state file is preserved and reported.
- Network retains saved computers after scans and shows them under the sidebar’s
  expanded-by-default Network section. Offline entries have red indicators;
  bounded asynchronous SMB-port checks distinguish a missed discovery reply
  from an unavailable service. Context menus offer Forget computer.
- Other connections measures theme padding and reserves two complete rows.
  Additional rows scroll; resizing back to two rows removes the scrollbar.
- Five focused CTest suites passed: network, saved computers, first frame,
  navigation and picker (90 QtTest passes; 3 optional checks skipped). The saved
  computer tests exercise restarts, cross-instance updates, forget, offline and
  reconnect transitions, invalid state preservation and a real loopback TCP
  connection that sends no application data.
- A separate native themed preview passed at wide and narrow sizes, explicitly
  checking complete two-row visibility and a scrollbar for three rows. Captures
  and logs are in `~/.cache/hyperfusion/network-saved-20261204/`.
- The sharing guide now addresses all users, without the personal “missing
  step” callout, and explains saved computers and their offline indicator.
- Installed sources, guide and binary match the repository. Cached Files and
  the desktop service were retired gracefully and restarted with the new binary;
  RAM caching remains enabled. The Windows computer positively discovered in
  the previous check was retained and appeared in the expanded sidebar.

# Hyper Fusion · Highlighted features

[![Fusion Files 7D with themed drive groups and the storage preview](docs/features/fusion-files/7d.png)](docs/features/fusion-files/7d.png)

**Fusion Files, redesigned.** Eleven This PC layouts, theme gradients and controls you choose.

[Watch Hyper Fusion in action on YouTube](https://youtu.be/z3_uTzZglvg)

- **[Fusion Files](#fusion-files)** — eleven This PC layouts, Wine/Proton drives, network shares and My Google Drive.
- **[Alt+F9 screen recording](#altf9-screen-recording)** — capture a monitor with audio, automatic GPU encoding and MP4 saving.
- **[Four window modes](#four-window-modes)** — Individual, Force tiling, Force floating and KDE mode, chosen per workspace.
- **[One cube per monitor](#one-cube-per-monitor)** — 4–10 independent workspace sides on each display, with live windows and optional 3D depth.
- **[Fusion's file-transfer engine](#copy-cut-and-move-with-fusion-files)** — Copy, Cut/Paste and Move with animated progress, visible decisions, verified moves and Undo.

## Fusion Files

**Your whole computer, in one place.** Fusion Files brings system disks, connected media and Windows-app prefixes into a native file manager built for Hyper Fusion. The redesigned **This PC** keeps your main drive first, puts mounted and removable storage within reach, and gives unmounted internal drives their own section at the bottom.

**Choose from eleven layouts.** Fresh installs open in **7D**, with compact drive tiles and your theme's colors and background gradient. Existing saved choices stay yours.

| Look | View buttons | What changes |
| --- | --- | --- |
| **Fusion** | Original · Cards · List | Separate disk headings, uniform cards or compact storage rows; system-partition controls stay with their disk. |
| **Classic Windows styles** | ME · 7 · 10 · 11 | White main panes: ME's small icons and information column, 7's grouped tiles, 10's folders and drives, or 11's larger tiles. |
| **Your theme colors** | MED · **7D** · 10D · 11D | The same four layouts with Fusion Files' palette, selections, capacity bars and background gradient, in dark, light or high-contrast mode. |

| ME · classic icons and information | 10D · folders and drives in your theme |
| :---: | :---: |
| [![Fusion Files ME view with a white icon grid and information column](docs/features/fusion-files/me.png)](docs/features/fusion-files/me.png) | [![Fusion Files 10D view with standard folders, grouped drives and a themed background gradient](docs/features/fusion-files/10d.png)](docs/features/fusion-files/10d.png) |

- **Click a drive to understand it.** The slim preview shows its label, model, capacity, filesystem and location. Mounted drives add a space-usage chart; unmounted drives show the information already available. Open **Full properties…** for the complete overview.
- **Find your Windows-app files.** Custom prefixes from **Control Panel → Proton**, Wine and Steam appear as browsable **C:** drives. Connected CD/DVD and ZIP media come before USB devices; the Linux system disk keeps its little penguin.
- **Keep the theme you love.** Follow the current desktop theme or pick a separate theme for Files in **⋮ → Configure Fusion Files… → Browsing → Appearance**. The D layouts carry that palette and gradient into This PC.
- **Choose what stays visible in This PC.** The **Show unmounted drives** switch filters the final section while connected removable media stays available. All This PC controls start visible. You can hide individual layout buttons, the entire set or the filter switch and keep your selected view and filter.

<details>
<summary><strong>See the new This PC settings</strong></summary>

Open **⋮ → Configure Fusion Files… → This PC**, choose the controls you want, then **Save**.

[![Fusion Files This PC settings with individual Original, Cards, List, ME, 7, 10, 11, MED, 7D, 10D and 11D visibility checkboxes](docs/features/fusion-files/this-pc-settings.png)](docs/features/fusion-files/this-pc-settings.png)

</details>

**More than a drive browser:** tabs with reopen-closed-tab support, five folder views, remembered folder settings, local thumbnails, image/text previews, name and content search, network locations, configurable menus and the bundled **7-Zip** archive manager. Copy, Cut/Paste and Move use [Fusion's streaming transfer engine](#copy-cut-and-move-with-fusion-files), with an attention queue and Undo.

*Screenshots show the actual native application with sample drives and usage figures.* [Compare the layouts →](https://github.com/XetalEngine/x_hyperland/blob/main/docs/GALLERY.md#fusion-files) · [Fusion Files guide →](file_manager/README.md)

### Network and My Google Drive

Open **Network → Other connections → My Google Drive** to connect a Google account. In Google Cloud, choose **Download JSON** when you create the Desktop app. In Fusion Files, choose **Import JSON…** beside the credential fields, then **Connect** to sign in through your browser. [Drive setup walkthrough](file_manager/README.md#my-google-drive)

Once connected, **My Google Drive** appears under **Network** in the sidebar with your account picture when available. Click it to browse, copy files in either direction, or drag files onto the mounted Drive shortcut. Right-click the shortcut or tile for **Open in new tab** or **Log out**.

[![Fusion Files Network in the 11D layout, with My Google Drive in the sidebar and beside Help and Shared Folders](docs/features/fusion-files/network-drive.png)](docs/features/fusion-files/network-drive.png)

Open **⋮ → Configure Fusion Files… → Network** to choose which view buttons and connection tiles appear. **MED, 7D, 10D and 11D** show by default. You can also enable **ME, 7, 10 or 11**, or hide the whole selector. All seven connection shortcuts start enabled. The screenshot uses a sample account with three shortcuts visible.

## Alt+F9 screen recording

Press **Alt+F9** to record the monitor under your pointer. Press it again, or click the taskbar's **REC** timer, to stop and save. The recording stays on that monitor when you move the pointer or switch workspaces.

The defaults are **64 FPS · MP4 · desktop audio · high quality · your Videos folder**. Open **Fusion Settings → Recorder** to choose the frame rate, quality, GPU/CPU encoding, desktop audio/microphone/no audio, filename pattern and save location. The saved-recording notification opens Fusion Files with your video selected.

**Recording and codec support are included in Setup:** `wf-recorder` captures the desktop, and FFmpeg supplies encoding/decoding support and MP4 finalization. Automatic encoding probes **NVIDIA NVENC** and **VA-API**, with a software fallback; you can also choose CPU encoding directly. Capture performance depends on your hardware and display. [Recording guide →](recording/README.md)

[![Live Fusion Settings Recorder page in KDE mode, with the added title bar above the application's own header](docs/features/kde-recorder.png)](docs/features/kde-recorder.png)

*Author-supplied live desktop capture. The thin bar at the very top belongs to KDE mode; the Recorder page and its own header remain below it.*

## Four window modes

Each workspace remembers its own mode. **Left-click the mode indicator between Keys and Update** to cycle **Individual → Force tiling → Force floating → KDE mode**. Or right-click a numbered workspace and choose **Force window layout**. Different workspaces and monitors can use different modes at the same time.

**Fresh installs default to KDE mode on every workspace**, including new workspaces and Cube faces added later on any monitor. Per-workspace choices override that default. Updates keep existing users' workspace settings.

[![Taskbar showing the KDE workspace-mode indicator beside Keys and Update](docs/features/kde-taskbar.png)](docs/features/kde-taskbar.png)

| Mode | How windows behave |
| --- | --- |
| **Individual** | Normal Hyprland behavior and each app's saved floating/tiling choices. Returning here releases layout forcing and keeps the current arrangement. |
| **Force tiling** | Managed app windows join the tiling layout, including newly opened or incoming windows. Maximize/restore remains available within that layout. |
| **Force floating** | Managed app windows float, using remembered dimensions fitted to the display. Activating a window brings its drawing and input to the front together, including over maximized apps. |
| **KDE mode** | Floating behavior plus a dedicated title bar above app content, with gear, minimize, maximize/restore and close. This is a mode inside Hyprland; it does not switch your session to KDE Plasma. |

These policies manage application windows. Menus, tooltips and desktop panels keep their own behavior. [Workspace guide →](workspaces/README.md)

## KDE title bars and Super overlays

**KDE mode extends the window above its content.** Its title bar is **30 pixels tall with the default 18-pixel buttons**, and grows with your chosen button size. Drag the bar without Super, or double-click its title area to maximize/restore. Maximization leaves space for the bar; true fullscreen hides it. Apps retain their own headers.

Fullscreen stays on the window's current display, even when a video player or
game requests the primary output. Moving a fullscreen window between workspaces
or restoring it from the minimize dock preserves fullscreen through layout changes.

**Super-key overlay controls appear over the existing window.** Hold Super over a window to reveal Fusion's controls without adding a permanent title bar. The gear editor offers modifier-only, Always, Nearby and Off visibility, plus button size, position, insets and background choices.

| | KDE title bar | Super-key overlay controls |
| --- | --- | --- |
| **Placement** | A reserved strip above the app's content. | Buttons drawn over the app's existing surface. |
| **Visibility** | Present while enabled; hidden in true fullscreen. | Modifier-only by default; Always, Nearby and Off are also available. |
| **Actions** | Gear, minimize, maximize/restore and close. | Gear, tile, minimize, maximize/restore and close. Tile is omitted where floating is forced. |
| **Moving windows** | Drag the title area without Super; the bar moves and wobbles with the window. | Super+left-drag remains available; overlays hide while the window moves or settles. |
| **Saved choices** | Separate KDE settings for this app or this window. | Standard app/window settings, with optional workspace overrides. |

To disable the added bar, open its **gear**, uncheck **Add a title bar above the app**, choose **Only this window** or **All windows of this app**, and **Apply**. Individual choices are remembered by application, window identity and occurrence; app choices cover all matching windows. Both are included in **Default Settings** archives. KDE returns to its overlay controls for that window/app. Hold Super to reach the gear again when those controls are hidden. KDE choices stay separate from the other modes.

Fresh installations give Fusion Files, Fusion Settings, Control Panel and KVM
Settings the added KDE title bar and hide their built-in window buttons. The gear
editor can change the title bar independently. Use **Settings → Appearance** to
show/hide the built-in buttons (Files uses **Configure → Browsing → Appearance**).
Control Panel, Fusion Settings and KVM Settings also offer **Settings → Workspace**
with Shown/Hidden lists and arrows for choosing which tools or pages appear.
The header Settings button stays available, and all choices are covered by
**Default Settings**, including factory reset.

**Fusion Settings → Calendar** lets you write directly inside each day, with a
slim weekday header and week-number column. Double-click or select a day and
type; click away or press **Ctrl+Enter** to save, **Enter** for a new line, and
**Esc** to cancel. Notes trigger a compact themed reminder when their date
arrives or when you log in that day, even with Settings closed. Reminders stay
until you close them; **Open calendar** opens the matching date without
dismissing the reminder. Dismissal is remembered across logins. Editing today’s
note creates a new reminder; clearing it removes the reminder. Previously shown,
undismissed reminders stay pending across midnight. Notes live separately from
desktop preferences and survive **Default Settings** resets.

**Fusion Settings → RAM Cache** keeps Start Menu, Control Panel, KVM Settings,
Fusion Settings, Fusion Files, Wallpaper Switcher and Taskbar Quick Panels ready
to open. Enabled apps preload at login; all seven default on. Clipboard History
caching defaults off: history capture and the current copy continue, while the
closed popup and its image previews are released. Checking it prepares that
interface without showing it. Quick Panels includes Audio, Network,
Clock/Calendar and Power.

Unchecking an app releases its idle interface after open windows and pending
work finish. Checking it again prepares the app in the background. The required
Files folder-routing service remains available with browser caching off. Files
waits for its theme and final toolbar metrics before showing the first frame.
Under **Fusion Settings**, **Cache Settings** also controls shortcuts that open its Theme and Audio pages.
**Cache Artwork** independently preloads the theme gallery covers when Settings starts. Both default on.
With Cache Artwork off, Settings loads gallery artwork as you browse and releases covers and wallpaper previews that leave view.
KVM preloads the editor and waits until you open it to check component updates.

The page shows live proportional RAM per app and a total, refreshed every two
seconds while visible. This includes open windows and required background
services, so a disabled cache can still show RAM usage. The table compares
cached and on-demand opening benchmarks alongside live RAM; there is no static
idle memory estimate. Opening figures are rounded medians from five runs per
mode on a Ryzen 9 7950X3D. Quick Panels combines five runs each for Audio,
Network, Clock/Calendar and Power; hover its timing cells for the breakdown.
Timing runs from invoking the normal launcher to the compositor mapping the
window, with the filesystem cache warm. On-demand opens a fresh app process,
except Clipboard History, whose collector stays running while its interface is
built on demand. These are reference-machine measurements, not guarantees for
every computer. Live RAM uses proportional set size (PSS), so shared libraries
count proportionally.

Outside KDE mode, the workspace's **Force modifier buttons** menu independently selects **Individual** (your app/window choices), **On** (shared, always-visible controls), or **Off** (hide all Fusion overlay buttons, including under Super). KDE temporarily uses its own settings and preserves that workspace choice for when you leave KDE mode.

<details>
<summary>See the Super-overlay settings editor</summary>

[![Mystery 98 window-controls editor with modifier-only visibility, button-size and position settings](docs/features/super-overlay-settings.png)](docs/features/super-overlay-settings.png)

*Author-supplied screenshot of the overlay editor. It shows the settings for controls drawn on the target window; it is not an extra title bar on that target.*

</details>

[Window-controls guide →](effects/window_close/README.md)

## Clipboard history and KDE snap layouts

**The clipboard icon beside Notifications, or Super+Shift+V, opens clipboard history.**
The themed dropdown follows your monitor and top/bottom bar, and uses the same
close effects as Apps and Power, including Burn when enabled. Search recent text and images, pin
useful entries, delete items, or pause collection. Enter copies the selected
item and returns you to the app; Ctrl+V pastes. Recent history stays in memory,
while explicit pins survive logout. [Clipboard guide →](clipboard/README.md)

**KDE mode supports snap layouts.** Drag to a side for halves or a corner for
quarters. Drag to the top edge to reveal a compact picker with halves, quarters
and thirds. Pause briefly over the preview, then release. Drag the shared border
between snapped windows to resize them together. Dragging a window away restores
its previous size. Escape cancels snapping. The gear editor includes
an **Apply snap settings** control for all KDE workspaces. Other workspace modes
keep their existing drag behavior.

## One cube per monitor

**Each monitor owns a cube with 4–10 workspace sides, numbered locally on its own taskbar.** Hold **Ctrl+Alt+left mouse** and drag to rotate the cube on that monitor. Release to choose a face; Escape cancels. The other monitors keep their current workspaces. Use **+** to add a side, up to ten. The red **×** removes an empty workspace while keeping at least four. Added and removed sides are saved for future logins. **Super+0** selects side 10 when it exists.

**Super+1–0** switches faces on the monitor under the pointer; **Super+Shift+1–0** sends the active window to a face there. Choose standard workspace animations or automatic cube rotation when switching normally. Customize wall transparency, ceiling/floor artwork, moving skies and the spacing/thickness of raised **3D windows**.

[![Midnight Transit cube with live application windows and themed ceiling artwork](docs/features/monitor-cube.png)](docs/features/monitor-cube.png)

*Actual compositor preview of one monitor's cube, captured in an isolated session. Each connected monitor has its own cube and workspace selection.* [Cube guide →](effects/cube/README.md)

## Copy, Cut and Move with Fusion Files

**Fusion Files has its own streaming engine for local Copy, Cut/Paste and Move operations.** Files begin transferring while totals are counted in the background. The themed card shows the current file, file counts, bytes, speed and progress, with pause/resume and cancel controls.

| Compact progress | Expanded attention queue |
| :---: | :---: |
| [![Animated transfer-card preview with file counts, bytes, speed and pause/cancel controls](docs/features/transfer-card.png)](docs/features/transfer-card.png) | [![Expanded transfer preview showing a completed retry, a name conflict and per-item action controls](docs/features/transfer-attention.png)](docs/features/transfer-attention.png) |

- **Keep useful work moving.** Accessible files continue while conflicts or errors collect in an expandable attention panel below the same card.
- **See what your choice did.** Retry, Skip, Replace and administrator-access actions update each row's status. Apply a decision to similar issues, filter the queue, or save a report.
- **Move with verification.** Same-filesystem moves use an atomic rename when possible. Cross-filesystem moves copy and compare the contents before removing unchanged, verified originals. Skipped items stay at the source.
- **Undo local transfers.** A disk-backed journal records the operation, and Undo checks for changed files before removing copied results.
- **Use the same progress interface for archives.** The bundled **7-Zip** manager handles compression and extraction with Fusion's animated cards and attention queue.

*The transfer pictures are previews with sample jobs; their speeds and counts are examples.* [File-engine guide →](file_manager/README.md#dragging-files) · [Archive manager →](archive_manager/README.md)

## More of the desktop, built in

**Wobbly windows, Burn closing effects, per-monitor minimize docks and live task switchers** bring the Compiz-style desktop together. **Real Desktop icons** show your files and folders, with positions remembered per monitor. Theme presets coordinate the launcher, panels, controls, icons, cursors, sounds, wallpapers and transfer animations, while Mix & match lets you choose pieces independently.

**[Integra · Ivory Midnight](theme/INTEGRA.md)** adds pearl, lilac and sakura-rose
styling, six wallpapers, matching folders and cursors, overhead drifting-car transfers,
a pearl dock and soft original sounds. Dark, Light and High contrast are included.

**Presets in two columns, with room for your favorites.** Each theme card has an
animated **Hide** button that sends it into a scrollable dock below the gallery.
Name your own dock tabs, drag thumbnails between highlighted tabs and click a
thumbnail to restore its card. The last active tab is remembered; deleting a tab
asks where to transfer its contents. Hiding or restoring a card keeps your
current theme applied. The center arrow smoothly folds the dock into a slim tab
strip. Organization and the expanded/collapsed state are remembered and included
in Default Settings → Themes & artwork.
Narrow windows use one column to keep the cards readable.

**Fusion Files, Fusion Viewer, the Control Panel, KVM tools, the Proton application manager and remote desktop** are part of the desktop. **Control Panel → RDP** combines outgoing RDP/VNC connections and incoming desktop sharing in two tabs. RDP keeps its native session window, saved connections, wallet credentials and auto-hiding toolbar; VNC connections use TigerVNC. [Desktop icons →](desktop_menu/README.md) · [Control Panel →](control_panel/README.md) · [Remote desktop →](control_panel/rdp/README.md)

**Video wallpapers, unified Start search, phone integration, persistent power settings and per-monitor picture controls** extend the everyday desktop. Super+W remembers Pictures or Videos, and the Start menu finds apps, Control Panel tools and Fusion Settings pages together. Phone, Power and Displays & arrangement live in Fusion Settings.

**Keep your wallpaper gallery personal.** Each Super+W wallpaper has an animated
Hide button. Hidden pictures and videos move into a persistent, scrollable strip
below the gallery, arranged in two staggered rows. Click a thumbnail to restore
it; hiding never deletes a file or changes the wallpaper already on your desktop.
The hidden list is saved with wallpaper-selector preferences and is included in
Fusion Settings → Default Settings save, load and reset.

Organize hidden wallpapers with named tabs at the top left of the strip. **+**
creates a tab, **Rename** changes its name, and the last active tab is remembered.
Newly hidden wallpapers go into that tab. Drag a thumbnail up onto another tab
to move it; the destination lights up and opens after the drop. Hover over the
tab scroll arrows to reach more tabs, or use a thumbnail's **Move to tab** menu.
**Delete** first asks which remaining tab should receive every hidden wallpaper;
cancelling keeps the tab and its contents. Existing hidden wallpapers stay in
the initial **Hidden** tab, and tab names, contents and selection are covered by
Default Settings archives too.

# Hyper Fusion tour

Welcome opens the full tour and nine illustrated guides in the default browser. [Fusion Files](first-steps/fusion-files.html) comes first, with a sidebar linking to drives, network shares, picture previews, disk cleanup and 7-Zip. You can also explore the [Start menu](first-steps/start-menu.html), [YouTube downloader](first-steps/media-download.html), [wallpapers and theme presets](first-steps/wallpapers-themes.html), [Control Panel’s ISO tools](first-steps/control-panel.html), [refresh rate](first-steps/displays.html), [window modes](first-steps/window-modes.html), [minimizing](first-steps/minimize.html) and the [desktop cube](first-steps/cube.html). Every guide works offline with JavaScript disabled and has an edition for each desktop language.

The guide includes 54 lessons in eight chapters, a twelve-step guided first visit, full-text
search, level/video filters, screenshots, ten captioned short demonstrations,
interactive workspace explanations, a printable shortcut reference, and the
Control Panel tool directory. Reading progress and the light/dark reading choice
use browser-local storage and tolerate storage being disabled. The feedback
template stays in memory until copied; it never submits or sends a message.

The Minimize lesson includes a picture gallery for all 36 dock
choices, including Follow desktop theme, plus both Inside Waybar effects and
Classic edge stack: 39 pictures in total. Style names are searchable. The Waybar pictures and instructions show
open apps remaining in place, Fireballs only for minimized apps, optional titles,
and the + and window-mode controls before apps. No effect and titles are the
Waybar defaults. Plain icons retain smooth minimize/restore motion, and the
focused app has a subtle theme-colored background. Click any picture to enlarge it.

The guided route starts in Fusion Files, then visits the four window modes and the Start menu. A keyboard-accessible practice diagram demonstrates each mode. Later stops cover recording,
Cube, moving windows, YouTube MP3/MP4 downloads, wallpapers, task switching, the
minimize dock, file transfers and Control Panel. Numbered steps
come first; demonstrations are expandable. Next records progress, Previous
returns to the last step, and the longer reference lessons remain searchable.

The guide uses its own Binary Knife reading theme. Its complete reading
palettes are bundled from `theme/palettes.json`, independently of the current
desktop theme. Dark is the initial mode; a saved reading-mode choice stays local
to the browser.

## Maintain content

Edit `build_content.py`, then run `python3 config/hypr/tour/build_content.py` from
the repository root. Each lesson lists the implementation or documentation used
to verify it. The builder imports the shipped hotkey metadata and Control Panel
inventory. Do not replace these with a particular user’s saved preferences.
Run `python3 config/hypr/tour/test_tour.py` and
`python3 config/hypr/startup/test_projects.py` after changes.
After adding dock artwork, run `python3 config/hypr/tour/render_minimize.py`.
This renders local WebP pictures from the actual Settings artwork and preview
widgets without applying any desktop settings. The bundle test checks that
every shipped dock choice has its picture.

Keep media local and lightweight: WebP pictures, H.264 MP4 plus VP9 WebM video
fallbacks, and English WebVTT captions. Videos are silent and have visible
instruction captions; accompanying steps provide a text alternative. They play
only when requested. Inspect `file://` use in a real browser, including search,
both reading modes, keyboard use, small widths, and video playback. No build
tool or network connection is required at runtime.

## Media provenance

The interface captures show this repository’s actual Qt/C++ applications and
native Hyprland plugins. New recordings used a disposable profile, sample
documents, a private D-Bus session, and a separate nested compositor. Recording
and settings changes did not touch the working desktop, bootloader, or VMs.
The two small interactive workspace diagrams are explicitly marked illustrations.

Earlier screenshots were reused from `docs/screenshots` for Apps, context menus,
Control Panel, taskbar options, wallpaper browsing, file-transfer settings,
shortcut properties, the task switcher, System ISO, and updates. The GRUB
appearance screenshot was supplied by the user. Updated screenshots show Recorder, Icons,
Window Rules, the dock gallery, Fusion Settings, and KVM Settings using sample
configuration. The feedback illustration is the guide’s own feedback page.
The Ghost Spectre screenshots for Fusion Files, 7-Zip, the Start menu and its settings, the downloader, the two theme selectors and Control Panel were supplied by Xetal. The downloader picture shows the selected address in the browser and the same address in the app. The original fresh-install Files picture was captured using a disposable profile and sample drives.

## Integration

`launch.py` opens the selected local reading edition in the default browser. Its entry points are the tour home, feedback, shortcuts and the Welcome guides. The short guides are ordinary HTML pages with local styles and images. From the repository root, run `python3 config/hypr/tour/build_content.py` and then `python3 config/hypr/language/build_guides.py` to regenerate the English and translated editions.

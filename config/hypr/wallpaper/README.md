# Picture and video wallpapers

Press **Super+W** to open or close the wallpaper ribbon. Scroll, drag, or use
Left/Right to browse. The ribbon and hidden shelf animate in sync with the
refresh rate of the display hosting the selector. Choose **Pictures** or
**Videos** from the dropdown. The selector remembers your choice across
openings and styles. Click a card or press
Enter to select it. Search and collection filters help find a wallpaper;
**Slideshow** previews the collection without changing your desktop until you
choose one.

**Esc** closes any browser style, including while the search box or toolbar
has focus. If a folder or display dialog is open, Esc cancels that dialog first.
An active wallpaper apply finishes before the browser can close.

Opening with **Super+W** explicitly focuses and raises that exact selector
window, including a cached instance, so scrolling works immediately with
click-to-focus enabled. `launcher/activation.py` resolves the current process's
window and only retries its initial map; closing or interacting cancels pending
activation. Do not add a focus timer that keeps stealing focus after opening.
The native check is `python3 tests/check-wallpaper-focus.py /tmp/new-focus-report`.

The center card starts with the current wallpaper of the display where the
selector opens. Cached copies resolve back to their source image in your
collection. If that image is outside your selected folders, it appears as
**Current wallpaper** for that opening without changing your folder choices.

Open **Theme → Wallpapers → Wallpaper Selector** to choose **Floating cards**
(the default), **Gallery window** (the original design), **Frame Lab**, or
**Orbit Atlas**. Floating cards shows the ribbon and
compact controls directly over your desktop, with no enclosing window, blur or
shadow or focus glow. Floating cards opens centered on the monitor under the
pointer, even after an accidental move or resize; it does not use remembered
window positions. Its KDE title bar defaults to off, with controls set to
**Automatic · add missing controls**. The style saves automatically and is used by Super+W. **Open Wallpaper
Selector** also brings an existing selector forward using the saved style.
All four styles share your folders, slideshow, transitions and monitor selection.

**Frame Lab** is a warm brass studio with collection shelves, a large preview,
image information and a curved filmstrip. Drag or scroll the filmstrip, use the
collection slider, or press Left/Right to browse. **Orbit Atlas** is a midnight
teal gallery with thumbnails arranged around a luminous orbit. Click a satellite
to bring its wallpaper into the main preview. In these two styles, clicking a
thumbnail previews it; **Use wallpaper**, Enter or double-clicking the main
preview opens the display picker. Slideshow previews never change the desktop.
Ctrl+F or Ctrl+K focuses search. On shorter windows, image information scrolls
inside its card while the transition and apply controls stay available.

These two gallery designs keep their own visual palettes with any desktop theme.
They show your actual image dimensions and format and use the same image library
as the original selectors.

All bundled theme pictures appear by default. **Theme → Wallpapers → Wallpaper
Selector** has separate picture-folder and video-folder lists, with individual
add/remove controls. The browser's **Add / remove folders** manages the selected
media library. Picture folders include their subfolders, and the bundled picture
collection can be hidden. Removing a folder only removes it from the browser;
it never deletes files. Folder preferences and the selected media type stay
private in `wallpaper/state/browser.json`.

With one display, selecting a picture applies it immediately. With multiple
displays, choose a screen from a preview of the actual layout, including portrait
screens, scaling and offsets. Hover a display to preview your choice. Cancel
returns to browsing without changing any wallpaper. Selections are shared with
Fusion Settings and saved per monitor and theme.

For pictures, choose **Bloom**, **Crossfade**, **Silk sweep**, **Ripple**, **Iris**, **Glide** or
**Instant**. **Random** chooses one of the six animated effects each time you
apply a wallpaper. Ripple adds a liquid wave, Iris opens a rotating aperture,
and Glide slides the new image over the outgoing wallpaper. Animations run
behind applications on the selected display. Disabling compositor animations
also disables wallpaper transitions, including Random, and carousel motion.

## Video playback

Add a video folder, select **Videos**, and choose a card. Multi-monitor systems
use the same display picker; a single monitor applies immediately. Supported
local files include MP4, WebM, MKV, MOV, M4V and AVI, subject to the installed
decoder. FFprobe validates the video and FFmpeg creates its poster preview.

Videos play **muted and looping** through mpvpaper, independently per monitor.
A saved still picture remains available as the fallback. Playback pauses for
fullscreen applications; **Pause video wallpapers while on battery** starts
enabled and can be turned off. Saved video choices
return at login, monitor reconnect and after a wallpaper-backend restart.
Applying a picture or theme wallpaper stops the video on the affected monitor.
If a video is missing, its still fallback is retained.

The picture transition effects described above apply to still images. Video
playback has its own per-monitor state and process lifecycle.

## Implementation and checks

The Qt browser scans folders and decodes bounded thumbnails in worker threads.
Workers finish before Qt shuts down, including when Super+W quickly closes it.
A session-local socket handles the toggle; the browser exits with Hyprland.

The short-lived native transition helper uses GTK layer-shell and OpenGL 3.3.
It draws above hyprpaper and below applications, accepts no keyboard or pointer
input, and exits after handoff. If the helper is unavailable, applying the
wallpaper still works. The existing wallpaper backend owns saving, conflict
checks, cache copies and rollback. Picture transitions do not add a persistent
daemon. Each active video output uses an mpvpaper process managed by the desktop
video service.

Build requirements: `gtk+-3.0`, `gtk-layer-shell-0`, `epoxy`, a C compiler and
`pkg-config`. Setup installs the corresponding development packages and builds
the helper. The browser uses the same PyQt6 and profile theme as Fusion Settings.
Video playback additionally needs FFmpeg/ffprobe, mpv/libmpv and the pinned
mpvpaper build in `desktop_services`. Setup installs the required build/runtime
dependencies; offline snapshots need the built binary. See the
[dependency guide](../../../docs/DEPENDENCIES.md).

```sh
python3 config/hypr/wallpaper/build.py
QT_QPA_PLATFORM=offscreen python3 config/hypr/wallpaper/test_browser.py
PYTHONPATH=config/hypr QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/wallpaper -p test_video_library.py
python3 tests/check-wallpaper.py /tmp/new-wallpaper-check
python3 tests/check-wallpaper.py /tmp/new-gallery-check --browser-only
```

The integration check uses a separate compositor, hyprpaper instance and saved
preferences. It checks real intermediate animation frames, one/two-display
selection, cancel, disconnect handling, transparent overlay rendering, switching
styles from Settings and repeated launcher toggles.

The video-library checks cover separate folders, remembered media selection and
poster handling. `python3 tests/check-desktop-services.py /tmp/new-services-check`
also exercises a real decoder in an isolated session. Physical-display video
rendering and fullscreen/battery behavior still need a hands-on hardware check.

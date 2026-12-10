# Dependencies and portability

**Supported distributions: Arch Linux and CachyOS only.** Current installation testing has confirmed both working. **Support for Manjaro, Fedora and Debian has been dropped.** Other distribution recipes and package names below are legacy reference material, not maintained compatibility claims. See the [current support policy](../README.md#supported-distributions).

The enhanced Kitty terminal bundles pinned **ble.sh** and **bash-completion**
shell sources. It uses Bash and the standard tools already supplied by Setup,
including gawk; no startup download or new shell package is needed. See the
[Terminal guide](TERMINAL.md) and [vendor manifest](../config/hypr/terminal_fetch/vendor/manifest.json).

Run `./x_hyperinstall.sh --check` before installing. The package recipes are in [`installer/dependencies.py`](../installer/dependencies.py); the same file checks executable versions, Python imports, development libraries, Qt private headers and the portal/authentication helpers.

VPN support includes the GUI plugins in the desktop recipe and update checks;
see [Network and VPN connections](NETWORK.md) before changing those dependencies
or collecting an offline ISO package set.

| Area | Required components |
| --- | --- |
| Desktop | Exact Arch Linux/CachyOS runtime and commit from the manifest: Hyprland 0.57.2. Hyprpaper 0.8+, Hyprlock, Waybar 0.15+, Kitty 0.49+, Dolphin, Konsole's Qt 6 embedded terminal, SwayNotificationCenter |
| X11 application compatibility | XWayland; X11/XCB client libraries, including Xpresent and the Qt XCB backend dependencies; xauth, xhost, xdpyinfo, xclip and Zenity. Qt 5/6 Wayland support remains installed for native applications. |
| Python | Python 3.11+, PyQt6 Widgets/Network/DBus/SVG, PyGObject with Gio/GTK 3/GtkLayerShell, Pillow |
| Native builds | C/C++23 compiler, matching Hyprland headers, GLESv2, json-c, libei, CMake, pkg-config, GTK 3, gio-unix, gtk-layer-shell, json-glib, Wayland client/scanner; Qt 5 and 6 Widgets/Concurrent, Qt Network/DBus/Linguist, development tools and private QtGui/QtCore headers; XCB and XCB-RES |
| Capture | grim, slurp, wl-clipboard, wf-recorder, FFmpeg/ffprobe, xdg-desktop-portal-hyprland, GTK desktop portal |
| Audio | PipeWire PulseAudio compatibility, pactl, WirePlumber/wpctl, playerctl |
| Fusion Files search | Python 3 and ripgrep (`rg`) for cancellable text/regex searches; filename search uses the Python standard library |
| Media downloader | yt-dlp, FFmpeg/ffprobe, and a supported Deno, Node.js or QuickJS runtime; wl-paste for selected links |
| Video playback on Arch | VLC and `vlc-plugin-ffmpeg`, which supplies VLC's H.264 decoder for screen recordings and other common video codecs |
| Network | NetworkManager/nmcli, network-manager-applet, nm-connection-editor; the GUI VPN packages `networkmanager-openvpn`, `networkmanager-openconnect`, `networkmanager-l2tp`; BlueZ/bluetoothctl, Blueman. WireGuard uses NetworkManager's native editor. |
| Remote desktop | FreeRDP 3 client libraries and Secret Service tools for outgoing RDP; TigerVNC for outgoing VNC; WayVNC and the pinned hypr-rdp build for incoming session sharing |
| Video wallpapers | FFmpeg/ffprobe, mpv/libmpv and the pinned mpvpaper build |
| Phone, power and monitor controls | KDE Connect, Hypridle, DDCUtil and brightnessctl; hardware features depend on the available kernel/monitor interfaces |
| Desktop-services builds | Meson, Ninja, NASM for optimized x86 OpenH264 builds, Rust/Cargo, Clang/libclang for Rust bindings, and development files for libmpv, PipeWire/SPA, PulseAudio, PAM, GBM, libxkbcommon and libva; distribution package names are maintained in the installer recipes |
| Desktop updates | Git, Python standard-library HTTPS, access to the GitHub repository; native builds use the dependencies above. No automatic system-package installation. |
| Session/tools | libnotify/notify-send, GDBus, GNOME PolicyKit agent (Hyprpolkitagent on Fedora 44 and Debian 13), xdg-utils, xdg-user-dirs, util-linux/flock, procps/pgrep, brightnessctl, Fastfetch, htop, sudo and xhost for elevated graphical tools |
| Appearance | Papirus icon theme, Noto Sans, DejaVu Sans/Mono, Fontconfig; licensed Fira Code Nerd Font, Inter 4.1 and JetBrains Mono 2.304 files are bundled |

The custom Waybar modules use its CFFI v2 interface and its 0.15 workspace taskbar structure. Qt theme plugins use private APIs and are built against the installed Qt versions; session startup checks and rebuilds them after Qt changes. Their source is included.

The installer builds **mpvpaper 1.9** and **hypr-rdp 0.1.9** from pinned sources
under `config/hypr/desktop_services/third_party`, with upstream provenance and
licenses included. The committed `Cargo.lock` is retained in release inventories,
merged update profiles and installation/rollback transactions; temporary process
locks remain excluded. Cargo builds keep `--locked` and need their pinned
dependencies cached or Internet access. Setup includes Clang and its binding
libraries ([Fedora](https://packages.fedoraproject.org/pkgs/llvm/clang-devel/),
[Debian](https://packages.debian.org/trixie/libclang-dev)) and checks the desktop
services' development libraries before compiling.
An offline system snapshot must carry the completed native binaries;
the online/offline ISO images have not been rebuilt for this integration pass.
TigerVNC is `tigervnc` on Arch/Fedora and `tigervnc-viewer` on Debian/Ubuntu;
both `vncviewer` and Debian's `xtigervncviewer` are recognized. See the
[integration record](DESKTOP-ROADMAP.md#components-and-validation) and
[remote desktop guide](../config/hypr/control_panel/rdp/README.md).

The supported Arch Linux/CachyOS setup pins **Hyprland 0.57.2**, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`. Setup supplies the complete signed runtime in [`runtime/arch.json`](../config/hypr/runtime/arch.json), including Aquamarine ABI 15 and Hyprgraphics ABI 5. The older Fedora 44 and Debian 13 manifests are retained as unsupported legacy material. Matching Arch packages are bundled and can also be fetched from the official archive with checksum and signature verification. All twelve Arch runtime packages are held through `/etc/pacman.d/xetal-hyprland.conf`.

The remaining desktop/build dependencies are fetched through the recipient's own distribution repositories. On Arch-family systems, Setup resolves and applies a coordinated full package upgrade with the matching runtime, rather than mixing a pinned compositor with whatever library ABI the mirrors currently offer. An older Python interpreter is restarted after a major/minor Python upgrade, preserving the setup arguments and runtime recovery record. Dependency/conflict checks remain enabled. See [Setup and recovery](INSTALLER.md).

For systems that have not been updated recently, Setup first updates the installed distribution signing-key packages using normal signature verification. This follows Arch's [keyring-before-system-upgrade procedure](https://wiki.archlinux.org/title/Pacman/Package_signing#Upgrade_system_regularly); it also retains the Manjaro, CachyOS or EndeavourOS keyring when installed. The one-year-old bootstrap test reproduced unknown-trust errors without this step. Keyring updates are trust-data updates and remain installed if subsequent runtime setup fails.

The 0.57 Lua compatibility layer translates the managed configuration, live commands, plugin actions and cube gesture bindings. Separate native sources support the exact 0.56.2 and 0.57.2 commits; other commits remain rejected. Native effects and configuration must validate against the distribution's runtime contract before activation.

The compatibility `hyprctl` lives inside the profile and is inherited only by applications launched through this desktop's commands. It translates legacy desktop actions and live settings to Lua; native queries pass through. It does not replace `/usr/bin/hyprctl`, change shell profiles, or export its PATH to D-Bus/systemd. Hyprland 0.56.2 continues to use its native `.conf` entry point.

On 0.56.2, the [startup adapter](../config/hypr/runtime/notices/plugin.cpp) acknowledges the known `.conf` migration reminder. The [0.57 adapter](../config/hypr/runtime/notices/plugin_057.cpp) additionally enforces the Compiz-only wobble policy independently of whether Compiz is enabled. It disables native wobble and prevents its transformer from activating after reloads or explicit enable requests. Configuration errors remain visible. Setup builds the appropriate adapter, and the profile loads it on every login.

The C++ [Control Panel](CONTROL-PANEL.md) builds from the included CachyOsTools engine. Its Arch-specific system/ISO tools retain their own runtime requirements. Qt SVG supplies its themed icons; translation build tools are packaged as `qt6-tools` on Arch, [qt6-qttools-devel/qt6-linguist on Fedora](https://packages.fedoraproject.org/pkgs/qt6-qttools/), and `qt6-tools-dev` plus [qt6-l10n-tools on Debian](https://packages.debian.org/sid/utils/qt6-l10n-tools).

The Control Panel build uses every CPU available to the installer, including logical threads, and prints the parallel job count. The installer also prints its source revision and checks the complete configuration before compilation, then validates the built profile again before activation.

Its integrated [Proton page](../config/hypr/control_panel/proton/README.md) adds
libcurl >= 7.85, libarchive and OpenSSL Crypto development dependencies. Setup
uses `curl`/`libarchive` on Arch, `libcurl-devel`/`libarchive-devel` on Fedora, and
`libcurl4-openssl-dev`/`libarchive-dev` on Debian, alongside the existing OpenSSL
and Qt Concurrent packages. `cabextract` is supplied for Winetricks components.
Proton and UMU are downloaded separately when requested in Control Panel.

The private GTK 3 preview module is built by the same theme builder. Qt previews use Qt Concurrent for background loading; both dependencies are supplied by the existing GTK/Qt development package recipes. See [file picker coverage](FILE-PREVIEWS.md).

### XWayland and VLC startup

Setup explicitly installs the X11 compatibility package group on Arch-family systems, Fedora and Debian. The server packages are `xorg-xwayland`, `xorg-x11-server-Xwayland` and `xwayland`, respectively. The client libraries include the [Qt XCB requirements](https://doc.qt.io/qt-6/linux-requirements.html), plus Xpresent and other common runtime libraries used by bundled applications. Setup checks that each required shared library can load and reports missing libraries or loader errors before activating the desktop. These packages cover common X11 client requirements; individual applications can still need additional dependencies.

Hyprland starts XWayland and supplies its `DISPLAY` value. Native Wayland applications retain their Wayland backends; Setup does not force an X11 backend globally or install a separate Xorg desktop session.

VLC 3.0.24's [Qt interface checks X11 before opening and selects the xcb backend](https://github.com/videolan/vlc/blob/3.0.24/modules/gui/qt/qt.cpp). A working native Wayland desktop does not prove that this X11 compatibility connection works. Do not force `QT_QPA_PLATFORM=xcb` globally to fix one application.

Arch-family Setup also installs `vlc` and [`vlc-plugin-ffmpeg`](https://archlinux.org/packages/extra/x86_64/vlc-plugin-ffmpeg/). Arch splits VLC's codecs into separate packages; installing `ffmpeg` or the base VLC packages alone does not provide VLC's FFmpeg decoder. Without the plugin, the player can open with black video and report `Codec 'h264' ... is not supported` for Hyper Fusion's MP4 screen recordings. On an existing installation with matching VLC/FFmpeg package versions, install the missing plugin with `sudo pacman -S --needed vlc-plugin-ffmpeg`, then reopen VLC. Keep the distribution's dependency and signature checks enabled. This repair needs no global Qt backend override or forced software video output. See [Arch's codec guidance](https://wiki.archlinux.org/title/Codecs_and_containers).

The [session helper](../config/hypr/scripts/xwayland-session.py) watches this compositor's X11 socket. With abstract sockets disabled, [Hyprland 0.56.2 creates both `X<N>` and `X<N>_`](https://github.com/hyprwm/Hyprland/blob/v0.56.2/src/xwayland/Server.cpp). If the standard pathname disappears but the backup listener is alive, the helper restores access with a hard link to that socket. Unlike a user-owned symlink in the root-owned sticky X11 directory, the socket link also works for authenticated root applications when Linux protected-symlink rules are enabled. It checks the display lock, ownership, file types, socket identity and peer credentials against the live compositor IPC connection. It leaves existing files and sockets intact; its only migration is a verified legacy symlink pointing to this exact backup. It never restarts XWayland, changes access-control rules, or changes another desktop's environment. It exits when the compositor disconnects; no persistent user service is installed.

Run `python3 ~/.config/hypr/scripts/xwayland-session.py --check` for a read-only diagnosis. The helper's transition log is `xwayland-session.log` in the current Hyprland runtime directory, subject to the existing session logging preference. If both listeners are lost, this helper reports the problem; it cannot recreate the server's listening descriptors without restarting the session. Save work before logging out in that situation.

Administrator GUI shortcuts use **Apps → right-click shortcut → Properties → Run as administrator**. Enter the actual program command without `sudo`. The profile-local `scripts/xsudo.sh` / `gui-admin.py` wrapper repairs the verified display endpoint when necessary, requests authentication, selects XWayland only for that elevated process, and leases `SI:localuser:root` display access until the last concurrent launch exits. Existing display grants remain unchanged. From a Hyprland terminal, use `~/.config/hypr/scripts/xsudo.sh PROGRAM [arguments...]`; raw `sudo` alone does not provide display authorization. Never use `xhost +` or disable `fs.protected_symlinks`. Bundled applications can also report independent font-cache or Qt compatibility warnings; diagnose those separately from a failed X11 connection.

Tests must use offscreen Qt, disposable sockets outside `/tmp/.X11-unix`, or a nested compositor with XWayland disabled. Never unlink or rename the active display's sockets or locks to make room for a test display. Socket recovery tests exercise missing paths, conflicting entries, stale listeners, mismatched ownership/identity and session shutdown entirely in a temporary directory.

The **Compiz Burn** close effect has separate adapters for the exact Hyprland **0.56.2 and 0.57.2** commits documented in [its guide](../config/hypr/effects/burn/README.md), on x86-64/OpenGL. It needs a C++23 compiler, matching Hyprland headers exposed through `pkg-config hyprland`, and GLESv2 development files. Build and runtime ABI checks reject mismatches. Setup requires a successful build; the effect remains configurable in **Theme → Window effects → Burn**.

**Desktop Cube & 3D Windows** uses the same tested Hyprland ABI and C++23/OpenGL requirements as Burn, plus json-c and libei development headers (`json-c`, `libeis-1.0`). Its sources and required build are included in the installer. A missing dependency or failed build stops the new installation before replacing the profile. See the [Cube guide](../config/hypr/effects/cube/README.md).

**Fireball Minimize** uses the same pinned ABI, OpenGL renderer and `libeis-1.0` headers. Its required adapter also supplies workspace-aware Front/Back ordering. See the [Minimize guide](../config/hypr/effects/minimize/README.md).

Fusion Viewer uses the installed Qt image readers. Common image formats are included with Qt; additional readers such as HEIF, AVIF, camera RAW and PSD depend on the distribution's Qt image-format plugins.

Xetal Files speaks the [KDE JobView interfaces](https://invent.kde.org/frameworks/kjobwidgets) used by Dolphin/KIO and Ark. It starts only for this Hyprland session and leaves any existing job-service owner in charge. Applications that draw their own progress windows independently of these interfaces retain their own UI. No KDE configuration or system service is replaced.

Fusion Files and desktop archive actions use the [bundled 7-Zip 26.06 engine](../config/hypr/archive_manager/README.md).
Its complete compressed source, compiled Linux x86-64 engine, adapter source and
licenses ship in the normal installation/update payload. No Ark or system 7-Zip
package is required, and upstream 7-Zip updates cannot change the bundled engine.
Rebuilding it is an optional maintainer operation using GCC and make; recipients
use the included executable and the existing PyQt6/transfer runtime.

The media popup can update its private copy from the [official yt-dlp releases](https://github.com/yt-dlp/yt-dlp/releases), with SHA-256 verification and an atomic replacement. Current YouTube extraction also needs the [EJS scripts and a supported JavaScript runtime](https://github.com/yt-dlp/yt-dlp/wiki/EJS). The official update archive includes EJS; Deno, Node.js or QuickJS and FFmpeg remain distribution dependencies.

Automatic compositor installation supports Arch-based x86-64, mutable Fedora 44 x86-64 and Debian 13 amd64 systems. Fedora uses its own signed RPM bundle, including matching headers/libraries and DNF version locks; see [Fedora setup](INSTALLER.md#fedora-44). Debian 13 uses a separate 22.3 MB native DEB bundle, with matching libraries, headers and dedicated APT pins; see [Debian setup](INSTALLER.md#debian-13). Other distributions, including Ubuntu, must supply the exact native manifest version and commit themselves. Repository availability differs by release. On Arch, Setup uses the official Arch archive; on Fedora 44 it uses the bundled signed COPR RPMs. Arch and Fedora retain their normal package signature checks. Debian verifies the bundled native files against its trusted release manifest and uses authenticated APT repositories for ordinary dependencies. All paths retain dependency checks, without adding a third-party package repository or forcing incompatible libraries. Manual dependency installations can use `--skip-packages` after satisfying the same checks.

Before any compositor change, initial Setup and foreground updates check the OS family, architecture and package tools. Arch preflight resolves the matching runtime, desktop packages and system upgrade together in pacman's print mode, including minimum versions of Waybar, Kitty and Hyprpaper. Missing dependencies are selected for installation automatically; an unresolved package conflict stops before changing the compositor. Fedora 44 resolves its matching RPMs and desktop packages with DNF, and Debian 13 resolves its native bundle with APT. Unsupported releases, immutable OSTree desktops and non-x86-64 hardware receive an early explanation.

On Arch, a failed package check includes both pacman output streams in Installation details and `~/.local/state/xetal-hyprland/setup.log`. Preflight refreshes a disposable copy of the configured repository metadata and combines it with the real installed package database and verified runtime bundle. It does not change host packages or host repository databases. The line naming a conflict can be on standard output even when the summary is on standard error; both are retained.

The [installer compatibility workflow](../.github/workflows/installer-compatibility.yml) checks current Arch, CachyOS v3/v4, EndeavourOS and Manjaro stable repositories, plus upgrades from real Arch package metadata dated **2025-11-05** and **2026-05-05**. Reproduce the one-year and six-month checks with `python3 tests/repository_matrix.py --distro arch --historical 2025/11/05 --historical 2026/05/05 --output repository-report.json`. Historical tests populate installed-package records for the old desktop and its transitive dependencies, then resolve the complete upgrade against today's repositories; they do not merely test an empty root. These read-only matrix checks never change host packages.

Separate disposable-container jobs perform actual Arch installation, dependency checks, native effect builds and recovery, both from a fresh base and from a newer upstream Hyprland. The historical installation job starts from the official **2025-11-01 bootstrap** with **2025-11-05 packages**, then upgrades to current repositories and runs the same tests. Local validation on 2026-11-05 passed from Python 3.13.7, pacman 7.0 and the 20251027 keyring: all required dependencies installed, Burn/Cube/Minimize built, and both normal recovery and injected-failure recovery succeeded. The authentication suite also tests missing-sudo selection and a real su/PAM password exchange in a disposable filesystem.

An additional historical bootstrap check started without Python or sudo and successfully installed Python 3.14.9 through the prerequisite helper. On current Arch, the complete installer `--prepare` build passed: Qt theme plugins, Control Panel, Fusion Files, Waybar modules, capture helpers, cursors/icons and all four native effects, followed by full configuration validation. That run also verified restoring the newer upstream runtime and recovery after an injected failure. CI repeats full builds from both historical prerequisite variants and fresh/current Arch bases.

Fedora 44 and Debian 13 retain their native installation/build/recovery jobs. These checks establish specific tested package combinations; graphical login, GPU/driver behavior, arbitrary third-party packages and older Fedora/Debian major releases still require their own validation. Setup never treats an unsupported release as compatible just by disabling dependency checks.

Recent rolling distributions are the easiest match. Older stable distribution releases may ship Hyprland/Waybar/Kitty versions below the requirements. A successful package-manager command alone does not bypass the subsequent version and build checks.

Hardware modes are captured only from the recipient's running compositor. Without that connection, preferred-mode auto placement is used. The included original DP-4/DP-5/DP-6 profile is explicit opt-in. Ordinary Linux home paths are supported; paths containing spaces or configuration metacharacters are rejected before any files are copied, because the upstream configuration formats interpret those characters differently.

Upstream references: [Waybar](https://github.com/Alexays/Waybar), [Hyprpaper](https://github.com/hyprwm/hyprpaper), [Arch Waybar package](https://archlinux.org/packages/extra/x86_64/waybar/), [Arch Kitty package](https://archlinux.org/packages/extra/x86_64/kitty/), [Fedora Qt private headers](https://packages.fedoraproject.org/pkgs/qt6-qtbase/qt6-qtbase-private-devel/), [Debian Qt development packages](https://sources.debian.org/src/qt6-base/6.11.2%2Bdfsg-5/debian/control).

Font package references: [Arch DejaVu](https://archlinux.org/packages/extra/any/ttf-dejavu/), [Fedora DejaVu](https://packages.fedoraproject.org/pkgs/dejavu-fonts/), [Debian DejaVu](https://packages.debian.org/en/stable/fonts-dejavu-core).

KVM Settings uses OpenSSL for signed package verification, `remote-viewer` (virt-viewer) for SPICE/VNC consoles, `virt-fw-vars` for UEFI display preferences, and GnuTLS `certtool` for private TPM certificate generation. These are included in the distribution recipes, together with GCC/C++, make, CMake, autoconf/automake/libtool, Perl, gettext, gawk, expect, socat, OpenSSL/GnuTLS, libtasn1, GMP, GLib, libseccomp, FUSE and libei development packages. Hardware and image tools include tpm2-tools, dmidecode, pciutils, usbutils, mtools, dosfstools, util-linux and kmod. Capability checks verify these tools before installation. Downloaded KVM runtime components do not require rebuilding. The QEMU bundle's SDL compatibility library also loads the host SDL3 runtime; Fedora's recipe explicitly installs `SDL3`, and the Debian 13 bundle supplies a newer native `libsdl3-0`, rather than relying on another desktop package to pull it in. Custom source rebuilds still require the matching source checkout; private development trees are not shipped. The published custom kernel module supports only its listed AMD/kernel combination.

On Arch, the [`perl` package](https://archlinux.org/packages/core/x86_64/perl/files/) provides `pod2man` under `/usr/bin/core_perl`. The installer and update builder add existing Perl script directories to their own process PATH before checking dependencies, including after package installation. This works in a terminal opened before Perl was installed without changing shell profiles or requiring another login. To retry an older downloaded installer that stopped at `Missing command: pod2man`, run `PATH="$PATH:/usr/bin/core_perl" ./x_hyperinstall.sh` from its extracted directory.

`virt-fw-vars` is provided by `virt-firmware` on Arch and `python3-virt-firmware` on [Fedora](https://packages.fedoraproject.org/pkgs/python-virt-firmware/python3-virt-firmware/) and [Debian](https://ftp.debian.org/debian/pool/main/v/virt-firmware/). The terminal emblem uses the same Qt SVG bindings already used by the desktop; rendered PNGs are cached in the recipient's cache directory.

The Arch Software catalog uses `archlinux-appstream-data` for desktop app names,
descriptions, categories and cached icons, plus `kimageformats` for image formats
used by the cache. Setup includes both; its dependency check detects missing
AppStream metadata on Arch. Local browsing uses the configured Pacman databases
and never runs a repository synchronization.

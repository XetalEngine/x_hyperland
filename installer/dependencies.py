"""Distribution packages and capability checks. No installation at import time."""
from pathlib import Path
from ctypes import CDLL
from ctypes.util import find_library
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import runtime_install
import command_paths

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'config/hypr/effects'))
import native_toolchain

# XWayland hosts older X11 clients inside Hyprland. Install its client libraries
# explicitly, including libraries bundled Qt/GLFW applications load at runtime.
# Keep the native Qt Wayland packages below alongside these compatibility tools.
X11_PACKAGES = {
    'arch': '''xorg-xwayland xorg-xauth xorg-xhost xorg-xdpyinfo xclip zenity
        libx11 libxext libxrender libxrandr libxinerama libxcursor libxi libxtst
        libxfixes libxcomposite libxdamage libxpresent libsm libice libxcb
        libxkbcommon-x11 xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms
        xcb-util-renderutil xcb-util-wm qt5-base qt6-base'''.split(),
    'fedora': '''xorg-x11-server-Xwayland xorg-x11-xauth xhost xdpyinfo xclip zenity
        libX11 libXext libXrender libXrandr libXinerama libXcursor libXi libXtst
        libXfixes libXcomposite libXdamage libXpresent libSM libICE libxcb
        libxkbcommon-x11 xcb-util xcb-util-cursor xcb-util-image xcb-util-keysyms
        xcb-util-renderutil xcb-util-wm qt5-qtbase-gui qt6-qtbase-gui'''.split(),
    'debian': '''xwayland xauth x11-xserver-utils x11-utils xclip zenity
        libx11-6 libx11-xcb1 libxext6 libxrender1 libxrandr2 libxinerama1 libxcursor1 libxi6 libxtst6
        libxfixes3 libxcomposite1 libxdamage1 libxpresent1 libsm6 libice6 libxcb1
        libxkbcommon-x11-0 libxcb-util1 libxcb-cursor0 libxcb-image0 libxcb-keysyms1
        libxcb-render-util0 libxcb-icccm4 libxcb-xinerama0 libxcb-xkb1'''.split(),
}
X11_LIBRARIES = '''libX11.so.6 libX11-xcb.so.1 libXext.so.6 libXrender.so.1
    libXrandr.so.2 libXinerama.so.1 libXcursor.so.1 libXi.so.6 libXtst.so.6
    libXfixes.so.3 libXcomposite.so.1 libXdamage.so.1 libXpresent.so.1 libSM.so.6 libICE.so.6
    libxcb.so.1 libxkbcommon-x11.so.0 libxcb-util.so.1 libxcb-cursor.so.0
    libxcb-image.so.0 libxcb-keysyms.so.1 libxcb-render-util.so.0 libxcb-icccm.so.4
    libxcb-xinerama.so.0 libxcb-xkb.so.1'''.split()

PACKAGES = {
    'arch': '''git rclone gvfs gvfs-smb smbclient hyprpaper hyprlock waybar kitty dolphin konsole kio kwallet kwindowsystem kiconthemes kguiaddons kio-extras kio-admin udisks2 swaync grim slurp wf-recorder wl-clipboard xorg-xwayland
        libtorrent-rasterbar shared-mime-info desktop-file-utils
        xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xdg-utils xdg-user-dirs
        python python-psutil python-pyqt6 layer-shell-qt python-gobject python-pillow gcc cmake libxcb pkgconf gtk3 gtk-layer-shell librsvg libepoxy json-glib json-c
        qt5-base qt5-wayland qt6-base qt6-wayland qt6-svg qt6-tools qt6-translations kimageformats wayland wayland-protocols
        networkmanager network-manager-applet iputils blueman bluez-utils pipewire-pulse wireplumber alsa-lib
        playerctl brightnessctl fastfetch htop libnotify polkit-gnome papirus-icon-theme noto-fonts ttf-dejavu
        yt-dlp ffmpeg vlc vlc-plugin-ffmpeg deno sudo bubblewrap xorg-xhost xorg-xcursorgen hyprcursor openssl virt-viewer virt-firmware gnutls
        base-devel autoconf automake libtool make perl gettext gawk expect socat pacman-contrib pkgfile archlinux-appstream-data
        libtasn1 gmp libseccomp fuse3 libei tpm2-tools dmidecode pciutils usbutils
        mtools dosfstools syslinux util-linux parted e2fsprogs libisoburn wimlib xz kmod python-cryptography keyutils libsecret freerdp curl libarchive cabextract'''.split(),
    'fedora': '''git rclone fuse3 gvfs gvfs-smb samba-client hyprpaper hyprlock waybar kitty dolphin konsole konsole-part kf6-kio-devel kf6-kwallet-devel kf6-kwindowsystem-devel kf6-kiconthemes-devel kf6-kguiaddons-devel kio-extras kio-admin udisks2 SwayNotificationCenter grim slurp wf-recorder wl-clipboard xorg-x11-server-Xwayland
        rb_libtorrent-python3 shared-mime-info desktop-file-utils
        xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xdg-utils xdg-user-dirs
        python3 python3-psutil python3-pyqt6 layer-shell-qt python3-gobject python3-pillow gcc gcc-c++ cmake libxcb-devel pkgconf-pkg-config procps-ng glslang-devel
        gtk3-devel gtk-layer-shell-devel librsvg2 libepoxy-devel json-glib-devel json-c-devel qt5-qtbase-devel qt5-qtbase-private-devel
        qt5-qtwayland qt6-qtbase-devel qt6-qtbase-private-devel qt6-qtwayland qt6-qtsvg qt6-qttools-devel qt6-linguist qt6-qttranslations wayland-devel wayland-protocols-devel
        NetworkManager NetworkManager-tui network-manager-applet nm-connection-editor iputils blueman bluez
        pipewire-pulseaudio wireplumber pulseaudio-utils alsa-lib playerctl brightnessctl fastfetch htop SDL3
        libnotify hyprpolkitagent papirus-icon-theme papirus-icon-theme-dark google-noto-sans-fonts dejavu-sans-fonts dejavu-sans-mono-fonts
        yt-dlp+default ffmpeg-free nodejs sudo bubblewrap xhost xcursorgen hyprcursor openssl virt-viewer python3-virt-firmware gnutls-utils
        autoconf automake libtool make perl gettext gawk expect socat openssl-devel
        libtasn1-devel gmp-devel glib2-devel gnutls-devel libseccomp-devel fuse3-devel libei-devel libeis-devel
        tpm2-tools dmidecode pciutils usbutils mtools dosfstools syslinux syslinux-nonlinux util-linux parted e2fsprogs xorriso wimlib-utils xz kmod python3-cryptography keyutils-libs libsecret freerdp-devel libcurl-devel libarchive-devel cabextract'''.split(),
    'debian': '''git rclone fuse3 gvfs gvfs-backends gvfs-fuse samba-common-bin hyprpaper hyprlock waybar kitty dolphin konsole konsole-kpart libkf6kio-dev libkf6wallet-dev libkf6windowsystem-dev libkf6iconthemes-dev libkf6guiaddons-dev kio-extras kio-admin udisks2 sway-notification-center grim slurp wf-recorder wl-clipboard xwayland
        python3-libtorrent shared-mime-info desktop-file-utils
        xdg-desktop-portal-hyprland xdg-desktop-portal-gtk xdg-utils xdg-user-dirs
        python3 python3-psutil python3-pyqt6 python3-pyqt6.qtsvg python3-pyqt6.qtquick qml6-module-qtqml qml6-module-qtqml-models qml6-module-qtqml-workerscript qml6-module-org-kde-layershell
        python3-gi python3-pil gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 gir1.2-rsvg-2.0 build-essential cmake libxcb1-dev libxcb-res0-dev libxcb-xkb-dev pkg-config glslang-dev libsdl3-0
        libgtk-3-dev libgtk-layer-shell-dev libepoxy-dev libjson-glib-dev libjson-c-dev qtbase5-dev qtbase5-private-dev qtwayland5
        qt6-base-dev qt6-base-dev-tools qt6-base-private-dev qt6-wayland libqt6svg6 qt6-tools-dev qt6-l10n-tools qt6-translations-l10n libwayland-dev libwayland-bin wayland-protocols
        network-manager network-manager-gnome iputils-ping iputils-tracepath blueman bluez pipewire-pulse wireplumber pulseaudio-utils libasound2t64
        playerctl brightnessctl fastfetch htop libnotify-bin hyprpolkitagent papirus-icon-theme fonts-noto-core fonts-dejavu-core
        yt-dlp ffmpeg nodejs sudo bubblewrap pkexec x11-xserver-utils x11-apps hyprcursor-util openssl virt-viewer python3-virt-firmware gnutls-bin
        autoconf automake libtool libtool-bin make perl gettext gawk expect socat libssl-dev
        libtasn1-6-dev libgmp-dev libglib2.0-dev libgnutls28-dev libseccomp-dev libfuse3-dev libei-dev libeis-dev
        tpm2-tools dmidecode pciutils usbutils mtools dosfstools syslinux syslinux-common util-linux fdisk bsdextrautils parted e2fsprogs xorriso wimtools xz-utils kmod python3-cryptography libkeyutils1 libsecret-tools freerdp3-dev libcurl4-openssl-dev libarchive-dev cabextract'''.split(),
}
# Include the GUI packages, not just the service-only plugin packages. Without
# them nm-connection-editor silently omits VPN from its connection-type picker.
VPN_PACKAGES = ['networkmanager-openvpn', 'networkmanager-openconnect', 'networkmanager-l2tp']
PACKAGES['arch'] += VPN_PACKAGES
DESKTOP_SERVICE_PACKAGES = {
    'arch': 'wayvnc tigervnc kdeconnect mpv hypridle ddcutil nasm meson ninja rust clang libpipewire pam mesa libpulse libxkbcommon libva'.split(),
    'fedora': 'wayvnc tigervnc kde-connect mpv mpv-devel hypridle ddcutil nasm meson ninja-build rust cargo clang clang-devel pipewire-devel pam-devel mesa-libgbm-devel pulseaudio-libs-devel libxkbcommon-devel libva-devel'.split(),
    'debian': 'wayvnc tigervnc-viewer kdeconnect mpv libmpv-dev hypridle ddcutil nasm meson ninja-build rustc cargo clang libclang-dev libpipewire-0.3-dev libpam0g-dev libgbm-dev libpulse-dev libxkbcommon-dev libva-dev'.split(),
}
for _family, _packages in DESKTOP_SERVICE_PACKAGES.items():
    PACKAGES[_family] += _packages

for _family, _packages in X11_PACKAGES.items():
    PACKAGES[_family] = list(dict.fromkeys([*PACKAGES[_family], *_packages, 'ripgrep']))

COMMANDS = '''wayvnc vncviewer kdeconnect-cli mpv hypridle ddcutil meson ninja cargo rustc clang git rg Hyprland hyprctl Xwayland hyprpaper hyprlock waybar kitty dolphin konsole udisksctl lsblk swaync swaync-client grim slurp wf-recorder
    wl-copy wl-paste xdg-open xdg-user-dir nmcli nm-applet nm-connection-editor nmblookup bluetoothctl blueman-manager
    pactl wpctl playerctl brightnessctl fastfetch htop notify-send gdbus pgrep flock
    xcursorgen hyprcursor-util cc c++ g++ cmake pkg-config wayland-scanner fc-match yt-dlp ffmpeg ffprobe sudo xhost xauth xdpyinfo xclip zenity openssl remote-viewer virt-fw-vars certtool
    update-mime-database update-desktop-database make autoconf autoreconf automake aclocal libtool libtoolize perl pod2man gettext gawk expect socat
    tpm2_getcap dmidecode lspci lsusb mcopy mtype fsck.fat losetup modinfo secret-tool parted xzcat hexdump'''.split()
LIBRARIES = ['gtk+-3.0','gio-unix-2.0','gtk-layer-shell-0','epoxy','json-glib-1.0','Qt5Widgets','Qt6Widgets','Qt5Concurrent','Qt6Concurrent','wayland-client','xcb','xcb-res',
             'openssl','libcurl','libarchive','libtasn1','gmp','glib-2.0','gnutls','libseccomp','fuse3','libeis-1.0','json-c','xcb-xkb',
             'freerdp3','freerdp-client3','winpr3',
             'mpv','libpipewire-0.3','libspa-0.2','libva','libva-drm','xkbcommon','gbm','pam']
# Hyprland comes from the exact, signed package selected by Setup.
MINIMUM = {'waybar':(0,15,0),'kitty':(0,49,0),'hyprpaper':(0,8,0)}


def distribution():
    # The standard reader handles quoted values, ID_LIKE and /usr/lib fallback
    # without executing the file as a shell script.
    try: return platform.freedesktop_os_release()
    except OSError: return {'ID':'linux','PRETTY_NAME':'Unidentified Linux distribution'}


def distro(data=None):
    data = distribution() if data is None else data
    values=[data.get('ID',''),*data.get('ID_LIKE','').split()]
    for name in values:
        if name in ('arch','cachyos','manjaro','endeavouros'):return 'arch'
        if name in ('fedora','rhel'):return 'fedora'
        if name in ('debian','ubuntu','linuxmint','pop'):return 'debian'
    return None


def minimum_versions():
    # Fedora's Kitty 0.47 supports the dashboard, PNG graphics and theme config.
    if runtime_install.policy.debian_host(distribution()): return {**MINIMUM, 'kitty':(0,48,2)}
    return {**MINIMUM, 'kitty':(0,47,1)} if runtime_install.policy.fedora_host(distribution()) else MINIMUM


def platform_problems(auto_packages=True):
    problems=[];data=distribution();family=distro(data)
    name=data.get('PRETTY_NAME',data.get('ID','Linux'))
    if platform.system() != 'Linux':
        return ['Hyper Fusion requires Linux.']
    if platform.machine() != runtime_install.policy.manifest()['architecture']:
        problems.append('This release requires x86-64; detected '+platform.machine()+'.')
    if auto_packages:
        if family not in PACKAGES:
            problems.append(name+' has no automatic package installer in this release. '+
                            'Use --skip-packages only after supplying the exact compositor and all dependencies.')
        elif family != 'arch' and not runtime_install.policy.fedora_host(data) and not runtime_install.policy.debian_host(data) and runtime_install.policy.problem():
            problems.append(name+' needs a native installation of the exact Hyprland version first. '+
                            'The bundled Arch package cannot be installed on this distribution.')
        if Path('/run/ostree-booted').exists():
            problems.append('Automatic package installation is unavailable on an immutable OSTree desktop.')
        tools={'arch':('pacman','pacman-conf','pacman-key','repo-add'),
               'fedora':('dnf','rpm','rpmkeys'),'debian':('apt-get','dpkg-query','dpkg-deb')}.get(family,())
        problems.extend('Required package tool is missing: '+tool for tool in tools if not shutil.which(tool))
        graphical_auth = os.environ.get('XETAL_SETUP_GUI') == '1' and shutil.which('pkexec')
        if not (shutil.which('sudo') or shutil.which('su') or graphical_auth):
            problems.append('Administrator authentication is unavailable. Setup needs sudo or su, '
                            'or graphical Setup with a pkexec authentication agent.')
    return problems


def package_version_problems(output):
    versions={}
    for line in output.splitlines():
        fields=line.split()
        if len(fields)==2: versions[fields[0]]=fields[1]
    problems=[]
    for name,minimum in minimum_versions().items():
        value=versions.get(name,'')
        match=re.search(r'(\d+)\.(\d+)\.(\d+)',value.split(':')[-1])
        if not match or tuple(map(int,match.groups()))<minimum:
            problems.append(f'The configured repositories offer {name} {value or "(unknown)"}; '+
                            '.'.join(map(str,minimum))+' or newer is required.')
    return problems


def preflight():
    """Resolve packages without sudo, installation or refreshing host databases."""
    data=distribution()
    print('Checking distribution: '+data.get('PRETTY_NAME',data.get('ID','Linux'))+' ('+platform.machine()+')',flush=True)
    problems=platform_problems()
    if problems: raise RuntimeError('\n'.join(problems))
    if runtime_install.policy.fedora_host(data):
        import fedora_runtime
        fedora_runtime.preflight(PACKAGES['fedora'])
        return
    if runtime_install.policy.debian_host(data):
        import debian_runtime
        debian_runtime.preflight(PACKAGES['debian'])
        return
    if distro(data) != 'arch': return
    import arch_runtime
    arch_runtime.preflight(PACKAGES['arch'])


def prepare_repositories():
    """Foreground Setup prepares Debian sources/lists before its read-only preflight."""
    if runtime_install.policy.debian_host(distribution()):
        problems = platform_problems()
        if problems:
            raise RuntimeError('\n'.join(problems))
        import debian_runtime
        debian_runtime.refresh()


def prepare_account():
    """Finish Debian administrator setup after its sudo dependency is installed."""
    if runtime_install.policy.debian_host(distribution()):
        import debian_administrator
        debian_administrator.prepare()


def prepare_environment():
    """Expose installed tools to checks and their subsequent build processes."""
    os.environ['PATH'] = command_paths.extended_path(os.environ.get('PATH', os.defpath))


def repair_toolchain(yes=False):
    """Repair installed-but-incomplete compiler packages after normal setup."""
    problem = native_toolchain.problem()
    if not problem:
        return
    family = distro()
    commands = {'arch': ['pacman', '-S', 'gcc', 'gcc-libs', 'binutils'],
                'fedora': ['dnf', 'reinstall', 'gcc', 'gcc-c++', 'libstdc++-devel', 'binutils'],
                'debian': ['apt-get', 'install', '--reinstall', 'gcc', 'g++', 'binutils']}
    if family not in commands:
        raise RuntimeError('The C++ compiler is incomplete:\n'+problem)
    command = commands[family]
    if family == 'debian':
        # Reinstall the versioned backend too; g++ itself is a metapackage.
        packages = subprocess.run(['dpkg-query', '-W', '-f=${binary:Package} ${db:Status-Abbrev}\\n',
                                   'gcc-[0-9]*', 'g++-[0-9]*', 'libstdc++-[0-9]*-dev'],
                                  capture_output=True, text=True, timeout=15)
        names = [line.split()[0] for line in packages.stdout.splitlines()
                 if len(line.split()) == 2 and line.split()[1] == 'ii'
                 and re.fullmatch(r'[a-zA-Z0-9.+:-]+', line.split()[0])]
        command = ['apt-get', 'install', '--reinstall', 'gcc', 'g++', 'binutils', *names]
    print('Repairing the distribution C++ toolchain (including cc1plus).\n'+problem, flush=True)
    if not yes and input('Reinstall these compiler packages? [y/N] ').strip().lower() not in ('y','yes'):
        raise RuntimeError('Compiler repair cancelled. Desktop profile unchanged.')
    if yes:
        command.append('--noconfirm' if family == 'arch' else '-y')
    prefix = runtime_install.administrator()
    result = subprocess.run(prefix+command)
    runtime_install.check_administrator_result(prefix, result.returncode)
    result.check_returncode()
    problem = native_toolchain.problem()
    if problem:
        raise RuntimeError('The system C++ compiler still cannot compile and link a program:\n'+problem)


def konsole_part_available():
    try:
        from PyQt6.QtCore import QLibraryInfo
        return (Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))/'kf6/parts/konsolepart.so').is_file()
    except ImportError:
        return False


def kio_admin_available():
    try:
        from PyQt6.QtCore import QLibraryInfo
        return (Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))/'kf6/kio/admin.so').is_file()
    except ImportError:
        return False


def x11_runtime_problems():
    """Check the loader/ABI without opening a display or changing the session."""
    errors=[]
    for library in X11_LIBRARIES:
        try:CDLL(library)
        except OSError as error:
            errors.append('X11 compatibility library cannot load: '+library+' ('+str(error)+')')
    return errors


def software_catalog_problems():
    if distro()=='arch' and not any(Path('/usr/share/swcatalog/xml').glob('*.xml*')):
        return ['Software app catalog is missing: install archlinux-appstream-data.']
    return []


def vpn_runtime_problems():
    if distro() != 'arch' or not shutil.which('pacman'):
        return []
    result = subprocess.run(['pacman', '-Qq', *VPN_PACKAGES], capture_output=True, text=True, timeout=10)
    installed = set(result.stdout.splitlines())
    return ['Missing VPN editor support: '+package for package in VPN_PACKAGES if package not in installed]


def check(runtime=True):
    prepare_environment()
    errors=platform_problems(auto_packages=False)
    if runtime:
        message=runtime_install.policy.problem()
        if message:errors.append(message)
    if sys.version_info < (3,11): errors.append('Python 3.11 or newer is required.')
    errors += ['Missing command: '+command for command in COMMANDS
               if not shutil.which(command) and not (command == 'vncviewer' and shutil.which('xtigervncviewer'))]
    errors += x11_runtime_problems()
    torrents = Path(__file__).resolve().parents[1]/'config/hypr/torrents'
    if subprocess.run([sys.executable, '-c', 'from engine import lt; from libtorrent import session, parse_magnet_uri'],
                      cwd=torrents, capture_output=True).returncode:
        errors.append('Fusion Torrents needs the libtorrent Python bindings.')
    errors += software_catalog_problems()
    errors += vpn_runtime_problems()
    compiler_error = native_toolchain.problem()
    if compiler_error:
        errors.append('C++ compiler cannot compile/link (including cc1plus and C++ headers): '+compiler_error)
    if runtime_install.policy.fedora_host(distribution()) and not find_library('SDL3'):
        errors.append('QEMU needs the SDL3 runtime: install SDL3.')
    if runtime_install.policy.debian_host(distribution()) and not find_library('SDL3'):
        errors.append('QEMU needs the SDL3 runtime: install libsdl3-0 from the matching Debian bundle.')
    if not konsole_part_available():
        errors.append('Dolphin terminal component is missing: install Konsole (konsole-part on Fedora, konsole-kpart on Debian).')
    if not kio_admin_available():
        errors.append('Administrator file operations are unavailable: install kio-admin.')
    if not any(shutil.which(command) for command in ('deno','node','qjs')):
        errors.append('Install Deno, Node.js or QuickJS for YouTube downloads.')
    result=subprocess.run([sys.executable,'-c',
        "import psutil, cryptography; import PyQt6.QtWidgets, PyQt6.QtNetwork, PyQt6.QtDBus, PyQt6.QtSvg, PyQt6.QtQml; from PIL import Image; import gi; gi.require_version('Gtk','3.0'); gi.require_version('GtkLayerShell','0.1'); gi.require_version('Rsvg','2.0'); from gi.repository import Gio,Gtk,GtkLayerShell,Rsvg"],
        capture_output=True,text=True)
    if result.returncode:errors.append('Python GUI/image dependencies: '+result.stderr.strip().splitlines()[-1])
    if shutil.which('pkg-config'):
        for package in LIBRARIES:
            if subprocess.run(['pkg-config','--exists',package]).returncode:errors.append('Missing development library: '+package)
        for major in (5,6):
            package=f'Qt{major}Gui'
            version=subprocess.run(['pkg-config','--modversion',package],capture_output=True,text=True).stdout.strip()
            headers=subprocess.run(['pkg-config','--variable=includedir',package],capture_output=True,text=True).stdout.strip()
            if version and not (Path(headers)/f'QtGui/{version}/QtGui/qpa/qplatformtheme.h').is_file():
                errors.append(f'Qt {major} private development headers are missing.')
    for command,minimum in minimum_versions().items():
        if not shutil.which(command):continue
        result=subprocess.run([command,'--version'],capture_output=True,text=True,timeout=10)
        match=re.search(r'(?<!\d)(\d+)\.(\d+)\.(\d+)',result.stdout+result.stderr)
        if not match or tuple(map(int,match.groups())) < minimum:
            errors.append(f'{command} {".".join(map(str,minimum))}+ is required for the complete desktop (found {match[0] if match else "unknown"}).')
    if not any(Path(p).is_file() for p in ['/usr/lib/xdg-desktop-portal-hyprland','/usr/libexec/xdg-desktop-portal-hyprland']):
        errors.append('The Hyprland desktop portal backend is missing.')
    if not any(Path(p).is_file() for p in ['/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1',
        '/usr/libexec/polkit-gnome-authentication-agent-1','/usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1',
        '/usr/libexec/hyprpolkitagent']):
        errors.append('The graphical PolicyKit authentication agent is missing.')
    if not Path('/usr/share/icons/Papirus-Dark/index.theme').is_file():errors.append('Papirus icon theme is missing.')
    if shutil.which('fc-match'):
        for family in ('Noto Sans','DejaVu Sans','DejaVu Sans Mono'):
            result=subprocess.run(['fc-match','-f','%{family}',family],capture_output=True,text=True,timeout=10)
            if family not in result.stdout.split(','):errors.append('Missing font family: '+family)
    return errors


def install(yes=False):
    family=distro()
    if family not in PACKAGES:
        raise RuntimeError('No automatic package recipe for this distribution. Install the dependencies in docs/DEPENDENCIES.md, then use --skip-packages.')
    if family == 'arch':
        import arch_runtime
        return arch_runtime.ensure(yes, force=True)
    prefix=runtime_install.administrator()
    command={'fedora':['dnf','install'], 'debian':['apt-get','install']}[family]
    if yes:command+=['--noconfirm' if family=='arch' else '-y']
    command=prefix+command+PACKAGES[family]
    print('Package command: '+shlex.join(command),flush=True)
    if not yes and input('Install these desktop/build packages? [y/N] ').strip().lower() not in ('y','yes'):
        raise RuntimeError('Package installation cancelled. Your Hyprland configuration is unchanged.')
    result = subprocess.run(command)
    runtime_install.check_administrator_result(prefix, result.returncode)
    result.check_returncode()

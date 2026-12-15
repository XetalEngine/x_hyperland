# Hyper Fusion Control Panel

Native floating Qt/C++ panel, opened from Apps above Fusion Settings. See the [feature map and integration guide](../../../docs/CONTROL-PANEL.md).

**System Cleaner → Disk Visualizer** supports Ctrl-click and Shift-click
selection. Delete and Shift+Delete open the permanent-deletion confirmation
while the tree or map has focus. Batch removal validates every target, counts
selected descendants only once, and updates the existing tree rows and disk
map without collapsing folders or resetting scroll position. The helper keeps
its cached scan; loaded rows refresh by ID, including hard-link accounting.
Checks: `python3 -m unittest test_disk_scan` in this directory, plus
`-DBUILD_DISK_VISUALIZER_TESTS=ON` and `ctest -R '^disk_visualizer$'`.

**System Tweaks** uses searchable, theme-colored cards with inline choices,
current and saved values, **Save & apply**, and **Restore previous**. Each system
choice is persisted; settings that need a reboot say **Save for reboot**.
CPU choices come from the hardware, including energy preference where supported.
The page also exposes individual memory, networking and file-watcher limits.
Ordinary input dialogs keep their content size. Explicit large tool dialogs can
opt in with `xetalLargeToolWindow`; the legacy auto-connected Apply slots use
`Qt::UniqueConnection` to prevent duplicate prompts.

`system_tweaks_page.*` owns the native page. `system_tweaks.py` performs read-only
discovery and authenticated, allowlisted transactions; `tweaks_catalog.py` owns
the choices and explanations. CPU, THP and I/O policies use a root-owned copy of
`tweaks_runtime.py` and an enabled boot service. Other settings use sysctl,
systemd drop-ins, service enablement, fstab or pacman's existing configuration.
Saved selections live in `/etc/hyperfusion/system-tweaks.json`; private backups
live in `/var/lib/hyperfusion-system-tweaks`. Failed operations attempt rollback
and report any rollback errors. Restore refuses to overwrite files edited since
the backup. No system defaults change merely by opening or installing the page.

Validation: `python -m pytest config/hypr/control_panel/tests/test_system_tweaks.py`
from the repository root; native interaction checks use
`-DBUILD_SYSTEM_TWEAKS_TESTS=ON` and `ctest -R '^system_tweaks$'`.
Backend checks use a synthetic filesystem and service runner, including boot
replay, partial-write failures, restore failures and configuration conflicts.

**Network** consolidates the legacy pages into **Connections**, **Virtual
networks**, **Diagnostics**, **Firewall**, **Shared folders**, and **Network Monitor**. The everyday view groups adapters and nearby
Wi-Fi, with expandable saved profiles and compact address/DNS summaries.
Secondary actions live under **More**, and unavailable actions stay disabled.
Bridges and libvirt networks share one view; addresses, listening ports, traffic
counters and service troubleshooting share another. Firewall and Shared folders
are direct tabs, and their Control Panel shortcuts open those same pages.
The adapter and Wi-Fi cards match heights side by side, with bottom-aligned actions.

**Network Monitor → Live connections** captures IPv4 and IPv6 traffic on one adapter or all adapters.
Choose a short preview or full IP packets. **Refresh**, immediately before **Start capture**, sets the
live update interval from 100 to 5,000 ms and defaults to 500 ms. You can change it during capture.
The panel remembers your choice and continues collecting packets between updates.
Select a connection to inspect its received or sent bytes. Each row shows the offset, two groups of
eight hex bytes and the corresponding ASCII characters. Closing the panel stops capture. Direction follows the
TCP initiator when known and otherwise the first packet observed. **Application path**, immediately after
**Sent**, shows the executable files of the local socket owners. Hover to read long paths. Linux can miss
brief sockets, and forwarded packets can have no local owner. The monitor identifies IPv6 neighbor
discovery by its packet type. **Record log** includes observed process names, PIDs and executable paths.

Include and exclude filters search across columns. Right-click **Exclude this app** to add an exact
application name to the Exclude field. Remove that term or clear the field to show the app again.
**Columns** remembers your selection. The same menu offers **Ping this address** and
**Trace route to this address**. Results appear beside the packet bytes in a resizable pane.
**Route hops** shows each reply or timeout as it arrives. The columns show the hop number, IP address,
server name, fastest round-trip time and result. Hover over a time to see repeated replies at the same hop.
Names appear as reverse DNS lookups finish. **No DNS name** means the lookup yielded no hostname.
**Command output** shows the original lines from traceroute or tracepath. **Stop** keeps the results so far.
**Clear output** clears the hop table and transcript. A running diagnostic continues to show new results.
IPv6 link-local tests use the captured adapter.
**Look up IP owner** asks the public IP registry for the registered network and checks reverse DNS.
You can add these columns or create a hostname rule when a forward lookup confirms a reverse DNS name.

**Block rules → Install Firewall** sets up nftables and boot restoration through graphical administrator
authentication. Rules apply to IPv4 and IPv6 across adapters, including routed traffic and kernel-supported
bridge forwarding. Add an IP or hostname, select a direction, or block a peer directly from its live row.
Hostname rules refresh about once a minute using system DNS. Other sites sharing a resolved address can
also be blocked, and an application using different DNS answers may reach other addresses. **Save rules**
exports the list, **Load rules** merges it, and **Delete selected** removes rules. **Blocked connections**
shows actual drops from the system journal. Kernel log rate limits and journal retention apply.

`network_page.*` reuses the original backend widgets and action connections;
saved-profile UUIDs and adapter identities survive presentation changes and list
refreshes. It requests data only for the visible area. Wi-Fi background refreshes
use the cached scan list; **Scan** explicitly requests a new scan. Addressing
labels use the active NetworkManager profile's `ipv4.method`, and libvirt modes
come from the network XML forwarding definition. `network_status.h` holds those
display helpers. Native checks use `-DBUILD_NETWORK_PAGE_TESTS=ON` and
`ctest -R '^network_page$'`; test fixtures exercise the original button dispatch,
selection restoration, empty states and responsive layout without network changes.

**Shared folders → Help** opens the bundled illustrated Windows/Linux sharing
guide in the browser. **Share a Folder → My home** selects the signed-in user's
home; typed `~` and `~/…` are expanded, and `/home` is also permitted as a share
root. Authenticated, read-only defaults and Linux file permissions still apply.
The protection against mounting over `/home` is unchanged. Path regression tests
use `-DBUILD_NETWORK_SHARE_TESTS=ON` and `ctest -R '^network_share_paths$'`.

The Shared folders page refreshes its mounted shares and Samba status on entry
and through the main Refresh button. Samba status also refreshes every five
seconds while the page is visible, retaining the selected share. The Qt-invokable
refresh entry point supports the native Network page. `network_share_status.h`
reads bounded service/testparm results, applies inherited Samba defaults and
reports unreadable or invalid configurations without claiming zero shares.
`network_share_config.h` creates new server configurations with mode 0644 even
under a private umask. **Repair share visibility…** appears for an unreadable
existing `smb.conf`; its administrator action validates and backs up that file
before making it readable. Credential files and shared-directory permissions
are untouched, and merely opening the panel changes no system permissions.
`network_share_status_tests` exercises configuration parsing and the real probe
command with disposable service/configuration fixtures, plus configuration
creation, permission repair and validation failure in temporary directories.

Select a row under **Folders you are sharing (Samba)** and use **Delete Share…**
to remove its share definition. The confirmation identifies the share and folder;
Cancel is the default. The administrator action backs up `smb.conf`, removes the
share and reloads Samba. The folder and its files are kept, and the list refreshes
afterwards. The button is disabled when no share is selected.

System Overview's legacy language selector and restart callback are commented
out. Sensors & Power links to **System Tweaks → Performance** between the power
controls and Fan control. **Users & Groups** has a searchable account list and
separate profile, access and account-detail cards. **Change picture…** opens a
native gallery with search, collections and an animated preview. It includes
300 new pictures and the unchanged original GIF; it does not launch Fusion
Settings. The supplied sheets contain 298 pictures, with two matching additions
made using the built-in image generator.

The shared catalog is in `../account_avatars/assets/`; `icons.json` records image
hashes, `provenance.json` records the sheet crops, and `prompts.json` preserves the
two generation prompts. `tools/import_account_avatars.py` at the repository root
reproduces the crops. Both installer authoring trees use this same catalog.

The account-picture helper changes only picture files and the theme's avatar
field. It preserves the account's other theme choices and AccountsService
metadata. Changes to another account require normal administrator authentication;
home files are written with that account's access. Failed multi-file changes are
rolled back. Managed desktop pictures live in `theme/state/`, which is already
included by Fusion Settings → Default Settings export and restore.

Validation: `python3 -m unittest discover -s config/hypr/account_avatars` from
the repository root; native gallery/layout checks use
`-DBUILD_ACCOUNT_PAGE_TESTS=ON` and `ctest -R '^account_page$'` in the native build
directory. Tests use temporary accounts and files, without changing host users.

**Window Inspector** automatically uses Hyprland's window and layer inventory,
with `xetal-inspector-surfaces` adding popup menus and child surfaces after the
updated native adapter loads at login. Untitled/classless surfaces are included
by default. Geometry, owner, process path, workspace, monitor and raw properties
come from the compositor and local process information. Controls are limited to
ordinary managed windows; popup/layer/child-surface inspection is read-only.
See [backend coverage](backend/docs/WINDOW_ENUM.md) for details and checks.

**RDP** combines **Connect to a PC · RDP / VNC out** and **Share this desktop ·
RDP / VNC in**. Outgoing RDP remains the default and keeps native sessions,
saved PCs, system-wallet passwords, shared folders, clipboard, audio and its
hiding session toolbar. VNC connections use TigerVNC with separate credentials
and protocol options. Incoming sharing uses hypr-rdp or WayVNC, with a monitor
and address selector, certificate details, stable status polling and plain-text
logs. It starts disabled/local-only and ends at logout. See
[`rdp/README.md`](rdp/README.md) for options, dependencies and checks.

**Ventoy USB** creates and updates multiboot USB disks with the bundled, verified
Ventoy Linux engine. It works offline, protects active system disks, requires
confirmation of the exact USB before erasing it, and opens the data partition
in Fusion Files. See [`ventoy/README.md`](ventoy/README.md) for usage, source,
licenses and tests.

**Software** combines a cached app catalog, Installed Software and Package Repair.
**Browse** has a category tree, virtualized app cards and six featured banners:
Echo, Linux Studio, XMusic, Xetal Video Editor, Discord and Chrome. Pacman is the
default; remembered Yay/Paru checkboxes add the shared AUR search without duplicate
requests. Xetal app installs resolve published Linux artifacts on demand from
the host, verify them, then run `.run` setup or install Linux Studio’s tarball. **Installed** and **Repair** retain the existing reviewed transactions
and guarded actions. Existing `--section pacman`, `remove` and `repair` aliases
still work. See [the Software guide](../../../docs/CONTROL-PANEL.md#software-catalog).

Successful package-list refreshes use a compact green-check confirmation, with
command output under **Show details**. Failures keep their output visible and
offer **Retry**; only a successful process exit marks the lists initialized.

`software_catalog.py` reads only configured Pacman sync databases, installed
packages, desktop launchers and local AppStream XML/icons. It writes an atomic,
fingerprinted cache below `$XDG_CACHE_HOME/hyper-fusion/software`, emits cached
metadata before revalidation, and retains usable data when refresh fails. AUR is
an explicit, debounced search with bounded responses and a six-hour cache. Vendor
release resolution is read-only. `software_install.py` handles an explicit Install
action, verifies private download bytes, executes setup and reports completion.
`software_favorites.py` pins only visible launchers after successful installs;
Pacman/Yay/Paru and `.deb` transactions use the same completion hook. XMusic’s
pinned offline installer lives under `installer/packages/xmusic` and fresh setup
registers its supported audio formats. Download-only choices keep the existing
non-executing save flow.
`software/catalog.json` owns the category tree and curated picks. Branding reuses
the existing Startup project icons and .deb app icons. Arch setup includes
`archlinux-appstream-data` and `kimageformats` for catalog data and cached icons.

Build with `-DBUILD_SOFTWARE_PAGE_TESTS=ON`, then run
`ctest -R '^software_(page|catalog)$'`. Backend cache/provider checks:
`python -m unittest discover -s config/hypr/control_panel -p test_software_catalog.py`.
The Qt fixtures use isolated settings, fake metadata and a fake terminal;
installation checks never run Pacman or an AUR helper. An optional real-data,
read-only screenshot pass uses `FUSION_SOFTWARE_PREVIEW_ROOT`,
`FUSION_SOFTWARE_PREVIEW_DIR` and `FUSION_SOFTWARE_PREVIEW_THEME` (a bridge theme JSON).

**Yay & Paru** combines the two helpers in one package page. Automatic uses an
installed helper; the selector also lets you choose either explicitly. Search
runs asynchronously, can be cancelled, and keeps name/description and exact/contains
filters. Results show the repository, version, votes and installed marker. Package
changes are reviewed in the terminal. **Install Yay** and **Install Paru** are
visible at the top of the page. Yay has a **Recommended** badge and a highlighted
install button. Each card changes to an installed status when its helper is ready.
**Manage helpers** retains installing both together, reinstallation, removal and
the package-cache action; reinstalling a helper does
not uninstall it first. Existing `--section yay` and `--section paru` shortcuts
open the combined page. Native checks: `-DBUILD_AUR_PAGE_TESTS=ON`, then
`ctest -R '^aur_page$'`; test commands and terminals are disposable fixtures.

**Install .deb is available as an experimental compatibility tool.**
Choose a trusted Debian application in **Install .deb → Install or update from .deb**.
**Check dependencies only** reads the package and the existing pacman databases
without installing tools, downloading packages or changing the system.
Clicking **Install or update from .deb** prompts if **neither Yay nor Paru** is
installed. Accepting installs **both**, sequentially in one terminal, then
continues with the chosen `.deb` only after both helpers succeed. Declining or
cancelling the file picker starts nothing. Either existing helper is sufficient;
opening the page and checking dependencies never prompt to install helpers.

For an update, download the newer `.deb` from the same publisher and use the same
button. Conversion and validation run again, then `pacman -U` upgrades the matching
installed package and tracks the new files. A same-version file is a reinstall;
pacman displays its transaction before confirmation. Matching is by the converted
package name, so changing edition, vendor, or packaging source is not necessarily
an upgrade. Dependencies and file conflicts remain checked. This page does not
poll vendors or automatically download application updates; registration with
pacman alone does not provide an update feed. App-owned data/settings in the home
directory are outside the converted system payload.

The page has a theme-aware **Experimental** banner and a responsive app grid
below the installation buttons. `deb_apps.json` is the compatibility catalog:
**Google Chrome** is reported working on **November 7, 2026**, and **Discord
1.0.168** and **Visual Studio Code 1.145.2** on **November 8, 2026**.
Clicking an app opens its official download page; it does not download or install a package.
Test dates describe a reported result, not support for all future versions.
Keep new entries untested until an installation and launch have been checked;
record a `tested_on` ISO date (`YYYY-MM-DD`) and explain the result in `note`.
Use `status: "launch_tested"` for an automated installation, GUI startup and
removal check after reviewing the captured screenshot. This displays **Launch
tested**, separately from human-reported **Tested working** results. It does not
claim account, application-feature, GPU or Wayland compatibility. Obsidian
1.15.0, Bitwarden 2026.9.1, Insomnia 13.4.0, Signal 8.34.0, Sublime Text
4215, Opera 139.0.6053.38, 1Password 8.12.44 and AnyDesk 8.1.0 passed this
check on November 8, 2026. The reusable isolated runner is documented in
[`tests/deb_lab/README.md`](../../../tests/deb_lab/README.md).
The bundled Papirus icons are fallbacks for fresh installations.

**Send feedback** opens a local form for the app name, optional version, original
`.deb` download URL, result and error/test details. Copying requires a name, an
HTTP(S) URL and details. **Copy & open Echo/Discord** copies the report and opens
chat in the browser; the user pastes and sends it. Nothing is uploaded, sent or
saved automatically. The report adds only the OS name, architecture and date;
it does not collect logs, usernames or hardware identifiers. Echo's existing
contact is `xetal`, and the confirmed Discord username is also `xetal`. The form
shows add-friend instructions for both. Discord opens its Friends/direct-message
area, since a username alone does not supply a numeric profile URL. Contact
destinations and instructions live in the catalog's `feedback` section.

`deb_page.*` owns the compact presentation and forwards the original install and
check-only actions. `deb_prerequisites.h` handles the click-time helper prompt and
literal terminal arguments. Native interaction checks are available with
`-DBUILD_DEB_PAGE_TESTS=ON` and `ctest -R '^deb_page$'`. They intercept browser
opens and use temporary state; they do not install packages or send reports.

Helper management lives on **Yay & Paru**, leaving more room for the `.deb` app
catalog. Both pages use `aur_helper_install.py`. When bootstrapping without
another helper, build tools are prepared with `pacman -Syu`, AUR build
files are shown for review, and `makepkg -si` runs as the desktop user. Passwords
are entered into sudo in the terminal, never embedded in a shell command.

`deb_dependencies.py` reads `Depends` and `Pre-Depends` from the original control
archive. Explicit ABI-aware mappings translate common desktop libraries to Arch
packages. Exact names already available in Arch also work. It chooses one usable
member of each `A | B` group, preferring a sufficiently recent installed member,
then an official repository package. If neither satisfies it, exact mapped names
are checked using the AUR metadata API. An installed Yay or Paru builds those
dependencies after the application's converted payload and metadata pass checks.
Its normal build review remains enabled. Pacman verifies the resulting installed
versions before the application transaction. A declined build cannot count as
success. AUR network failures are reported separately from missing packages.
It compares upstream minimum versions, keeping Arch's epoch separate from
Debian's epoch and packaging revision. For example, `libnspr4 (>= 2:4.9-2~)` becomes
`nspr>=4.9`, not `nspr4.9-2~`. Pre-release minimums conservatively require the
upstream final release. Debian-specific revision requirements cannot be proved
on Arch. Exact/upper/strict bounds, unknown ABI names, unavailable packages and
foreign architectures stop with a list of unresolved requirements. Required
dependencies are never silently dropped or installed with `--nodeps`. Unknown
dependencies are not guessed, downloaded from Debian, or built from arbitrary AUR
search matches; extending support requires an explicit mapping or recipe.

GCC runtime mappings follow Arch's [split runtime packages](https://archlinux.org/todo/gcc-libs-deprecation/):

| Debian dependency | Arch package | Shared library ABI |
| --- | --- | --- |
| `libatomic1` | `libatomic` | `libatomic.so.1` |
| `libgcc-s1` | `libgcc` | `libgcc_s.so.1` |
| `libstdc++6` | `libstdc++` | `libstdc++.so.6` |
| `libgomp1` | `libgomp` | `libgomp.so.1` |
| `libquadmath0` | `libquadmath` | `libquadmath.so.0` |
| `libgfortran5` | `libgfortran` | `libgfortran.so.5` |

These shared mappings apply to every `.deb`, including Discord 1.0.168's
`libatomic1` requirement. The [Debian file list](https://packages.debian.org/trixie/amd64/libatomic1/filelist)
and [Arch file list](https://archlinux.org/packages/core/x86_64/libatomic/files/)
identify the same library ABI. Version minimums remain enforced, and unsupported
ABI generations still stop resolution. For future mappings, verify the actual
library and package ownership in both distributions and add a dependency fixture
with missing/insufficient-version cases. The Discord fixture checks dependency
resolution only; installation and launch reports are recorded separately in the catalog.

Visual Studio Code 1.145.2's `libxkbfile1 (>= 1:1.1.0)` requirement maps to
`libxkbfile>=1.1.0`. Arch's [libxkbfile package](https://archlinux.org/packages/extra/x86_64/libxkbfile/files/)
provides `libxkbfile.so.1`. This mapping also applies to other `.deb` apps, with
the same minimum-version checks. Its regression fixture covers Microsoft's full
dependency list, and missing, outdated or unsupported library ABIs still stop
resolution. Passing the dependency check does not mark VS Code tested working.

Spotify's dependency preflight also exposed two shared mappings:
`libxshmfence1` → `libxshmfence` and `libayatana-appindicator3-1` →
`libayatana-appindicator`. The [Debian Xshmfence files](https://packages.debian.org/trixie/amd64/libxshmfence1/filelist)
and [Arch Xshmfence files](https://archlinux.org/packages/extra/x86_64/libxshmfence/files/)
identify `libxshmfence.so.1`; the [Debian Ayatana files](https://packages.debian.org/trixie/amd64/libayatana-appindicator3-1/filelist)
and [Arch Ayatana files](https://archlinux.org/packages/extra/x86_64/libayatana-appindicator/files/)
identify `libayatana-appindicator3.so.1`. Minimum versions still apply. GTK 2,
other ABI generations and the old `libappindicator3-1` name are not substituted
with the GTK 3 Ayatana library. The Spotify metadata fixture checks that these
requirements resolve through official Arch packages without an AUR lookup.

The helper prepares missing conversion tools (including `pactree` from
`pacman-contrib`) and repairs incomplete debtap/pkgfile databases before converting.
It verifies database contents even when `debtap -u` claims success, and installs
only after successful conversion. The checked dependencies replace Debtap's
guesses in a temporary script **before** `.MTREE` is generated. The installed
Debtap script is unchanged, and an unknown script layout is rejected. Conversion
uses `-Q` because dependency metadata is supplied automatically. Additional native
library dependencies identified by namcap are retained; a failed scanner stops
conversion instead of being hidden by its output-filtering pipeline. The resulting
package must contain exactly the reviewed and scanned requirements, and `pacman -Up` must
resolve the complete transaction before privileged installation is offered.
Pacman then fetches missing native dependencies through its normal `-U`
transaction. Dependency, update, conversion and pacman
failures stop the operation with the failed command visible in the terminal.
Package installation keeps pacman's normal confirmation and authentication.
Before installing, the helper checks that conversion preserved the original
application executables, `/opt` files and Apps launchers, allowing debtap's
normal Arch executable-directory moves. After the pacman transaction, it checks
the installed package name/version, runs `pacman -Qk` and verifies application
files and launcher paths exist. The final installation success message appears
only after these checks pass; debtap's earlier "Package successfully created!"
message marks conversion. These checks do not launch the application or prove
that all of its runtime features or Debian maintainer scripts are compatible
with Arch. Missing or empty repository indexes, which can occur after an offline
installation, are detected before package availability is assessed. The normal
install action offers `sudo pacman -Syu` with pacman's usual transaction review,
then repeats the dependency check. Check-only and convert-only modes report the
missing indexes without updating the system. A standalone `-Sy` followed by new
packages is avoided because Arch does not support partial upgrades. A stale
repository cache or unavailable mirror remains a visible package-manager error.

Conversion uses a child-local `022` umask for generated directories and tells GNU
tar to preserve the source archive's modes. This keeps public executables usable,
private files private, and setuid helpers intact. The desktop's umask and the
private temporary parent are unchanged. A libarchive metadata pass compares
source and converted permissions, including parent directories, before installation.

`deb_recipes.py` supplies an explicit **Google Chrome Stable** adaptation. It
packages the browser icons under `usr/share/icons/hicolor`, keeps the browser,
launcher and original logos, and removes only Google's two Debian cron-updater
paths. Native pacman hooks replace Debian setup scripts; consequently Chrome's
packaging-only `dpkg` prerequisite is not installed. This follows the layout in
the [maintained Chrome Arch recipe](https://aur.archlinux.org/cgit/aur.git/tree/PKGBUILD?h=google-chrome).
Debtap corrupts the vendor script's heredocs and conditionals, so its generated
script is not used for Chrome. Other converted install scripts must pass
`bash -n` before packaging; unsupported scripts stop for a dedicated recipe.
Syntax checking does not execute the script or prove its runtime behavior.
Chrome's replacement hook also repairs root-owned `0700` directories left by the
previous converter, but only when that exact directory is a public `0755`
directory in the checked Chrome payload. It never recursively changes modes,
follows symlinks or changes ownership. Reinstalling replaces damaged file modes;
the hook handles directories that pacman otherwise retains. Verification still
runs as the desktop user, so inaccessible application files remain an error.

The **VS Code Stable** (`code`) recipe checks Microsoft's product identity and
the reviewed application layout before replacing Debtap's broken `.INSTALL`.
The `/usr/bin/code` symlink and hicolor icon become package-owned files. Native
desktop/icon/MIME hooks handle installation, upgrades and removal; their packages
are explicit dependencies. The editor, CLI, desktop entries, workspace MIME
definition, sandbox permissions and remaining payload are retained. File-loss
checks include `/usr/share/code`, where this app stores its executable/runtime.
APT repository/key setup, Debian editor alternatives and debconf prompts are
replaced by that native integration. The optional shared `/usr/bin/copilot`
command is left unclaimed; Microsoft's shim remains under
`/usr/share/code/bin/copilot-shim/copilot`. Existing editor preferences are kept.
Other apps' broken scripts still stop; this is a named recipe, not a syntax-check
bypass. A package layout or product identity change requires another review.

Three more named recipes replace the vendors' Debian setup scripts with native
package integration. All added launchers, icons, policies and units belong to the
converted pacman package; dependency, conflict and file ownership checks remain
enabled. The original binaries stay unchanged.

- **Opera Stable** keeps its vendor launcher and private library directory.
  Only the reviewed `apt-transport-https` and `debconf` setup groups are removed;
  unknown alternatives and architecture constraints still stop for review. Qt 5
  requirements resolve to `qt5-base`. Its specific `opera_sandbox` receives the
  vendor-required root/setuid mode, checked before packaging and after install.
  The recipe does not change the default browser or configure an APT repository.
- **1Password** packages its launchers, Polkit policy, browser defaults and a
  small native setup helper. On install/upgrade, that helper creates the vendor's
  protected `onepassword` and `onepassword-mcp` groups, sets the helper permissions
  and fills the policy with users from the target system. It never adds users to
  those groups. `/etc/1password/custom_allowed_browsers` is a pacman backup file.
  The Chromium sandbox retains the vendor-required root/setuid mode. A separate
  post-install check rejects incomplete group, permission or policy setup even
  if pacman returned success. APT/debsig configuration is not executed.
- **AnyDesk** installs its unit in `/usr/lib/systemd/system` as a package-owned
  file. Its native `libevdev` dependency supplies `libevdev.so.2`, required by
  the 8.1.0 ELF binary but omitted from its Debian control file. Unattended
  access is opt-in; installation prints the service command
  without enabling it. Upgrades refresh an already-running service and removal
  stops it. GUI startup testing does not certify remote connections.

These adaptations were reviewed against the vendor `.deb` contents and native
packaging: [Opera's archived Arch recipe](https://gitlab.archlinux.org/archlinux/packaging/packages/opera),
[1Password](https://aur.archlinux.org/cgit/aur.git/tree/PKGBUILD?h=1password), and
[AnyDesk](https://aur.archlinux.org/cgit/aur.git/tree/PKGBUILD?h=anydesk-bin).
The exact vendor versions, archive hashes and recipe snapshots are retained in
the lab reports. Changed layouts, unexpected symlinks and invalid scripts fail
before installation. Permission exceptions are restricted to the two named
sandbox files, specifically `0755` → `4755`; other original permissions remain
subject to the existing preservation check.

Shared mappings also cover `libxcb-shape0`, `libxcb-shm0`, `libxcb-xfixes0`
(`libxcb`), `libqt5core5a`, `libqt5gui5`, `libqt5widgets5` (`qt5-base`), the legacy
`libgcc1` name (`libgcc`), and `gnupg2` (`gnupg`). These match the components in
the Debian and Arch file lists and keep minimum version checks. They do not
guess other ABI generations or substitute Qt 5 for Qt 6/GLES packages.

Command-line checks (run as the desktop user):

```sh
python3 deb_install.py --check /path/to/application.deb
python3 deb_install.py --convert-only /path/to/output /path/to/application.deb
python3 -m unittest discover -s . -p 'test_deb*.py'
python3 -m unittest discover -s . -p 'test_aur_helper_install.py'
```

`--convert-only` prepares any missing conversion tools and saves a checked Arch
package without installing the application. It refuses to overwrite an existing
output. Tests include Chrome's failing version/alternative requirements, archive
inspection, metadata insertion before hashing, dependency dry runs, cancellations,
skipped pacman transactions and missing installed files.

Debtap 3.6.3's numbered-cache check rejects current pkgfile databases. For that
known check, conversion uses a temporary copy that asks `pkgfile -l pacman`
whether the database is usable. Older numbered caches remain supported, missing
or corrupt databases still stop conversion, and the installed debtap script is
unchanged. See the [upstream cache check](https://github.com/helixarch/debtap/blob/3.6.3/debtap)
and [pkgfile's cache naming](https://github.com/falconindy/pkgfile/blob/master/src/repo.cc).

System ISO rechecks missing tools when an individual-install or Install All
terminal closes, including after a cancelled or failed install. It removes only
dependencies that are now present, without requiring the page or panel to reopen.

The header has built-in minimize, maximize/restore and close buttons on the home
screen and every tool page. Minimize sends Qt's native minimize request, keeping
the panel available through Fusion's Minimize effect; it no longer merely hides
the window. The middle button tracks changes from keyboard shortcuts as well as
clicks. Double-clicking empty header space also maximizes/restores. Close still
honors the application's running-job and unsaved-work checks.

`../theme/window_chrome.hpp` supplies the same native controls to Fusion Files.
The Python counterpart supplies Fusion Settings, Theme, KVM Settings, Images,
Media, Desktop Updates and Projects. These buttons belong to the app's layout
and send ordinary Qt window requests. Calculator already has a native set;
launch menus, overlays and confirmation dialogs retain their contextual controls.
`tests/check-window-buttons.py PLUGIN OUTPUT_DIR --builtin-only` exercises real
clicks on Files, Control Panel, Settings, Theme and KVM in a private compositor,
including repeated maximize/restore and minimize without closing the process.

- `backend/`: complete CachyOsTools source/resources at the revision in `UPSTREAM.json`, with desktop integration changes. The original checkout remains independent.
- `native.*`, `main.cpp`, `tools.json`: icon navigation, responsive layout and shared appearance.
- `bridge.py`, `shell_adapter.h`, `aliases.py`: shell settings and the existing Apps shortcut editor.
- `startup.py`, `terminal.py`: Hyprland startup applications/environment and Kitty integration.
- `disk_visualizer.*`, `disk_layout.h`: lazy disk tree, breadcrumbs and squarified treemap in System Cleaner.
- `disk_scan.py`: pipe-owned sudo metadata scanner, disposable SQLite index and ID-based deletion; `test_disk_scan.py` exercises isolated fixtures.
- `ram_cleaner.*`: manual file/metadata cache reclamation, live memory readings and observed before/after results. The Python helper authenticates only on cleanup; it never closes apps, deletes files or changes swap.
- `default_apps.*`: themed app cards, an installed-app chooser, and searchable file types/links. The helper saves standard account-level MIME associations, keeps isolated profile fallbacks consistent, preserves unrelated preferences and supports Undo. Super+E and desktop folder actions use `scripts/file-manager.sh` to follow the chosen file manager. Inventory and previews are read-only.
- `runtime_log_guard.*`: System Tweaks → Hyprland controls for the default-enabled, session-owned `scripts/runtime-log-guard.py`. Oversized Hyprland and Hyper Fusion logs are cleared in place every minute. An independent **Disable session logs to file** checkbox applies on the next login through `scripts/session_logging.py`; existing logs are retained and helper output goes to `/dev/null`. Both choices are preserved under `control_panel/state`.
- `grub_editor.*`, `grub_appearance.*`: native boot-entry editor and Appearance tab, read-only automatic bootloader detection, design previews and a pipe-owned authenticated helper. Nine Fusion designs, bundled/custom pictures, menu placement, text and colors can be mixed before an explicit apply. Picture/Menu/Colors tabs fit beside the preview without nested scrolling. Private GRUB menus can be loaded with administrator authentication directly from Appearance, preserving the current draft. Before Apply, a recovery review creates backups, lists exact paths and new files, and offers copy/save instructions for Linux or a live USB. Confirmation uses that reviewed backup once and refuses stale or damaged backups. Validated changes preserve boot entries; appearance has its own restore/undo history. See the [GRUB Boot Editor guide](../../../docs/GRUB-BOOT-EDITOR.md). Python fixtures, native Qt tests and disposable UEFI/BIOS boot checks accompany it.
- `backend/iso/`: original ISO builder and installer payloads, embedded in the executable.
- `backend/drive_tree.*`: expandable disks and partitions with a compact minimum-size filter; refresh preserves expansion and selection. Device actions use stored paths and types, including mounted descendants hidden by the filter.
- `window_sizing.h`: 1650 × 910 starting size for tool windows, bounded to the screen; small confirmation prompts retain their content size.
- `build.py`: local native build. `.build/` and `state/` are not committed.
- `test_adapters.py`: isolated adapter, coverage and ISO-resource checks.

License: GPLv3; see `LICENSE`. Original source attribution and documentation are retained.

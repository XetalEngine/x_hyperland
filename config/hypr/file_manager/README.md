# Fusion Files

## Quick Access drag position

Drag a Quick access folder to lift its icon and label. Neighboring folders slide
aside as you cross them. An accent line marks the drop position, including the
first and last slots. Release to save the order or press Escape to return the
folders to their original positions. With reduced motion, the preview changes
position immediately. Dropping files onto a sidebar folder transfers them there.

## Icon labels

Open **Configure Fusion Files → Icon labels** to set the character limit,
maximum lines before selection, and wrap width for folder and desktop icons.
The two folder previews show the same editable name before and after selection.
Selecting an icon reveals its entire name. **Always show full names** also
does this before selection. The desktop and Files share the `iconLabels` group
in `file_manager/state/settings.ini`.

Normal Files launches use the installed executable's device and inode to find
its prepared process. Replacing the executable gives new windows their updated
code immediately. Older windows can finish their transfers and close normally.
`tests/check-ram-cache.py` exercises this handoff in a disposable login.

## Network discovery

**Network** scans for nearby Windows, Linux/Samba and NAS computers and shows
them directly under **Computers & shared folders**. Results appear as they
arrive, without first opening Shared Folders (SMB). **Scan again**, the toolbar's
Refresh button, or clicking Network again starts a new scan; **Stop scan**
cancels it. **Connect to computer…** accepts a name/IP URL when a server is
reachable but does not advertise itself. Bluetooth, Apple, MTP, KDE Connect,
SMB workgroups and the full SMB browser remain under **Other connections**.
Connection shortcuts wrap to fit the space beside the Details pane. Both
sections scroll together when their rows exceed the height of the Network page.

Network uses the same Explorer layouts as **This PC**, with collapsible
sections and flat icon tiles. ME centers small icons above their captions
and adds an information panel. 7 and 10 use compact tiles, and 11 uses
more spacious tiles. Original-color layouts have a white browsing surface.
The D variants follow Fusion Files' colors and background.
The header wraps on narrow windows. Network's choice is saved separately at
`network/viewMode`, initially following the selected Windows-style This PC
view. Section expansion is remembered per Network style.
**Help** is an icon in Other connections. Double-click it or press Enter to open
the illustrated offline sharing guide without leaving the Network page.

**Configure Fusion Files → Network** controls the Network view buttons and
each tile in **Other connections**. By default, the view selector shows
**MED, 7D, 10D and 11D**. Enable **ME, 7, 10 or 11** to show the original-color
buttons, or use **Show view buttons in Network** to hide the selector.
All seven connection tiles start enabled. Save applies your choices across
open Files windows and remembers them for future sessions. You can hide a
button while continuing to use its layout. The **My Google Drive** checkbox
controls both its tile and its sidebar shortcut. Hiding them keeps you signed in.

When you open a file on a network share, Fusion Files downloads files larger
than **10 MB** before opening them. Apps that require a local filename, including
Fusion Viewer and Fusion Archives, also get a local copy of smaller remote files.
If the share omits the file size, Files downloads it first. The Fusion transfer
dialog shows progress and lets you cancel. The app receives the completed copy.

Under **Configure Fusion Files → Network → Opening network files**, choose
a download folder such as **Downloads** to keep these copies, or use the default
private folder inside the system temporary directory. You can change the size
threshold or select **All files**. Existing files in a chosen folder keep their
names, and new copies get a numbered suffix if needed. Edits to a downloaded
copy stay on this computer.

Discovered computers are saved in `state/network-computers.json`. They remain
in the upper list and as computer-icon children of the sidebar's **Network**
section, which starts expanded and remembers later collapse choices. Green
indicates online; a red badge/tint and **Offline** label indicate that the file
sharing service did not answer the latest connection check. **Forget computer**
removes an entry through either context menu. Availability is checked on scans,
when a window opens, and every 45 seconds while a Files window is visible.
Checks are bounded asynchronous TCP connections to the saved SMB endpoint,
without sending credentials or opening shares. A missed discovery reply alone
does not remove a computer or mark it offline.

The atomic, owner-only state file contains names, canonical SMB root URLs,
last-discovered times and an optional last NetBIOS IPv4 address, without
passwords, transient WSD aliases or persisted online status. Changes merge
across processes; tabs and windows share updates.

**Saved Credentials** opens the configured KWallet network password folder and
lists only file-sharing logins (SMB, SFTP/FTP, WebDAV and related network file
protocols). The UI contains location/username metadata, never password values.
**Forget selected** re-reads and removes that username's login/password pair,
compacts the remaining KIO map entries and preserves other usernames. It also
calls KPasswdServer's `removeAuthInfo` for the host and applicable SMB aliases.
**Forget session login…** clears temporary logins for an entered/saved computer
even without a wallet entry. Errors stay visible, and an already-established
connection can remain signed in until Files is restarted. Network wallet
entries may be shared with other KDE file applications.
The backend follows [KIO's password-map and cache format](https://invent.kde.org/frameworks/kio/-/blob/master/src/kpasswdserver/kpasswdserver.cpp)
and uses the [KWallet API](https://api.kde.org/kwallet-wallet.html).

Help uses an asynchronous `xdg-open` process with the complete encoded URI and
section, reports missing files/launch failures, and discards stale workspace
and activation tokens inherited by a cached application. Both Files and Control
Panel use `network_help/guide.h`.

Discovery combines the installed KIO SMB worker's WS-Discovery, DNS-SD and Samba
browsing with the local NetBIOS scan used by Control Panel. A bounded asynchronous
`nmblookup -S '*'` finds older NAS/file servers that KIO's root listing can miss.
Only active file-server names are accepted; workgroups and non-server names are
excluded. Names deduplicate with KIO's host aliases. The returned IPv4 address
supports online checks when a NetBIOS name does not resolve through DNS; a failed
address check retries the stable name to handle address changes. Browsing and
sidebar entries use the discovered address when available, so a server with the
same hostname as this computer does not open the local loopback address. Saved
identity remains hostname-based and another scan updates changed addresses.
Session-login removal offers both the address and hostname. The helper has a six-second limit, cancellation discards stale
results, and the combined scan has a 30-second limit. A missing helper does not
block KIO discovery. The installer includes its package on each supported distro.
[NetBIOS name queries](https://www.samba.org/samba/docs/current/man-html/nmblookup.1.html)
do not change SMB authentication or protocol settings.
Windows needs network discovery enabled on
its private network. Linux/NAS servers must advertise their SMB service; DNS-SD
also requires an active Avahi service on the client. A direct `smb://host/share`
connection can work without discovery. No credentials are requested while
scanning; opening a protected computer/share uses the existing authentication
flow. Discovery doesn't change the server's access permissions or enable guest
access. Scans stop when leaving/hiding the page; revisiting it scans again.

Host aliases from multiple discovery methods are deduplicated while retaining
their resolvable URL. Filters and selection survive Back/Forward. Network
shortcuts open inside the same tab; middle-click and the context menu open a
new tab. Worker redirects replace the current history visit, preventing Back
from looping through an alias to the same destination. Stale redirects from
cancelled listings cannot move the current tab.

`network-tests` covers discovery entries, duplicates, filtering, cancellation,
keyboard/middle-click activation, all connection destinations, navigation and
selection restoration, sidebar persistence, all eight layouts, independent style
preferences, section expansion, Help activation and scrolling at different window sizes with an
injected scanner. `network-computers-tests` covers persistence, merged updates,
offline/reconnect transitions, invalid state preservation, alias handling and
real loopback reachability without sending application data. The opt-in `liveDiscovery`
case uses the actual installed workers without opening shares or authenticating.
`netbios-discovery-tests` covers NAS node-status replies, filtering, deduplication,
literal process arguments, timeouts, cancellation/restart, and unavailable helpers.
Saved-computer tests cover address persistence, alias merging and address/name
fallback with loopback sockets that receive no application data.

Desktop **Properties** and the `FileManager1.ShowItemProperties` action open
the same native property tabs as Files, with Files' selected theme, colors,
icons and live appearance updates. Their `--properties` process loads the
theme before showing the dialog and uses `xetal-file-properties` for its
floating, content-sized window with the normal title bar and resizing. It does
not inherit browser geometry; explicit workspace layout overrides still apply.
The tabs fit their labels when KDE adds metadata pages such as **Details**.
Both entry points keep the full page names accessible without tab scroll arrows.
On exceptionally narrow displays, the dialog lists the pages vertically.
Folder, file, desktop entry and multiple-item properties retain their native editing actions.

A single local folder also has a **Share** tab, both in Files and from a desktop
folder icon. It shows the selected path and walks through **Enable Server**,
**Set Samba Password…** and **Share a Folder…**. **Open Network Shares** goes
directly to Control Panel → Network → Shared folders. Opening this tab does not
change sharing settings. Remote URLs, mounted network folders, regular files
and multiple-item selections do not show it.

## My Google Drive

Open **Network → Other connections → My Google Drive**. If you already have a Desktop app JSON, choose **Import JSON…** just above the credential fields, then **Connect**. The JSON is read locally. The optional project ID makes the Google Cloud links open that client’s project. For a new client, the **Illustrated setup guide…** button opens the bundled walkthrough. [Google Drive setup with screenshots](../network_help/google-drive.html)

1. Choose **Open Google Drive API…**, select or create a project, and enable the **Google Drive API**. Keep this project selected throughout setup.
2. Choose **Open Google Auth Platform…**. Click **Get started**, enter the app name and support email, choose **External**, enter a contact email, then review and finish the setup. If Branding already shows your app details, continue.
3. Choose **Add my test account…**. Under **Audience → Test users → + Add users**, enter the Google account email you will use for Drive and click **Save**. Confirm that the email appears in the list. [Google consent setup](https://developers.google.com/workspace/guides/configure-oauth-consent).
4. Under **Data Access → Add or remove scopes → Manually add scopes**, paste `https://www.googleapis.com/auth/drive` (the dialog has a copy button). Click **Add to table → Update**, then **Save** on Data Access. Under **Clients → Create client**, choose **Desktop app**, enter a name and click **Create**. **Download JSON before clicking OK** and keep it private. Import that file in Fusion Files, then **Connect** with the account from step 3 and approve Drive access. [Google client secret handling](https://support.google.com/cloud/answer/15549257).

Each detailed step links to its pictures in the bundled guide. The guide uses example account details and hidden credentials, and pictures enlarge in place. The setup opens centered with steps 1–3 on the left and a wider step 4 on the right. Its height follows the themed content, keeping the footer close to the last step. It fits the monitor, using spare width before adding scrolling. Narrow windows stack the steps; **Connect / Cancel** remain visible. **Already have your JSON? Import it…** skips directly to importing; manual credentials and the optional **App name** remain available. If Google blocks sign-in because only approved testers can access the app, save that account in **Test users**, cancel the waiting sign-in and connect again.

Changing your Google password does not require a new Drive-only OAuth client. If access expires, reconnect with the same JSON. External apps in **Testing** receive Drive refresh tokens that expire after seven days. If a client secret was lost or exposed, add a replacement in **Clients** and save its new JSON. Disable an exposed secret after switching. [Google token expiration](https://developers.google.com/identity/protocols/oauth2#expiration) · [Managing OAuth clients](https://support.google.com/cloud/answer/15549257).

Once you sign in, **My Google Drive** also appears under **Network** in the sidebar. The shortcut and the tile show your Google profile picture when available. Click the sidebar shortcut to open Drive or right-click it and choose **Open in new tab**. You can copy, paste or drag files between Drive and your other folders.

To upload, paste or drop a file in a Drive folder you can edit. Files stages it in a private disk cache and rclone uploads it in the background, retrying interrupted uploads. The top bar shows the filename, bytes sent, percentage and transfer speed. It reaches 100% when the mount confirms delivery. Leave enough local space for the files being sent. If a copy failed on an older installation, cancel that copy, close any open Drive files, click **My Google Drive** again and retry. This reconnects the existing account with write caching.

During your desktop session, uploads and downloads continue when you change folders or close the last Files window. Reopen Files in any folder to see the current upload progress. Choose **Upload status** on the bar or from the **My Google Drive** context menu for per-file progress. Closing that dialog leaves the transfers running. [Screenshots of the upload bar and queue](../../../docs/GALLERY.md#network-and-drive-uploads)

Choose **Cancel transfer** on the progress bar to stop the displayed upload. When several files are queued, **Upload status** also has a **Cancel** button beside each file. Fusion keeps a local copy in **Downloads → Canceled Google Drive uploads**. Choose **Open folder** after cancellation to find it. Canceling a replacement keeps the previous version on Drive.

To share one Drive file or folder, right-click it and choose **Share → Anyone with the link → Generate link**, then **Copy link**. The link grants viewer access. Choose **Share → Private** to turn general link access off. People, groups and organizations with separate permissions keep their access. For inherited access, change sharing on the parent folder. Uploads and sharing use the same Drive permission from setup. [Google Drive sharing](https://developers.google.com/workspace/drive/api/guides/manage-sharing)

To disconnect, finish transfers, close open Drive files and choose **Log out** from the sidebar shortcut or the Network tile. This unmounts Drive, removes the sidebar shortcut and forgets this connection’s OAuth credentials and local app details. Your files stay on Google Drive. Both menus also offer **Open Drive on the web**.

Fusion Files uses rclone and FUSE 3. If either is missing, the setup offers to install Drive support. Each Linux account has its own private mount. After successful sign-in, the client credentials and OAuth tokens are stored in an encrypted rclone configuration. The desktop keyring holds the encryption key. If the keyring is unavailable, the sign-in lasts for the desktop session.

### Optional registration for a distribution

A distributor can supply a desktop OAuth client JSON at `/etc/hyperfusion/google-drive-client.json` or in the staged profile at `config/hypr/file_manager/google-drive-client.json`. Supply it from release storage. With that configuration the tile offers browser sign-in directly. Signed-out users can still right-click **Use my own Google app…**. Google has verification requirements for distributing an app with the restricted Drive scope, and organizations can set their own access policies. [Restricted scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification).

## Folder views and navigation memory

Back/Forward restore selection, the current file, the folder filter and scroll
position after the directory listing completes. Late results from an older
navigation cannot restore the wrong visit; missing files are ignored and an
explicit reveal selection wins. This PC remembers its selected volume and scroll.
**Ctrl+Shift+T** restores a closed tab and its Back/Forward history. The most
recent 20 closed tabs stay in memory until that window closes.

View mode, sorting, detail columns, hidden files, thumbnails and preview
visibility/width are saved per folder in `state/settings.ini`. Existing global
settings provide defaults for new folders. Folder keys hash normalized URLs
with passwords removed; navigation and selection history stay in memory.
Pickers use a separate folder-view scope per application and operation.

The compact toolbar contains the address and folder filter. Choose **Details**
on the right or press **Alt+P** to show or hide the details pane. The **+** beside
the last tab opens This PC in a new tab, as does **Ctrl+T**.

**Split View** (**F3**) opens a second pane at the current location with its
navigation history and Details setting. Each pane has its own tabs, tree,
address, filter and preview. Both toolbars have **Back**, **Forward**, **Up**,
**Refresh**, **New folder**, **Folder view** and **Details**. The address and
filter share a second row when the pane is narrow. **Split View** and the
settings menu appear once in the window toolbar. Click a pane or press **F6**
to send keyboard shortcuts to it. Drag the center divider to resize the two
sides. Returning to one view keeps the focused tab selected and retains the
other locations as tabs.

Right-click a tab to move it with **Send to View 1** or **Send to View 2**,
or choose **Close tab**. Sending to View 2 opens a second pane if needed.
Moving the only tab in a pane leaves **This PC** on that side.

Under **Configure Fusion Files → Split View**, you can start new browser
windows in Split View, hide the second navigation tree, or automatically
collapse and restore Details as a pane changes width. New windows start with
one pane by default. The second tree starts visible, and automatic collapse
is opt-in. Toolbar buttons show their assigned shortcuts on hover.

This PC keeps physical disks and their partitions grouped in compact cards with
symbolic icons and thin capacity bars. The card view uses fixed 380 × 120 tiles,
including prefixes and standalone
swap devices such as zram0. Window resizing changes the number of columns, not
the tile sizes. Each data volume gets its own tile, stacked with the other
volumes of the same physical disk. Boot, reserved, recovery and swap partitions appear as small icons inside
the disk card; hover for their details, double-click/Enter to open, or right-click
for the existing drive actions. A device with only helper partitions promotes
its first partition to a full tile. The view buttons offer Original layout
(separate disk headings, larger cards, expandable system partitions), fixed-size
cards, Storage list, and classic or themed Windows ME, 7, 10 and 11 presentations. The choice is remembered in `computer/viewMode`.
Fresh profiles start in **7D** (`win7-themed`); existing `computer/listView`
preferences still restore List or Cards when no newer view choice is saved. Mount
replaces the status badge on eligible cards during hover or keyboard focus,
without changing the row's size. The navigation
tree's styling and controls are unchanged. Spacing overrides are scoped to
these widgets, after the shared theme styles.

**Show unmounted drives** toggles the final Unmounted devices section and saves
`computer/showUnmounted`. It starts checked; connected removable devices and
Wine/Steam prefixes remain available when it is unchecked. Hiding the selected
drive clears its preview. A newly mounted internal drive becomes visible on the
next inventory refresh, and disconnected drives lose their selection.

The Windows buttons (`ME`, `7`, `10`, `11`) change only This PC's main pane.
They use white Explorer surfaces and locally drawn drive/folder artwork: ME's
small icon grid and information column, 7's compact grouped tiles, 10's standard
folders and pinned network locations, and 11's larger drive tiles.
The separate `MED`, `7D`, `10D` and `11D` buttons keep those layouts and artwork
while using Files' selected theme for text, selections, capacity bars and the
shared background gradient. They follow either the desktop theme or the theme
pinned in Files settings, including light/dark/high-contrast changes. The four
original white views keep their own colors. Themed modes use `winme-themed`,
`win7-themed`, `win10-themed` and `win11-themed` in `computer/viewMode`.
Folder links
use the account's real XDG paths; the ME Control Panel shortcut opens Fusion
Control Panel. The Linux system disk keeps its penguin. Auxiliary system
partitions remain accessible in the three Fusion views. Drive selection feeds
the same preview, Enter/double-click opens the same volume, and right-click uses
the same drive menu in all eleven presentations. The Windows sections can be
collapsed independently. Their choice, filtering and section states survive
reopening. Saved choices remain unchanged when the fresh-install default changes.

**Configure Fusion Files → This PC** offers a master **Show view buttons in This PC**
switch and a checkbox for every layout, grouped as Fusion, Windows and Theme
colors. It also controls visibility of the **Show unmounted drives** switch.
Hiding controls keeps the selected view and the current drive filter, even when
every layout button is hidden. These choices use `computer/showViewButtons`,
`computer/viewButtons/<mode>` and `computer/showUnmountedControl`; all default to
true and apply to open tabs on Save. The two button sets wrap onto separate rows
when space is limited. The configuration dialog opens larger and fits its pages
to their contents, retaining a scroll fallback for small screens or large fonts.

`navigation-tests` exercises all five views with the real directory model and
controlled asynchronous listing signals, without desktop D-Bus services.
`drive-shelf-tests` covers reflow, partition icons, keyboard and Mount
signals, preference restoration, focus retention and hotplug changes without
mounting real drives.
`computer-view-tests` covers all eleven presentations, unmounted filtering,
hotplug/mount changes, remembered choices, real folder targets, preview routing,
narrow layouts, individual control visibility, fresh/legacy defaults, settings
page sizing, pinned theme changes in dark/light/
high-contrast modes, and captures of each Windows view using an isolated inventory.

The fixed-size card view places mounted disks on the left, stacked below the system disk, and
connected removable devices alongside them on the right. Narrow windows and
list view stack the sections. Prefixes follow the active storage; unmounted
devices always form the final grid. CD/DVD and ZIP/Jaz/floppy media precede USB
storage; custom Wine/Proton prefixes precede Steam prefixes. Partitions remain
inside their physical disk's card, with the root volume first, then other mounted
volumes. Ventoy's FAT `VTOYEFI` boot partition also uses the compact icon treatment.

Prefix discovery reads Control Panel → Proton's `XetalProton/config.json`, its
registered prefixes, shortcut/default paths and prefix root. It also finds the
default Wine prefix, `WINEPREFIX`, and native/Flatpak Steam libraries (including
external libraries in `libraryfolders.vdf`). `XETALPROTON_HOME` and XDG locations
are respected. Existing `drive_c` directories appear once as named C: drives;
Steam names come from installed game manifests, falling back to the app ID.
Discovery runs in a worker and refreshes with the storage inventory. No prefix
is created, mounted, or launched. Prefix menus browse folders, and never offer
physical-disk mount/eject controls. Collapsible sidebar groups provide shortcuts.
`prefix-drive-tests` uses disposable registries and Steam libraries to check
discovery, deduplication, moved/deleted prefixes and the folder-only actions.

## Local applications and installers

AppImages and `.sh` / `.run` files show **Execute** first even without an execute
bit. AppImages open through `execute.py` on double-click; scripts do so once
executable. Double-clicking a `.run` file without execute permission shows a
native message directing you to **right-click → Execute**, in both Files and
desktop icons. Opening it never silently grants permission or sends it to a URL
handler. The shared helper inspects AppImage ELF headers without running them,
offers missing FUSE packages/interpreters and executable permissions, and opens
a terminal only after confirmation. Only package installation, `modprobe` and
`chmod +x` use sudo. The selected program always runs as the normal user, with
filenames passed as separate arguments. Cancellation, changed files and failed
setup stop execution. Existing ready AppImages launch directly; shell output
remains visible in the terminal. Bundled Qt applications do not inherit host Qt
plugin paths.

Legacy AppImages may need [FUSE 2](https://docs.appimage.org/user-guide/troubleshooting/fuse.html).
The [current static runtime](https://github.com/AppImage/type2-runtime) includes
libfuse, so it only needs a usable mount helper and kernel support.

For `.deb` files, **Install .deb…** is first and double-click opens Control Panel's
installer page with that file selected. It does not start installation. The same
rules apply to desktop file actions; remote and Trash URLs are never executed.

Run `python3 test_execute.py` for setup/launch checks and the CMake
`execution-tests` target for native file recognition and menu policy checks.

## Private folders

Permission-denied local folders show **This folder is private → Unlock folder…**.
KIO's `admin:` worker uses the running system's PolicyKit administrator prompt;
the GUI stays unprivileged and never stores credentials or changes permissions.
An administrator banner provides **Use normal access**. Failed authentication
can be retried or left without a prompt loop. File opening also routes `admin:`
URLs through KIO, including the application chooser and custom commands.

Readable folders containing only hidden entries instead offer **Show hidden
files**, synchronized with the existing **Ctrl+H** option. Empty folders, name
filter misses and ordinary I/O errors do not request administrator credentials.
See [the Files guide](../../../docs/FILES.md) for mounted-drive access details.

## Search

**Ctrl+F** opens and focuses a recursive search. **Ctrl+Shift+F** focuses the
existing **Filter this folder…** field. Search accepts partial names and
wildcards such as `*.jpg`, `par*ialname*png`, `*.png;*.jpg`, and `*.` for names
without an extension. `*.*` also includes extensionless names.

Check **Advanced** for text/regex content searches, common file-type presets,
name and folder exclusions, hidden files, size/date limits, encodings, and
1–32 parallel workers (Automatic uses up to four). Results include filename,
size, line, match count, modification time, full path and a text excerpt.
Preview matching text, open files, reveal them in their folder, copy paths or
rows, and export CSV. Stop keeps the results already found; Escape stops a
search and then closes it. Tabs and windows can search independently.

Common file-type checkboxes populate an editable, word-wrapped extension list
such as `.txt, .html, .cpp`. The list is the filter; custom extensions are
supported, and clearing it searches all types. Shared extensions remain when
another checked group still includes them.

The advanced dialog has **Save…**, **Load**, **Load file…** and a **Presets**
dropdown. Presets include the folder, query and all advanced settings. Each
lives in a private JSON file under `file_manager/state/search-presets/`.
**Open folder** lets users rename or delete them; the dropdown watches the
filesystem and updates automatically, without clearing the current form.
`search_presets.cpp` validates and atomically saves presets, normalizes extension
filters, and watches the preset directory. Loading does not launch a search.

`search.cpp` provides the native interface and `search_worker.py` scans local
or mounted folders in a separate process group. Content searches require
**ripgrep**; the installer supplies it. Workers and result counts are bounded,
and cancellation stops child readers. No persistent index is created.
See [the Files guide](../../../docs/FILES.md#search-files-and-contents) for
pattern rules, limits and supported formats.

## Configure menus

Right-click a text or source file in Fusion Files or on the desktop and choose
**Edit** to open it with **Control Panel → Default Apps → Text editor**. The same
action works on a selection of text files, including TXT, JSON and HTML.

Context-menu actions use the same outline symbols as the desktop, colored from
the active theme. Hovered and disabled icons follow the menu's palette; SVG
rendering stays sharp at the display scale. Custom image paths and application
icons are retained. This presentation does not alter actions, ordering, shortcuts
or saved menu preferences. Symbols live in `../theme/menu_icons.json`.

Open **Configure Fusion Files…** from the toolbar's three-dot menu. The
**Browsing → Appearance → Theme** follows the current desktop theme by default,
or keeps a specific theme for Files windows and file pickers. Its palette, font,
system icons and gradient surfaces follow that choice; Dark, Light and High
contrast still follow the desktop. Saving updates open Files windows without
changing the desktop's theme or icon preferences. The choice is retained in
`state/settings.ini` under `appearance/theme`, including across updates.
**Browsing → Appearance → Show window buttons** controls the toolbar's minimize,
maximize/restore and close buttons. Fresh installs hide them and use the added
KDE title bar; existing saved choices are retained. Hiding them also
removes their separator and lets the address field and toolbar use the freed
space; showing them again restores the layout. Save updates open Files windows
and remembers the choice under `appearance/showWindowControls`.
Default Settings includes this and the other saved Files preferences in **Fusion
Files & default apps** for inventory, Save, Load and Reset Defaults.
The rest of **Browsing** holds display and file-action preferences.
**Files menu** and **Desktop menu** let you separately reorder, hide, rename,
add or remove right-click actions for Files and desktop files/folders.

Default menus place 7-Zip before Cut/Copy/Paste and end with Delete, Rename,
and Properties. Old saved layouts migrate to this order while keeping custom
commands, labels and visibility; later reordering remains supported. New appears
only on the background and contains Folder, Text document, custom templates, and
Template Options. `new_items.cpp` shares the same creation and template settings
with desktop icons. Entries support UTF-8 starter text or copying an existing
file without overwriting destinations. Settings in `file_manager/state/templates.json`
are atomic, guarded against concurrent edits, and retained by updates.

Paste accepts file clipboard formats, including KDE/GNOME cut selections. Plain
text and web links never create files through Paste. A selected folder's context
Paste targets that folder; keyboard Paste targets the current directory.

Existing customizations are preserved. **Save** applies the dialog's tabs;
browsing choices apply to the current folder, while the Files theme, menus and
Trash animation apply throughout Files. **Cancel** discards the edits. Menu customization shortcuts no longer appear in either
right-click menu. Desktop icon visibility and arrangement remain in the
desktop's right-click menu.

## Navigation tree

The address is always a textbox, including with old breadcrumb preferences.
Ctrl+L and Alt+D select it; Escape restores the address without hiding it.
This PC keeps data volumes visible and shows boot and helper partitions as
small icons inside their disk card, identified from their role or mount point. Its shelf/list
controls are independent of ordinary folders' view modes.

Every Fusion Files window keeps the left navigation tree visible: This PC,
folders, windows opened by other applications, and Open, Save, and folder
pickers. Its width is adjustable, but dragging the divider cannot collapse it
completely. Previously saved collapsed layouts recover automatically when the
window opens. Valid saved widths and other preferences are preserved.

Pickers remember their panel widths separately for each application and
operation, alongside their existing window size and last-folder settings.
Closing a picker does not change the main Files window's panel layout.

Preview starts enabled on fresh installs. Its divider cannot collapse it to
zero width; old collapsed layouts recover to a usable width when opened or
when Preview is enabled. Normal custom widths and an intentional Preview-off
choice are preserved. The divider has a six-pixel grab area. This applies to
folders, This PC, external windows, and every upload/save picker.

In This PC, selecting a drive fills Preview with its label, model, capacity,
file system and available connection/location details. Mounted volumes show
a compact used/free/reserved chart; unmounted or locked volumes show known
metadata without mounting or unlocking them. Prefixes show their folder location.
Details refresh with the selected drive and clear when it disconnects. The pane
scrolls at narrow sizes. In **Full properties…**, edit **Label** or **Auto mount** and
click **Apply**. Clearing the label removes it. Closing with edits offers **Apply**,
**Discard** and **Cancel**. The label field also works on mounted ext and Btrfs volumes.

Right-click a volume and choose **Format…** to format that device, including an
LVM logical volume. In a grouped view, right-click the physical drive heading
and choose **Format entire drive…** to erase its partition table as well.
The confirmation identifies the exact device and any mount it will release.


## Deleting files

NAS/network deletion uses KIO's delete operation after an explicit **Delete
permanently** confirmation. KIO's [Trash API](https://api.kde.org/kio.html)
accepts local file URLs only; passing an SMB folder to it used to fail with
“Creating folders is not supported with protocol trash.” The shared `RemovalJob`
now asks before deleting remote items, items already in Trash, or an explicitly
permanent selection. Cancel, Escape, Enter on the default Cancel button, and
closing the owning window leave the selection untouched. The Files and desktop
menus use **Delete permanently…** for remote items, without a Trash animation or
Undo entry. Ordinary local Trash, Undo and permission retries are unchanged.

## Dragging files

Local copy and move operations use Fusion's streaming worker. The first files
start immediately; a low-priority source scan counts bytes and files alongside
the copy. The transfer card shows the current file, completed/total files,
skipped files, bytes and speed. Until enumeration finishes it says **Counting
total…**, and 100% is reserved for successful completion. Progress comes from
the worker, not repeated scans of the destination. Updates are batched, and
neither file sizes nor transfer sizes have an application-imposed ceiling.

Local transfer errors and name conflicts collect in an **attention panel that
unfolds below the animated transfer card**. It is part of the same window and
keeps the card's width, artwork and controls in place. The panel starts at three
card heights and scrolls when needed to fit the display; its animation follows
the File Transfer animation setting. Ordinary files keep copying while the
panel is open or collapsed. The table shows Item, Status and Result / issue;
full source/destination paths, stage and original errors appear in the selected
row's details. Filtering also searches those paths. Select one or more rows
to **Retry**, **Skip**, **Replace** a conflicting file, or **Use administrator
access** for a permission error. The similar-items checkbox applies a choice
to matching queued issues; Skip also applies to later issues of that same
type for this job only. Filesystem sockets are ignored automatically while
copying, without a queue row or authentication prompt. Both the worker and its
background counter exclude them from file and byte totals; they do not count
as user-skipped files. Detection uses the actual no-follow filesystem type,
not a `.sock` extension or an error code. Ordinary files, directories and
symbolic links (including links to sockets) still transfer normally. Named
pipes, devices, unknown file types and access/I/O failures still need a choice.
Their rows explain **Skip** and disable actions that cannot resolve the issue.
Skip applies to the selected unfinished items.

Retries run after the current copy pass. Each row leaves the attention panel
when the worker confirms that its retry or replacement succeeded. Failed retries
return to the queue with **Retry failed**. The transfer report records the
original issue and the result, including the final outcome of a move.
Progress says **Waiting for your choice** while queued items need an answer;
saving folder attributes and move verification can still follow that answer.
**Review queue** expands it again; **Collapse**, **Hide queue** and Escape fold
the panel away without canceling the transfer. The card's Cancel/Close controls
retain their normal meaning. When the last row clears, the panel folds away.
The compact card stays visible through the remaining transfer steps and closes
after the configured delay on success. Skipped items and errors stay available
for review. **Save report** includes resolved and skipped rows from the journal.
Skipped items finish with an explicit skipped count and the number actually copied.
Folder attributes have their own progress count, and the finished card says
**Copy complete** or **Move complete** instead of leaving **Finishing…** visible.
Later automatic skips are summarized with a count so choosing Skip similar on
a large tree does not flood the panel with millions of rows. **Save report**
streams every affected path from a read-only journal snapshot, including those
automatic skips, without loading the whole report into memory.
Automatically ignored sockets have separate diagnostic records in the journal
and optional report, outside the attention queue and transfer totals. Moves
that copy data retain those sockets at their sources; instant same-filesystem
renames retain their normal filesystem behavior.

Queue updates and decisions use the exact job's owner-checked D-Bus channel;
multiple transfers cannot answer each other's items. Decisions keep the worker's
item versions, including while a replacement confirmation is open. The original
standalone queue remains a fallback when the progress service is unavailable or
too old to provide an embedded panel. The file-operation worker is unchanged.

Same-filesystem moves use an atomic rename where the destination is free.
Cross-filesystem moves and folder merges copy the selected contents first,
compare copied file contents, flush the destination, and then remove only
unchanged, verified originals. Queued copy or verification failures must be
resolved before cleanup starts. Skipping one keeps its original while allowing
other verified files to finish moving. Skipped conflicts stay at their source. If cancellation or
an error happens during cleanup, the already verified copies remain available;
the remaining originals are retained. Active files can still change outside
the worker's control; this is not a filesystem snapshot or an all-or-nothing
transaction across drives.

Regular files are copied to exclusive temporary names before an atomic publish.
Reflinks and `copy_file_range` accelerate supported filesystems; the fallback
uses bounded buffers and preserves sparse holes. Symlinks stay symlinks.
Permissions, timestamps and supported extended attributes are retained;
cross-filesystem moves preserve ownership. Copies of hard-linked files are
independent files. Unsupported filesystem metadata is reported in **Details**.

When actual access fails, that item joins the queue while accessible items
continue. Choosing **Use administrator access** requests authentication
immediately, while the copy pass continues, using the normal PolicyKit dialog
to authorize a small helper for that transfer's selected paths. The queue
shows **Awaiting authorization**, then **Retry queued**; canceling or failing
authentication returns those rows to **Needs a choice**. Already-authorized
access is explicitly shown and reused without another prompt. The system may
also reuse a valid PolicyKit authorization. The worker continues using the same helper
for subsequent protected items, and socket EOF ends its lifetime. Passwords
are never collected or stored by Fusion Files, and the browser remains an
ordinary user process. Directory symlinks are not followed by privileged
operations. Read-only media, exhausted space and other I/O errors are reported
with their source, destination and transfer phase rather than silently skipped.

The disk-backed transfer journal supports **Undo** without keeping every file
record in GUI memory. Native transfers and KIO's rename/Trash actions share
command ordering. Undo checks that copied files have not changed before
removing them; it never recursively removes unrecorded files. Remote protocols
and shortcut creation retain their existing backends. The shared **7-Zip** menu
opens the [bundled Fusion archive manager](../archive_manager/README.md), which
stages and verifies archive work before publishing it through the native transfer
worker. Administrator access is scoped to each transfer, including Undo.

Hold **Ctrl** while dragging to copy, **Shift** to move, or **Ctrl+Shift** to
create shortcuts. Shortcuts are symbolic links to the original files or folders;
they use the existing transfer engine, conflict prompts and Undo. These gestures
also work between Files and desktop icons in either direction. Without a modifier,
folder drops move; a source that only allows copying is copied instead.

Hovering a destination folder adds a pulsing, theme-colored outline and a small
animated badge over its icon: an arrow for Move, stacked files with a plus for
Copy, or a chain for Shortcut. It works in all five folder views and the sidebar,
including files dragged out of archives. The source files stay selected, and
the marker clears when the pointer leaves the target, the drag ends, or the
folder view changes. Animation runs only while a folder is an active target.

The drag image has a bottom-left plus for Copy, an arrow for Shortcut, and a
red prohibited badge over a target that cannot accept the operation. Move fades
the drag image like a cut item. My Computer's drive overview and non-drop areas
do not accept file transfers. An explicit Shift-move never becomes a copy when
the source only allows copying.

Wayland carries shortcut URLs as a non-destructive Copy action; the destination
performs the link operation. Fusion's cursor-probe runtime reports accepted drag
actions and modifiers across GTK/Qt focus changes, so badges remain accurate.

## Auto mount

The **Auto mount** checkbox in a physical drive's header becomes available after
at least one of its volumes has been mounted successfully. The current system
drive is excluded. This applies to internal disks and USB/removable drives.
To configure one volume, open its **Properties**, change **Auto mount** and click
**Apply**. On a new volume, **Mount once** makes the first verified mount.

Enabling the checkbox remembers the eligible volumes already mounted successfully
on that drive, using their filesystem UUIDs. Partitions that have never mounted
successfully remain excluded. If another partition qualifies later, the checkbox
shows a mixed state until the user chooses to include it. Disabling Auto mount
leaves currently mounted volumes alone.

The existing `xetal-files --service` process checks for opted-in drives at sign-in
and every five seconds, even with all Files windows closed. It belongs to the
Hyprland login and exits on logout. UDisks performs normal user-authorized mounts,
using the session's authorization dialog if required (for example, for internal
data disks). This never forces a mount, stores a password or unlocks an encrypted
volume. A failed or canceled mount can still be attempted manually in Files.

Manual unmount is respected until the drive reconnects, the next login, or the
user switches Auto mount off and back on. Failed automatic attempts follow the
same rule, avoiding repeated authentication prompts or mount loops. Files uses
the kernel disk sequence to distinguish quick USB reconnects.

Personal choices and successful-mount history live in `file_manager/automount.json`
inside this Hyprland profile, protected from updates and saved atomically under a
lock. Per-login attempts live in the compositor's runtime directory. No `/etc/fstab`,
KDE settings, passwords, or persistent system services are changed.

## Checks

Run `python3 test.py` for the native Files, search, picker, Auto mount, service routing,
and transfer-prompt checks. Auto mount tests use temporary preferences, synthetic
drive inventories and mock mount commands; they never mount real drives.
`python3 test_search_worker.py` runs the standalone search-engine checks.
`python3 test_transfer_worker.py` tests streaming, sparse files, links, Undo,
failed writes, cancellation and changed sources/destinations using disposable
files. `sudo -n env FUSION_TRANSFER_PRIVILEGED_TEST=1 python3
test_transfer_privileged.py` additionally checks real protected files and an
actual `/tmp` → `/dev/shm` move; it never changes the host's authorization policy.
`FUSION_FILES_BUILD` can reuse a build directory. The native test profile stays
on the home filesystem so the real Trash and mounted-volume checks work.

`test_smb_removal.py /path/to/files-tests` adds a real SMB2 check using the
optional Python test dependency `impacket`. It starts an unprivileged server on
a random loopback port, exposes only a temporary folder, and checks the remote
menu, Delete key, cancellation, recursive deletion and refreshed listing. The
same run covers default-Cancel behavior and ordinary local Trash/permission
handling. It never connects to an existing NAS or changes the host Samba setup.

**About Fusion Files…** is available directly in the toolbar’s three-dot menu
and at the top right of **Configure Fusion Files…**. The shared Xetal Engine
About dialog fits the logo, desktop version, author, contacts and credits without
scrollbars. Opening and closing About keeps unsaved Configure choices intact.

**Network → Other Connections → Help** opens the bundled illustrated sharing
guide in your browser. It includes Windows Private-profile setup, accounts and
permissions, Linux Samba/Avahi/WS-Discovery setup, home sharing and troubleshooting.
All twelve supplied screenshots can be enlarged; the page works offline.
Control Panel → Network Shares opens the same guide at the Linux section.

# Fusion Files

Fusion Files is Hyper Fusion's native Qt file manager. Fresh installations put
**My Computer** in Apps → Favorites. That shortcut opens **This PC**; **Fusion
Files** is also available in All apps. Apps → Files, the desktop's file-manager
action, and the default Super+E binding follow the file manager chosen in
**Control Panel → Default Apps**, initially Fusion Files. Dolphin remains
available as a separate application.

Normal Favorites/All apps launches and **Super+E** open tiled. **Ctrl-click** an
Apps icon, or enable its **Start this shortcut in a floating window** property,
to open centered and floating with the launcher's remembered floating size.
Chrome's **Show in folder**, other FileManager1 folder requests, screenshot
reveal actions and desktop folder associations open centered and floating from
their first frame, with a separate remembered size. They keep the requested
file selected. Open/save pickers also remain floating and remember their own
per-application sizes.

Files does not restore the old general Qt geometry/maximize record or let the
general window-memory helper change its main window after it appears. This
prevents a tiled → floating → resized sequence and keeps ordinary launches
independent from external requests. Files' child dialogs retain their normal
window memory.

## Navigation and layout

The top toolbar combines navigation, the editable address, the folder filter,
**Split View** and **Details**. Tabs and their **+** button sit just below it.
The sidebar groups volumes under **This PC**, bookmarks under
**Quick access**, and saved computers and your connected Google Drive under **Network**.

Click **Split View** or press **F3** to open the current location on both sides
of the window. Each side has its own tree, tabs, address bar and folder filter.
Use **Back**, **Forward**, **Up**, **Refresh**, **New folder**, **Folder view**
and **Details** above the side you want to change. When a pane gets narrow, its
address and filter move below its buttons. **Split View** and the settings menu
stay at the top of the window. Click a side or press **F6** to use keyboard
shortcuts there. For example, copy a file with
**Ctrl+C**, switch to the destination pane with **F6**, then press **Ctrl+V**.
Drag the middle divider to give either side more room.

Right-click a tab and choose **Send to View 1** (left) or **Send to View 2**
(right) to move it with its history and search. Sending a tab to View 2 opens
Split View if needed. Moving the last tab on a side leaves **This PC** there.
Choose **Close tab** from the same menu to close the tab you clicked.

Press **F3** again to return to one view. The focused tab stays selected, and
folders opened on the other side remain available as tabs. Under **Configure
Fusion Files → Split View**, you can start new windows already split, hide the
second navigation tree, or have Details collapse when a pane gets narrow and
return when it widens.

This PC groups volumes by physical disk in a responsive **Drive shelf**.
Quiet disk headings show the model, device path, capacity and USB connection
where applicable. Consistent volume cards show the name, mount point or
filesystem, a status badge, and a thin usage bar with free space when mounted.
Neutral surfaces and symbolic drive icons use the current theme's palette;
accent marks selection, focus and capacity bars. Mounted disks appear first,
followed by other USB devices and unmounted internal disks. A partially mounted
disk stays together, with its data volumes ordered largest first.

The upper-right buttons keep the original layout, fixed-size cards, and
**Storage list**, alongside four Windows-style main panes:
**ME** has a small icon grid and information column; **7** has compact grouped
drive tiles; **10** adds your standard folders and pinned network locations;
**11** uses larger drive tiles. These options have white Explorer surfaces and
their own drive/folder artwork. They do not change the application's sidebar,
toolbar, preview theme, or desktop theme. Opening, previewing and right-clicking
drives work in every view. The selected layout is remembered.

**MED**, **7D**, **10D** and **11D** are additional versions of those layouts
that use Fusion Files' theme colors and background gradient. They follow your
desktop theme or the specific theme selected in Files settings. The original
**ME**, **7**, **10** and **11** views keep their white backgrounds and colors.
**7D is the default on fresh installs.** Existing saved view choices are kept.

All This PC view controls are visible by default. Open **Configure Fusion Files → This PC**
to choose individual view buttons, hide the whole set, or hide the
**Show unmounted drives** switch. Your selected layout and drive filter stay
active. Save applies these choices to open tabs; the same settings bring the
controls back. The Browsing, This PC and Network settings pages fit without
scrolling when screen space allows.

**Show unmounted drives** hides or shows the final Unmounted devices section.
It starts enabled and remembers your choice. Connected USB/CD devices and
prefixes remain visible when it is off. Selecting a layout or toggling the
checkbox never mounts a drive. The extra buttons wrap below the heading when
the window is narrow.

EFI, BIOS boot, reserved, recovery and swap partitions use small icons inside
their disk's card in the Fusion card/list views. In Original layout,
**System partitions · N** expands them below the disk, with its state remembered.
Classification uses partition roles and boot mount points, so ordinary FAT data
volumes remain visible. Windows-style views omit these helper partitions when
their physical drive already has a regular data volume.

**Mount** appears on an eligible unmounted card when hovered or keyboard-focused.
The existing **Auto mount** checkbox remains in each eligible disk's heading.
Periodic drive refreshes retain selection, keyboard focus and expanded groups.
In the sidebar, mounted volumes appear below This PC;
the Unmounted drives group sits below Trash. Double-click a volume to open it,
mounting it first when needed. Right-click for Mount, Unmount, Force mount,
details, and safe removal of unmounted removable drives. Discovery never mounts
anything. Encrypted and unformatted volumes remain visible and can be managed
through Control Panel.

**Properties…** (or Alt+Enter on a selected volume) opens a themed storage
overview with a usage ring, used/free/capacity figures in readable units and
exact bytes, and filesystem, device, physical disk, mount location and access
details. Filesystem-reserved space is shown separately when present. Unmounted
volumes report usage as unavailable until mounted. Open dialogs update when a
volume is mounted, unmounted or disconnected; Copy details copies their text.
The compact 560-pixel properties window follows the desktop palette and includes
**System Cleaner**, which opens Control Panel directly to that page without
starting cleanup.

Quick access starts with the recipient's Home, Desktop, Documents, Downloads,
Pictures, Music and Videos locations. Right-click a folder to pin it. Sidebar
shortcuts can be renamed, removed and dragged to reorder. Dropping local folders
onto the Quick access heading or empty sidebar space pins them; dropping onto a
folder row transfers them there. This PC, Network and Trash are separate locations.
Expanded/collapsed states for This PC, Quick access and Unmounted drives are
saved immediately in private preferences, including across restarts and drive
disconnection/reconnection. Sidebar width and the main splitters are also saved.

On first login, HyperFusion initializes the account's standard folders with
`xdg-user-dirs-update` before starting Files. Accounts with an existing
`user-dirs.dirs` are left alone, including custom paths, unavailable mounts and
intentionally disabled folders. The user's `enabled=False` opt-out is respected.
Browsing another installed system's home does not create folders on that drive.

The location bar always shows an editable full address, including on fresh
installs. Ctrl+L or Alt+D focuses and selects it. Escape restores the current
address and returns focus to the files. Paths containing spaces, Unicode, `#` and `%` retain their literal
names. Back, Forward and Up work across folder and This PC navigation. Network
locations accept URLs such as `smb://server/share` and `sftp://host/path`, using
the installed KIO protocol workers and their authentication dialogs.

### Network

**Network** automatically searches for Windows, Linux/Samba and NAS computers,
showing them directly on the page. Double-click a computer to browse its shared
folders. **Scan again** refreshes the list; **Stop scan** cancels the current
search. **Connect to computer…** lets you enter `smb://COMPUTER/` or
`smb://192.168.1.50/Share` if the computer isn't advertised. Phones, Bluetooth
and the full SMB browser remain available under **Other connections**. These
destinations preserve Back/Forward history, including when a worker redirects
a shortcut to its actual address.

Network shows **MED, 7D, 10D and 11D** by default. These four view buttons use
the colors and background of your Files theme. Open **⋮ → Configure Fusion
Files… → Network** to enable the original-color **ME, 7, 10 and 11** buttons,
choose individual buttons, or turn off **Show view buttons in Network**.
Hiding a button keeps the current layout. Network remembers its own layout
and collapsed sections separately from This PC.

The same settings page has a checkbox for each **Other connections** shortcut.
**Apple Devices**, **Bluetooth**, **Help**, **KDE Connect Devices**, **MTP Devices**,
**Shared Folders (SMB)** and **My Google Drive** all start enabled. Choose
**Save** to apply your choices across open Files windows and future sessions.
The **My Google Drive** checkbox controls both its tile and its sidebar shortcut.
Hiding them keeps you signed in.

Discovered computers stay saved between sessions, including when offline.
They also appear below **Network** in the sidebar, expanded by default. A red
indicator and **Offline** label mean the file-sharing service did not answer
the latest check; **Scan again** refreshes discovery and availability. Right-click
a computer and select **Forget computer** to remove it. **Other connections**
uses as many rows as its shortcuts need. The Network page scrolls when the
computers and shortcuts together exceed the available height.

**Saved Credentials** lists remembered network usernames. Select a login and
choose **Forget selected** to remove its saved username/password; other saved
users remain. **Forget session login…** clears a computer's temporary login.
Your wallet may ask to be unlocked. Passwords are never displayed, and an
already-open connection may remain signed in until Files is restarted.
The **Help** icon in Other connections opens the illustrated Windows/Linux
sharing guide in your default browser, including offline screenshots.

The computers must be on a reachable local network with sharing and discovery
enabled. Windows uses SMB too; enabling a share does not automatically make it
anonymous. Fusion Files may ask for an account on the sharing computer when
you open a protected share. Linux/NAS discovery uses the server's Samba/WS-D
or DNS-SD advertisements; DNS-SD requires Avahi running on the Linux client.
Fusion Files also scans NetBIOS names, allowing older NAS devices to appear even
when the KIO discovery listing misses them. Discovered addresses help check their
online status and are used for browsing when available. This also handles a server
whose name matches the local computer. The saved computer identity keeps its
hostname, and a new scan updates changed addresses. Session-login removal offers
both forms of address.
Browsing the Network page does not change share permissions.

When you open a file from a network share, Files downloads it first if it is larger than **10 MB**, if the share omits its size, or if the chosen app needs a local path for a remote URL. The transfer dialog shows progress, and the app opens the completed copy. In **⋮ → Configure Fusion Files… → Network → Opening network files**, keep the private temporary folder or choose a destination such as **Downloads**. You can change the threshold or choose **All files**. Edits to a downloaded copy stay on your computer.

### My Google Drive

Double-click **Network → Other connections → My Google Drive** to open setup.
If you already have a Google **Desktop app** client JSON, use **Already have your JSON? Import it…** at the top.

1. **Enable the Google Drive API:** choose or create a Google Cloud project and enable Drive. Use the same project for all four steps.
2. **Set up Google Auth Platform:** enter the app name and support email, choose **External**, enter a contact email and finish the setup.
3. **Add my test account:** open **Audience → Test users → + Add users**, enter your Drive sign-in email and click **Save**. Check that your email appears in the list.
4. **Download JSON and connect:** in **Data Access → Add or remove scopes**, paste `https://www.googleapis.com/auth/drive` under **Manually add scopes**. Choose **Add to table → Update → Save**. In **Clients → Create client**, choose **Desktop app**, name it and click **Create**. **Download JSON before clicking OK**, then **Import JSON…** in Fusion Files and **Connect** with the account from step 3.

Use **Illustrated setup guide…** for the complete walkthrough, or **Show pictures for this step** to jump to the matching instructions. The dialog includes a copy button for the Drive permission. It opens centered in two columns on desktop displays, with more width for the final step and a height that fits the content. The instructions fit without scrolling when space permits. Narrow windows stack the steps, with **Connect / Cancel** always visible. You can also enter the **Client ID** and **Client secret** manually; **App name** is optional. Files opens the mounted Drive when sign-in finishes. If setup offers **Install Drive support…**, it uses your system package manager to install rclone and FUSE 3.

Click **My Google Drive** under **Network** in the sidebar to reopen it. The
sidebar shortcut and the tile use your Google account picture when available.
Copy and paste files between Drive and local folders, or drag files onto the
sidebar shortcut while Drive is mounted. Right-click either entry for **Open
in new tab**, **Upload status**, **Open Drive on the web** or **Log out**.

#### Drive transfers and sharing

Paste files into a Drive folder you can edit. The initial **Preparing Google Drive upload** step copies them into a private local cache. The **Uploading to Google Drive** bar then shows the file being sent, its percentage, bytes sent, total size and current speed. The count below it shows how many files are uploading or waiting.

You can change folders or close all Fusion Files windows while an upload or a download to your PC continues in the same desktop session. Reopen Files in any folder and the top bar picks up any active Drive upload. To see the whole queue, click **Upload status** on the bar or right-click **My Google Drive** in the sidebar and choose **Upload status**. You can close the status window while transfers continue.

[![Upload status lists the online and offline ISO files separately, with a percentage, bytes sent and speed for each](../config/hypr/docs/features/fusion-files/drive-upload-status.png)](../config/hypr/docs/features/fusion-files/drive-upload-status.png)

To share a Drive file or folder, right-click it and choose **Share → Anyone with the link → Generate link**, then **Copy link**. Anyone with the link can view the item. **Share → Private** turns off general link access. People with separate permissions keep their access. If the item inherits link access from its parent folder, change sharing on that folder.

Finish transfers and close open Drive files before logging out. Logout unmounts
Drive, forgets the locally saved connection and returns open Drive tabs to
Network. Your files stay on Google Drive. Files encrypts saved credentials and
keeps the encryption key in your desktop keyring. If the keyring is unavailable,
the sign-in lasts for the current desktop session. [Illustrated setup and sign-in help](../config/hypr/network_help/google-drive.html)

### Tabs and folder views

Back and Forward restore each visit's selected files, current item, folder
filter and horizontal/vertical scroll position after the folder finishes
loading. Removed files are ignored, and an explicit **Show in folder** selection
takes priority. This PC also remembers its selected volume and scroll position.
**Ctrl+Shift+T** reopens the last closed tab with its location, navigation history
and selection. Up to 20 closed tabs are retained in that window's memory;
closing the window clears that list.

The folder-view icon opens a menu of small, medium and large icons, a compact
list and details. It shows the current tab's selection and is disabled in This
PC, which has its own shelf/list buttons. Right-click the details header to choose columns; drag columns to
reorder and resize them. The folder filter matches names in the current folder.
Each folder remembers its view mode, sorting, column order/widths/visibility,
hidden-files and thumbnails choices, and preview visibility/width. These choices
survive restarting Files and do not change other folders. Previously saved
global choices remain the defaults for folders without a saved view. File
pickers keep their own folder-view preferences per application and operation.
The preview pane is enabled for fresh profiles and displays local images, text excerpts and metadata;
remote selections display metadata without downloading their full contents.
In This PC, click a drive to preview its model, label, capacity, file system and
location. Mounted drives also show a compact space-usage chart. Unmounted drives
show the details already available, without mounting them. The summary follows
keyboard selection and drive refreshes; **Full properties…** opens the complete
dialog. Wine and Steam prefixes show their folder location without a size scan.
The small arrow beside the new-tab (+) button hides or shows it and stays available when the pane is hidden.
Local picture thumbnails are enabled on file icons by default. Open **⋮ →
Configure Fusion Files…** to change the current folder's thumbnails, preview
pane and hidden files, or turn the global Trash animation on or off. Saved choices survive reopening and updates;
the new defaults do not replace an existing preview preference. Remote folders
keep their file-type icons instead of downloading pictures for thumbnails.

## Search files and contents

**Ctrl+F** opens a separate search area in the current tab and focuses its input.
The existing **Filter this folder…** field stays in the address row;
**Ctrl+Shift+F** returns to the folder view and focuses that filter. Filtering
only narrows the current listing. Searching includes subfolders by default and
does not inherit the folder filter.

Type a partial name or a wildcard and press **Enter**. Matching ignores case by
default. Examples: `*.jpg`, `par*ialname*png`, `image?.png`, or `*.png;*.jpg`.
`*.*` matches every name, including extensionless names; `*.` matches names
without an extension. Semicolon or `|` separates alternative patterns.
Searches use the current local or mounted folder; **Choose folder…** changes
the scope. From This PC or a KIO network URL, choose a local or mounted path.

Checking **Advanced** opens a dialog with:

- **Search text inside files**, with literal text or regular expressions,
  case sensitivity, whole words, and matching across lines.
- Filename patterns and common text/source/web/configuration/data file types.
  Selected types are combined, then intersected with the filename filter.
  The multiline, word-wrapped extension box shows `.txt, .html, .cpp` rather
  than wildcard syntax. Checking a group adds its extensions; unchecking it
  removes that group's extensions while retaining extensions shared with
  another checked group and unrelated custom entries. Edit this box directly
  to add or remove extensions. Plain `txt` and `*.txt` are also accepted and
  normalized to `.txt`; an empty box searches all file types.
- Excluded files/folders, recursive search, hidden files, optional symbolic-link
  traversal with loop detection, and optional binary-data searching.
- Minimum/maximum file size, modified-date range, and automatic Unicode or
  explicit UTF-8, UTF-16, and Windows-1252 decoding. Advanced searches start
  with a 64 MiB file-size limit; zero removes the limit.
- **Parallel workers**: Automatic uses up to four; choose 1–32 explicitly.
  Fewer workers can suit hard drives or mounted network folders.
- A result limit, initially 20,000 rows, adjustable up to 100,000.

The advanced dialog's **Presets** dropdown lists saved search setups. **Save…**
stores the current search folder, query, extensions and every advanced option
under a name; saving over an existing preset asks before replacing it.
Choose a preset and click **Load**, or use **Load file…** for a preset from
another location. Loading fills the form for review and does not start a search.
You can save an incomplete query or a folder that will be available later.

**Open folder** opens `~/.config/hypr/file_manager/state/search-presets/` for the
standard profile. Each preset is a separate JSON file. Renaming or deleting a
file updates the dropdown while the dialog is open; deleting the selected
preset leaves the current form intact. Files added externally also appear.
These private files survive desktop updates and are not shipped in releases.
Preset writes are atomic, and malformed or unsupported files report an error
without replacing the form's settings.

Rows show **name, size, line, match count, modified date, full path and matching
text**. Content searches produce one row per matching line; a multiline match
shows its starting line. Double-click a content row to preview the excerpt;
**Open file** uses the normal file-opening action, and **Show in folder** returns
to the containing folder with that file selected. Copy paths or result rows,
sort completed results, or export the displayed results as CSV. Excerpts are
bounded to 400 characters around the first match. Search results are read-only;
use Show in folder for renaming, moving or deleting files.

**Stop** retains results already received. **Escape** stops a running search;
press it again to close search. Starting another search, navigating away,
closing a tab or closing the window cancels its worker and child readers. Each
tab/window has an independent search. No indexing service is required.

Content search uses the installed **ripgrep** package with its default regex
engine (no look-around or backreferences). Files are searched as text; PDF,
Office and archive contents are not extracted. Unreadable files, binary files,
oversized result lines and reached result limits are reported. JSON result
lines larger than 2 MiB are skipped to keep memory bounded. Search runs as the
current user and does not change file contents.

## File actions

Local copy and move operations use Fusion's streaming transfer worker. Copying
starts immediately while a background scan counts files and bytes. The animated
transfer card uses your selected File Transfer style and supports pause, resume
and cancellation. Rename, Trash, restore and remote operations use KDE KIO.
Dragging into another
folder moves immediately; hold Ctrl to copy instead. The dragged icon shows a
bottom-left **+** while Ctrl is held, including when the key changes mid-drag.
Folder targets in the sidebar use the same behavior.

Local transfer conflicts and errors collect in an **Items needing attention**
panel that animates downward from the transfer card, inside the same window.
The card keeps its width and its animation, progress and controls stay in place.
The extension starts at about three card heights, with scrolling on smaller
displays. Its three columns are **Item**, **Status** and **Result / issue**;
select a row for its full paths, stage and error details. Other files keep
copying while the panel is open or collapsed. Select unfinished rows to
**Retry**, **Skip item**, **Replace…**, or **Use administrator access…** for a
permission error. Administrator access lasts for that transfer; retries run
after the current pass. The similar-items checkbox applies a choice to matching
queued issues, and **Skip similar** also covers later matches in that transfer.
Matching directories merge; unrelated destination files are kept. Replacing a
file does not retain its old contents for Undo.

A successful retry immediately shows **Copied successfully** with a check mark.
The previous error remains under **Original issue** in its details and saved
report. Skipping another row leaves that copy intact. Actual filesystem sockets
are ignored automatically during copying: no popup, queue row or file-count
increment. Their originals stay in place. This uses the filesystem type, so a
regular file named `.sock`, a directory, or a symbolic link still transfers.
Named pipes, devices and genuine file errors remain visible for a choice.
**Review queue** expands the panel again, and **Save report…** includes every affected path, including automatic
skips; automatically ignored sockets are recorded separately for diagnostics.
**Collapse**, **Hide queue** and Escape fold the panel away without canceling.
The card's Cancel button still cancels the transfer. Completed queue results and
report saving stay available until the card is closed.

Folder attributes have their own progress count after copying. Same-drive moves
use an instant rename where possible; other moves verify copied data before
removing unchanged originals. **Copied; move pending** becomes **Moved
successfully** only after removal, or **Copied; original kept** when it remains.
The finished card shows the number actually copied and the skipped count, with
**Copy complete** or **Move complete** at the top. Skipped originals stay in place.

KIO confirmation questions are attached to their exact job, including when multiple transfers run
at once. Only that job's client can ask or receive its answer. Cancel or loss of the
question service never authorizes an overwrite. When Files is launched outside a
Fusion session without the progress service, standalone confirmation dialogs are
available as a fallback. Fusion's bundled 7-Zip operations use the same transfer
card and attention drawer when publishing archives and extracted files.

Dropping into the source folder asks whether to copy the selection anyway.
Same-folder copies and pastes alone use names such as `photo_copy1.png`, then
`photo_copy2.png`. Folder names, dotfiles and compound extensions are preserved.
Each transfer remains one job with Undo for supported operations. Permission
and transfer failures still report errors. **Delete** moves local items to Trash.
For NAS/network URLs such as SMB, SFTP, FTP and WebDAV, the menu shows **Delete
permanently…** and the Delete key opens the same confirmation. These locations
cannot use this computer's Trash. **Cancel** is selected by default; only **Delete
permanently** removes the selected items and their contents. A mixed local/remote
selection explicitly confirms permanent deletion of the entire selection.
Local Trash failures report the error and never silently become permanent
deletion. Permanent deletion always asks for confirmation. Pending tracked file jobs keep
the application process alive after its last browser window closes.

If a folder cannot be read because of Linux permissions, Files shows **This
folder is private** with an **Unlock folder…** button. Unlock opens the desktop's
administrator authentication prompt and browses that folder using KIO's `admin:`
worker. Use an administrator account on the **currently running system**, not
the password from another Linux installation on the mounted drive. Files does
not collect or save passwords, change ownership, or loosen folder permissions.
An **Administrator access** banner stays visible while using this mode;
**Use normal access** switches the tab back to ordinary access. System
authentication may remain cached briefly. Cancellation or a failed unlock
leaves a visible error with Retry and Back, without repeated prompts.

The authenticated folder supports browsing, creating folders, copying, moving,
renaming and opening files through KIO. The application chooser also uses KIO
for `admin:` files, so ordinary application launching is not handed an
unsupported URI. Administrator access does not decrypt encrypted volumes or
make a read-only mount writable. Search and file pickers still require paths
that their unprivileged workers or requesting applications can access.

A readable folder containing only hidden entries instead shows **This folder
contains hidden files** with **Show hidden files** (also **Ctrl+H**). This enables
the hidden-files option for that folder. A genuinely empty folder or a
folder with no filter matches is never described as private.

Protected copy and move operations, including drag-and-drop and protected
destinations, use KIO's `admin:` worker after an asynchronous, read-only access
check. `kio-admin` supplies the graphical PolicyKit prompt; the browser stays
unprivileged. The normal themed transfer window, cancellation, numbered names
and Undo remain available. Local moves use the same protocol at both ends to
preserve atomic renames and ownership when possible. Symlink targets are not
traversed by the access check. Permission failures appear in a visible dialog.

On a local removal permission failure, Fusion Files opens the desktop's
administrator authentication dialog for the selected action. The bounded
Python helper checks the selected
items' identities, refuses system roots and nested mounts, and does not follow
directory symlinks. Protected Trash moves retain original permissions and
standard Trash records; they never become permanent deletion. Restoring or
permanently removing protected top-level Trash items can authenticate too.
Restoration refuses to overwrite an existing destination. Cancelling
authentication leaves the remaining protected items in place. Successful
ordinary KIO operations retain their Undo integration; protected items can be
recovered through **Trash → Restore**. Existing account-owned Trash directories
with permissive modes such as 755 are secured to 700 before use; they no longer
cause a failure after successful authentication.

After a successful Trash move, the selected file icons curve and shrink toward
the sidebar's Trash icon with the current theme accent. Failed/cancelled moves
do not animate as successes. The effect is a non-interactive overlay and can be
disabled in Configure Fusion Files.

AppImages and `.sh` / `.run` installers have **Execute** first, including downloads
without executable permission. AppImage double-click and Execute use the same
preflight: missing FUSE support, a missing supported script interpreter, or
`chmod +x` requires confirmation. **Set up and run** opens a terminal, installs
the listed requirements and enables execution using sudo, then runs the file as
the normal user. Passwords are entered only in the terminal. Cancellation or a
failed setup leaves the application unlaunched. Modern static AppImage runtimes
do not require the legacy `fuse2` library.

Once executable, shell scripts run on double-click or Enter in a terminal with
their output kept visible, using their declared interpreter (or Bash when there
is no shebang). Non-executable scripts keep their ordinary file association until
the user chooses Execute. AppImages with their requirements already present run
directly. Debian packages have **Install .deb…** first; that action and double-click
open **Control Panel → Install .deb** with the clicked package selected. Installation
starts only when the user chooses the page's install action.
**Open with…** offers a searchable list of installed applications, a custom command/program and
the option to remember a file-type association, including for unknown file types.
Discovery uses the shared Gio application inventory and does not require a
Plasma application-menu definition. Recommended/default apps appear first,
and default saves reuse Control Panel's guarded MIME-association backend.
Menus follow a familiar desktop order: opening/app actions, the existing
**7-Zip** submenu, Cut/Copy/Paste, then Delete, Rename and Properties.
**Delete** moves local items to Trash; remote items require permanent-deletion
confirmation. **New** appears only on empty-space menus. A file selection does not
show Paste; a single folder's Paste targets that folder. Background and keyboard
Paste target the current folder. Plain text and website links leave Paste disabled;
file clipboard formats from Fusion, KDE and GNOME are supported.

**New → Folder**, **Text document**, and **Template Options…** are shared by
Fusion Files and the desktop. Template Options can add, edit, reorder, hide or
remove custom entries. Choose a default filename and optional starting text, or
an existing template file whose bytes are copied unchanged. Keep referenced
template files available; missing sources disable their entries. Creation asks
for a name and never overwrites an existing item. Settings live in
`file_manager/state/templates.json`, are saved atomically, and survive updates.
Concurrent edits require reopening the options before saving over newer settings.

In This PC, select a mounted volume and use Ctrl+V or **Paste into
drive** to paste into its root folder; copied and cut files retain their usual
copy/move behavior. **Copy** on a mounted volume copies its folder location.
Cut applies to files and folders inside a drive, rather than the mounted drive
itself. Pasting checks that the target is still mounted. Right-click blank
space in a drive grid for **Paste into…** with a list of mounted destinations.

The **7-Zip** submenu is shared by Fusion Files and desktop icons. It offers
**Compress…**, **Compress to…**, quick **7z / ZIP**, **Open archive…**, **Extract
here**, **Extract to separate folder**, **Extract to…**, and **Test archive**.
The native Fusion archive manager includes a pinned 7-Zip engine and its complete
compressed source; no installed Ark or 7-Zip package is needed. Its themed dialogs
offer compression methods and levels, CPU threads, dictionaries, solid archives,
split volumes, passwords, AES encryption and encrypted 7z file names. Browse and
search archive entries, extract selected files, or add, delete and rename entries
in formats that support updates. RAR is supported for extraction, not creation.

Archive jobs run in the shared animated transfer card, with pause/cancel and the
expanding attention drawer. New archives are tested before publishing; skipped
inputs are explicitly reported. Extraction uses private staging, validates member
paths and links, then publishes through the native transfer worker with its
conflict choices and scoped administrator access. Original archives remain intact
if an update fails. See [the bundled archive manager](../config/hypr/archive_manager/README.md)
for formats, source provenance and offline rebuilding.

Existing drag-and-drop from an independently installed Ark remains compatible
with its own extraction service. These actions are enabled by default.
**Configure Fusion Files…** in the toolbar menu controls
action visibility, order, labels and icons, with separate Files and Desktop tabs. Custom actions accept `%f` / `%F` for
local files and `%u` / `%U` for URLs. Commands execute as argument lists, without
shell expansion; multiple-file placeholders must occupy a separate argument.

| Shortcut | Action |
| --- | --- |
| F2 | Rename selected item(s) |
| Ctrl+C / Ctrl+X / Ctrl+V | Copy / cut / paste |
| Delete / Shift+Delete | Trash (remote items: confirm permanent deletion) / confirm permanent deletion |
| Ctrl+Z | Undo a supported file operation |
| Ctrl+Shift+N | New folder |
| Ctrl+A | Select all |
| Ctrl+L / Alt+D | Edit the complete location |
| Alt+Left / Alt+Right / Alt+Up | Back / forward / parent |
| F5 | Refresh |
| Alt+. / Ctrl+H | Show or hide hidden files |
| Alt+P | Toggle preview pane |
| Ctrl+F | Open and focus search |
| Ctrl+Shift+F | Focus the current-folder filter |
| Escape (in search) | Stop search, then close search |
| Ctrl+Shift+C | Copy complete selected path(s) |
| Ctrl+T / Ctrl+W | New / close tab |
| Ctrl+Shift+T | Reopen the last closed tab |
| Ctrl+Tab / Ctrl+Shift+Tab | Next / previous tab |
| Ctrl+N | New window |
| Alt+Enter | Properties |

## Theme, installation and private state

Appearance follows the current desktop theme by default, including its gradient
backgrounds. To give Files its own theme, open **⋮ → Configure Fusion Files… →
Browsing → Appearance → Theme**, choose a named theme, and **Save**. The choice
applies to open and future Files windows and file pickers without changing the
desktop. **Current desktop theme** resumes following the desktop; Dark, Light
and High contrast always follow the desktop's mode.

`installer/install.py` builds `file_manager/.build/xetal-files` and validates its
presence. Update preparation builds the same executable and includes it in the
activation transaction, excluding CMake files and test executables. The launcher
and desktop-entry paths are rendered for the recipient's installation.

Bookmarks, custom actions, column layout and window preferences live in
`file_manager/state/settings.ini`. This directory is ignored by Git, excluded
from installation payloads, and preserved during updates. Existing launcher
favorites remain the recipient's choices; updates make My Computer available
without replacing their favorite layout.

The native file-operation dependencies are Qt 6 and KDE Frameworks 6 KIO.
Setup installs KIO development files, KIO extras, `kio-admin` and UDisks on the supported
distributions. Normal mount and force-mount arguments are shared with Control
Panel in `control_panel/backend/volume_commands.h`; the file manager does not
perform filesystem repair or discard Windows hibernation files.

## Development checks

```bash
python3 config/hypr/file_manager/build.py
config/hypr/scripts/files.sh --this-pc
python3 config/hypr/file_manager/test.py
```

Native tests use a private D-Bus session and disposable configuration, files and
Trash. Checks click icons in all five views, exercise keyboard file operations,
numbered copy/move collisions, access routing, drag-and-drop, script/unknown-file menus and a real 64 MiB folder
copy through the themed JobView service with pause/resume. They do not mount
real drives. The `navigation-tests` target also runs without a session bus;
it feeds the real directory model with asynchronous listing signals to check
navigation restoration, late completions, deleted files, per-folder views,
closed-tab recovery and compact layouts. `drive-shelf-tests` checks responsive
layout, system-partition disclosure, keyboard and Mount actions, retained focus,
saved view choices and device removal with synthetic inventories; it never
mounts real volumes and also runs without a session bus.
`--select /path/to/file` reveals a file in
its parent folder. `scripts/session.sh` starts a resident `--service` instance
before startup applications. It owns the standard `org.freedesktop.FileManager1`
interface throughout the Hyprland login, including while no Files windows are
open. Chrome's **Show in folder** portal (`OpenURI.OpenDirectory`) forwards to
this same interface. ShowItems and ShowFolders resolve the current Default Apps
handler through the folder launcher on every request; ShowItems retains selection
and forwards the request's activation token. The `--external` flag reaches Fusion
only; alternative file managers receive their usual arguments. Fusion assigns
the `xetal-files-external` application ID before creating its window, so the
Hyprland class rule floats and centers it on its first map. Its actual size is
saved under `external/size` in the private Files settings. The desktop entry's
`--from-desktop` flag distinguishes a supplied folder URI from an ordinary app
icon launch with no URI.

This explicit startup matters: the shared user bus does not inherit Hyprland's
profile-local D-Bus activation search path, so a service file alone can still
activate Dolphin. The resident service follows the compositor's event socket and
releases its name at logout. A per-instance lock prevents duplicate helpers. An
ordinary Fusion window yields its temporary registration to the resident service;
another manager that refuses replacement is left running, with Fusion queued
until it releases the name. No shared activation environment or KDE service
configuration is changed. `test_service.py` checks routing, changing defaults,
tokens, competing owners, duplicate startup and logout on a private bus with a
temporary handler and simulated compositor socket.
The separately gated `administratorTransfers` native check requires root,
`FUSION_FILES_ADMIN_CHECK=1`, a private D-Bus session and temporary XDG directories;
it exercises the installed administrator worker only on disposable fixtures.

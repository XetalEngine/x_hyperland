# Changes since 0.0.0.352

Baseline: `62961c8`, version **0.0.0.352-alpha**. The next committed release is
`d59a9de`, **0.0.0.353-alpha**, which added calendar notes and reminders. This
record also includes the subsequent network work in the current source tree.
It describes the source and installed desktop; it is not an ISO release manifest.

## Calendar notes and reminders

- Made the weekday header and ISO week-number column thinner: 28 px high and
  36 px wide respectively.
- Added editable, multiline notes inside calendar days. Double-click a day to
  type; click away or press Ctrl+Enter to save. Escape cancels the edit.
- Notes live in a private SQLite database outside desktop preferences. Revision
  checks protect concurrent edits; a failed save preserves the draft and blocks
  leaving it until the error is resolved.
- Added reminders when the date arrives or the user logs in that day. The
  reminder service runs independently of whether Settings is open or cached.
- Reminders use the same compact notification presentation as screenshot and
  recording popups and remain until dismissed. Open calendar returns to the
  relevant date, including through preloaded Settings.
- Dismissal survives restarts. Editing a note updates its reminder; clearing
  it removes the reminder. Previously shown, undismissed reminders remain
  pending without turning old, never-shown notes into a backlog.

## Fusion Files Network

- Matched the Network layout to This PC, with shared collapsible headings and
  flat icon tiles. Added ME, 7, 10 and 11 layouts plus all four D variants that
  follow Fusion Files' theme colors and background. Network remembers its own
  style and section expansion. Saved/discovered computers remain above the
  connection icons; Help is now one of those icons. The controls wrap on narrow
  windows and Other connections still fits two complete rows before scrolling.
- Replaced the connection-shortcuts-only landing page with automatic discovery
  of advertised Windows, Linux/Samba and NAS computers. Computers appear
  directly under **Computers & shared folders**.
- Added asynchronous, streaming discovery through KIO's WS-Discovery, DNS-SD
  and SMB browsing, with alias deduplication, filtering and a 30-second limit.
- Added Control Panel's NetBIOS discovery method to Fusion Files so older NAS
  devices also appear. The scan accepts active file servers, merges hostname
  aliases and keeps a discovered address for online checks, with a hostname
  retry if the address changes. Helper timeouts/cancellation are bounded and
  the installer includes the required client tool.
- Browse discovered servers through their known address, including sidebar and
  new-tab actions. This fixes a VM named HYPERFUSION resolving to the client's
  own loopback address. Saved identities retain names and follow updated
  addresses on another scan; session-login removal offers both name and IP.
- Added **Connect to computer…**, **Scan again** and **Stop scan**. Scans stop
  when the page is hidden or left; returning to Network scans again.
- Retained Apple Devices, Bluetooth, KDE Connect, MTP and the full SMB browser
  under **Other connections**. Two complete rows fit without a scrollbar;
  additional rows scroll, accounting for the active theme's spacing.
- Fixed Back/Forward navigation through remote shortcuts and worker redirects.
  A redirect replaces the current history entry instead of adding an alias
  that would send Back straight forward again. Selection, filters and scroll
  state survive navigation; stale redirects cannot move another location.
- Saved discovered computers across scans, application restarts and logins.
  The upper list retains unavailable computers instead of dropping them.
- Added online badges and red offline indicators. Bounded asynchronous checks
  test whether each saved file-sharing endpoint answers; missing a discovery
  reply alone does not mark a computer offline. Availability refreshes on
  scans, window opening and every 45 seconds while a Files window is visible.
- Added computer-icon entries under the sidebar's **Network** tree. It starts
  expanded and remembers a user's later collapse/expand choice.
- Added **Forget computer** in the page and sidebar context menus. This removes
  the saved location; **Saved Credentials** manages its logins separately.
- Saved-computer state is private and written atomically. Multiple windows
  and processes share/merge updates. Passwords, temporary WSD aliases and online
  status are not persisted in this file; corrupt state is kept and reported.

## Sharing Help

- Added a **Help** icon in Other Connections in Fusion Files and a button in Control Panel's
  Network Shares page. Both open the same illustrated offline HTML guide at
  the relevant Windows or Linux section.
- Bundled twelve screenshots covering Windows network profiles, discovery,
  sharing permissions, local accounts, authentication, successful discovery and
  the Linux sharing controls.
- Documented Private network selection, discovery and file/printer sharing,
  share permissions and account passwords on Windows; Samba, Avahi,
  WS-Discovery and discovery firewall requirements on Linux.
- Explained the difference between discovery and authentication, direct SMB
  connections, guest access and the Control Panel scanner's different discovery
  methods.
- Added responsive layouts, image enlargement with Escape to close, copyable
  commands and optional official reference links. All guide content and images
  work offline.
- Removed conversational wording such as “This was the missing step” so the
  guide addresses all Hyper Fusion users.
- Fixed Help launching by sending the complete encoded local URI, including
  its section, through the desktop browser launcher. Missing files, a missing
  launcher and launcher failures display a message. Old cached activation and
  workspace tokens are not reused for the browser launch.

## Saved network credentials

- Added **Saved Credentials** beside the Network connection and scan controls.
- The dialog lists remembered network computers, shares/services and usernames
  from the configured network wallet. Passwords are never displayed or placed
  in the list's data. Unlocking the wallet may be requested.
- **Forget selected** removes the selected username/password pair. Other
  usernames stored for that location are preserved and remain readable by KIO.
  The entry is re-read before modification, and read/write/removal failures are
  reported instead of claiming success.
- Forgetting also clears matching temporary authentication entries through
  the desktop password service, including SMB discovery-name aliases.
- **Forget session login…** clears a computer's temporary login even when no
  password was saved in the wallet. It accepts a known computer or an entered
  network address. A missing password service means there is no running cache
  to clear; communication failures are reported.
- An existing connection may remain signed in until Fusion Files is restarted.
  Network wallet entries can also be used by other KDE file applications.
- Added explicit KWallet build dependencies to the Arch, Fedora and Debian
  installer package sets.

## Control Panel home sharing

- New Samba configurations are readable by the panel even with a restrictive
  creation umask. Existing root-only configurations expose **Repair share
  visibility…**, which validates and backs up `smb.conf` before fixing its mode.
  Password files and the shared folders keep their existing permissions.
- Network Shares now accepts the user's home and `/home` as share roots.
- Added **My home** to the Share a Folder dialog, with `~` and `~/…` expansion
  and a useful default share name.
- Explained that home sharing includes hidden files and subfolders while Linux
  permissions still control what the selected account can access.
- Kept authenticated, read-only defaults and retained protection for system
  roots, invalid paths and directly selected credential directories. Network
  mount-point validation remains separate from share-root validation.
- Adjusted the dialog size so its explanatory text and controls fit.
- Fixed the native Network page's refresh dispatch: existing shares and server
  state now load on entry and through Refresh. Visible-page status polling also
  notices service changes after long-running setup actions.
- Configuration-read failures show their error and preserve the previous list,
  instead of being reported as zero shares. Share parsing handles inherited
  defaults and paths containing separators, and refresh preserves selection.

## Verification and installation

Calendar checks cover storage, editing, midnight/login delivery, dismissal,
restart behavior and persistent notifications through a real isolated login.
Network checks cover discovery, navigation, persistence, offline/reconnect
status, sidebar state, themed row sizing and a real local TCP probe.
Credential checks use disposable data and an isolated password-service test;
they do not delete the user's existing credentials. Help checks exercise the
actual launcher argument and failure path as well as the guide's browser UI.

The installed desktop receives rebuilt native applications and matching source
and guide files with backups. Cached applications are refreshed through their
idle-release paths while retaining the user's RAM Cache preferences. See
[Validation](VALIDATION.md) for the detailed checks and their limits.

The earlier RAM Cache expansion, benchmarks, Start menu fixes and capture
**Show in folder** fix were already present at the 0.0.0.352 baseline; they are
not newly introduced by the changes listed here.

# 7-Zip · Fusion

Fusion Files and desktop icons share a native, themed archive manager backed by
**7-Zip 26.06**. The full source and compiled engine are included in the profile:
installation, updates and operation need no Ark or system 7-Zip package, and no
archive-engine download or upstream version lookup takes place.

## Included source and engine

`vendor/7z2606-src.tar.xz` is the unmodified
[official 26.06 source release](https://github.com/ip7z/7zip/releases/tag/26.06),
1,567,328 bytes compressed (about 1.5 MiB). Its SHA-256 is
`a4e374c8f864f51df48c2cfd0e1413ec3b2ea030deae852d6a655402ebb61ac4`.
`vendor/7zz-fusion` is the Linux x86-64 executable.
`vendor/manifest.json` records both hashes and the compiler/runtime requirements.
The included executable uses the system glibc (2.38 or later), available on the
supported Arch, Fedora 44 and Debian 13 installations; GCC's C++ runtime is
linked into it. No external archive-codec plugin is required.

`build_engine.py` applies the included LGPL adapter to a temporary extraction of
the source, then compiles the complete upstream `Alone2` engine. The adapter adds
structured progress, exact member names, input errors and a private password
channel, and omits actual Unix sockets before counting archive inputs. During
extraction it can resolve relative symbolic links through other links inside
the private staging directory. It uses the complete upstream archive-handler
and codec set.

To rebuild offline with GCC, make, binutils and Python installed:

```sh
python3 config/hypr/archive_manager/build_engine.py
```

The build verifies the source checksum and updates the engine checksum. Normal
users run the included engine without compiling it. An engine upgrade requires
an intentional source/manifest/adapter update and validation; installing a newer
distribution 7-Zip package does not change Fusion's engine. Pinning keeps behavior
stable; security fixes can still be deliberately shipped in a HyperFusion update.

Upstream copyright and license notices are in `vendor/License.txt`,
`vendor/copying.txt` and `vendor/unRarLicense.txt`. The source archive also contains
its original per-file notices. Most upstream code and our native adapter/build
script use LGPL-2.1-or-later; specified upstream files use BSD/public-domain terms
or the additional unRAR restriction. RAR decoder code cannot be used to develop a
RAR-compatible compressor. The GCC runtime license and Runtime Library Exception
are in `vendor/GCC-GPL-3.0.txt` and `vendor/GCC-RUNTIME-EXCEPTION.txt`. System glibc
remains a distribution-provided dependency. The separate Fusion Python UI uses
the repository license.

## Features

- Shared **7-Zip** menus in Files and on the desktop: Compress, Compress to,
  quick 7z/ZIP, Open archive, Extract here, Extract to a separate folder,
  Extract to, and Test archive.
- Creation formats: **7z, ZIP, tar, tar.gz, tar.xz, tar.bz2, gzip, xz, bzip2,
  and WIM**. The pinned engine creates WIM with its Copy method. Raw gzip/xz/bzip2
  streams accept one file; their tar variants accept folders and multiple files.
- Every compression method supported by these upstream writers: **LZMA2, LZMA,
  PPMd, BZip2, Deflate, Deflate64 and Copy**, where applicable. Compression levels,
  dictionary size, CPU threads, solid 7z archives and split volume sizes are
  configurable. Compression defaults to all detected logical CPU threads on the
  current machine. The engine retains its automatic architecture filters.
- AES-256 passwords for 7z and ZIP, legacy ZIP encryption, and optional encrypted
  7z file names. Passwords are passed through anonymous memory descriptors; they
  are never put in command lines, reports or saved preferences. Upstream ZIP
  passwords must be printable ASCII, with a 99-character AES limit; use 7z for
  Unicode passwords. The UI validates the actual engine restrictions.
- Reading/extraction uses the complete upstream decoder set, including RAR,
  CAB, ISO, disk images and Zstandard. Read support does not imply write support:
  RAR and Zstandard creation are not supported by this pinned upstream engine.
- Searchable, sortable archive contents form an expandable **folder tree**, with
  themed file icons and folders first. Folders omitted by the archive writer
  are reconstructed from member paths. The **Size** column shows each folder’s
  total uncompressed size, including files in nested folders. Hover over a folder’s
  size for the exact byte count. Search keeps matching files inside their parent
  folders. An on-disk SQLite index and paged children keep browsing from loading
  every member into memory.
- **Drag files or folders into Fusion Files or onto the desktop to extract.**
  Select one or several entries, then drop onto a local folder or its background.
  Windows ZIP folders keep their structure even when the writer uses backslashes.
  A nested file lands directly in the destination. A folder keeps its contents together.
  Multiple selections preserve their layout below their common parent. Drops
  copy out of the archive and use the existing progress, password and overwrite
  dialogs. Canceling the drag does not start extraction. No Ark installation is
  needed: the browser uses the archive handoff already supported by Fusion Files.
- **Drop local files or folders into an open archive to add them.** Empty space
  targets the archive root, regardless of the current selection. Folder rows
  highlight on hover and expand after a short pause; dropping there adds inside
  that folder. Matching folders merge, missing files are added, and existing
  members offer Replace or Skip with the normal transfer queue. Original source
  files are kept. Skipped members and unrelated archive contents stay intact.
- Extract selected entries with the toolbar, or add/delete/rename entries in
  writable formats. Press **Delete** in the file list to delete the selected
  files and folders after confirmation. Updates use a temporary copy and verify
  it before replacing anything. Confirmed edits save back to the same archive
  without a second overwrite prompt. If the original changes during editing or
  saving, the update stops and asks you to reload; another program's changes are kept.
- Animated Fusion transfer cards, pause/resume/cancel, live engine progress,
  an expanding attention drawer, explicit Retry/Skip and saved reports.
- During compression, **Input** shows how many uncompressed bytes 7-Zip has
  processed. Folder Properties counts a hard-linked file once. When several
  selected names share that file, the card shows the file data and the bytes
  repeated across those names. It also shows disk usage when the scanned files
  occupy less space than their logical size. The final archive size depends on
  how well the contents compress.

## Transactions and limits

Work starts in a private directory on the destination filesystem when writable,
or in the user's state directory otherwise. Compression verifies the new archive
before publishing it. Input warnings are queued while other files continue;
retries rebuild the archive, and omissions require an explicit Skip decision and
appear in the completion report. Corrupt extraction never publishes partial
staging data over existing destination files.

The attention drawer shows a requested state until the job confirms a choice,
then keeps the same row visible with its result. Compression input Skip/Retry
choices are acknowledged immediately, including while the engine is busy or
paused; processing can remain paused. Skip shows a distinct icon and an explicit
confirmation that the original is kept. The summary counts accepted skips, and
the detail panel confirms when Skip similar covers current and later matching
issues in this job. Retry similar applies only once to currently queued items.
The final error summary cannot reopen a choice already accepted during that pass.
Skipped inputs stay excluded when another input triggers an archive rebuild,
including filenames containing wildcard characters or newlines. A failed retry
requires a new choice for its new issue revision.

Extraction validates member paths and link targets, unpacks into private staging,
and checks the final destination layout before Fusion's transfer worker publishes
the result. Linux application bundles can keep icon aliases such as
`.DirIcon → appicon.png → resources/icon.png`. Directory shortcuts can also
depend on other shortcuts. Fusion retries their containment checks as the
targets become available in staging.

When creating an archive or adding files, Fusion stores an absolute POSIX
symbolic link as a relative link when it can identify its target among the
selected entries. This works across selected folders and keeps the sender's
original links intact. The compression window and completion report flag links
that still need a sender-specific path or a dependency outside the archive.
The single-file gzip, xz and bzip2 formats store the selected file's contents
when you select it through a symbolic link.

For existing archives with a sender's full path, Fusion checks for an exact
archive-root path or a unique matching path inside the same project. If a
target is missing, ambiguous, or reached by going above the extraction root,
the extraction queue shows the link and its target. Choose **Skip** to
extract the other items, or **Cancel** to stop
before this archive is published. Selecting just an ordinary file also works
when another member has an unavailable target.

The transfer worker handles new destination folders, overwrite choices and
scoped administrator access for destination permissions. The archive parser
runs as the current user. For unreadable compression inputs, you can restore
access and retry or explicitly skip the affected items.

Original inputs are kept. Actual Unix sockets are automatically omitted before
counting inputs, without an attention row; ordinary files with a `.sock` suffix
are preserved. No
artificial archive/download/file-size limits are imposed. Disk space, memory,
filesystem and format restrictions still apply. Staging and verification require
additional disk space and time, especially for compressed tar files.

Split archive extraction is supported. Creating a split set with an already
existing base name requires a new name, preventing mixed old/new volume sets.
Extract split or non-updatable formats before editing their contents. Remote
URLs must first be copied to a local folder. Archive drops also require a local
destination; copy extracted files onward for remote locations. A drop keeps its
own selection even if the browser selection changes or the browser closes while
Fusion Files receives it. If the source archive changes during the drop or
extraction, the job stops before publishing. External Ark drag/drop remains
compatible if a user independently keeps Ark installed.

The destination's extraction request starts the job. The browser keeps that
handoff available briefly after Qt returns from a drag, including an
`IgnoreAction` result on Wayland; the compositor's drag result and KIO's request
can arrive independently. A drag with no destination request expires without
extracting anything. Qt retains ownership of the drag's MIME data until its
native transfer finishes.

## Validation

```sh
python3 config/hypr/archive_manager/test_archives.py -v
python3 config/hypr/archive_manager/test_additions.py -v
python3 config/hypr/archive_manager/test_decisions.py -v
QT_QPA_PLATFORM=offscreen python3 config/hypr/archive_manager/test_ui.py -v
QT_QPA_PLATFORM=offscreen python3 config/hypr/archive_manager/test_tree.py -v
dbus-run-session -- env FUSION_ARCHIVE_PRIVATE_BUS=1 QT_QPA_PLATFORM=offscreen \
  python3 config/hypr/archive_manager/test_remote.py -v
```

The archive compatibility job tests the shipped executable and an offline
rebuild on pushes and pull requests. It moves the source out of reach and
restores projects from current and older writers under a different account
path. It also checks the link text inside newly written archives.

These use disposable files and cover real format/method round trips, encryption,
split archives, filenames containing Unicode/newlines/wildcards, cancellation,
unreadable inputs, overwrites, malicious paths, new destination folders, GUI
password/queue handling and progress decisions across separate processes. Tree
checks cover implicit directories, parent indexes, paged children, search and
selection. Drop checks cover immutable handoffs, browser closure, cancellation,
changed archives, encrypted files and compressed tar selections.
They also exercise extraction requests arriving before and after the drag
returns, including `IgnoreAction`, and abandoned handoffs expiring without work.
Archive-edit checks delete four ZIP members without a replacement choice, verify
add/rename/delete saves and preserve concurrent edits at the save handoff. Transfer
checks also cover original-file changes immediately before publication.
Incoming-drop checks cover folder highlighting and expansion, background/root
targeting, nested and implicit folders, real ZIP merges, per-member Replace/Skip,
separate conflict queues, cancellation and concurrent archive changes. Nonlocal
and mixed URL payloads are rejected before starting an archive operation.

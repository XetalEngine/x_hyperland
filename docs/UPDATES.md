# Desktop updates

Hyper Fusion watches `XetalEngine/x_hyperland` on GitHub, branch **main**. Every new descendant commit on that branch is a desktop release. Publish tested changes there; use another branch for experiments.

## What users see

Desktop Updates opens at **772 × 758** pixels by default. You can resize the window and scroll through the release notes while keeping the actions in view.

The session updater shares one cached badge across all monitors. Each Waybar receives the current badge when it opens and receives another when the text, appearance or tooltip changes.

An animated **UPDATE** badge appears beside **Keys** when a newer commit is available. It stays completely hidden while the desktop is up to date or checking for updates, and remains visible while an update downloads or waits for the next login. Click it for installed/latest revisions, the commit message, a live update log, **Check now**, **Update!** and **Roll back**. Right-click the taskbar and check **Hide Update Ready** to hide the ready/restart notice across all monitors and future logins. New-update and error notices still appear, and update checks continue. Uncheck it to show the notice again. **Options → Desktop updates** hides all update notices; **Show all items** resets both choices. To manage updates while the badge is hidden, run `~/.config/hypr/scripts/desktop-updates.sh`.

Opening the window starts a fresh GitHub check. **Update!** stays hidden until that check succeeds and finds an available update; cached version information is labelled **Last seen**. **Check now** repeats the check. Offline failures and rate limits keep downloads unavailable, with the reason shown in the window. If an update is already being prepared, opening the window schedules its fresh check after preparation finishes.

Clicking **Update!** keeps one update request active while it checks the branch again, selects the newest commit, downloads, builds and validates it. A newer release published while the window was open replaces the earlier candidate. The button stays **Updating…** through the handoff from checking to downloading. A stale button or another window's check cannot turn that request into a check-only action or overwrite it. A failed check or a branch that is no longer ahead starts no download; its result stays visible. An already-prepared older release remains separate from the newly available version.

The main button changes from **Update!** to **Updating…**, then **Restart** once the update has finished building and validating. The log opens at its newest output and follows new lines, including when an update starts after you have been reading release notes. Refreshing those notes does not interrupt log following. Scrolling up in the log pauses following until you return to the bottom. Restart asks you to save your work and confirm, then uses the normal system restart request. If authorization or a shutdown inhibitor blocks it, the update remains ready and the button allows another attempt. Updates never restart the computer automatically.

If an older installation is missing packages required by a new release, the
incoming release opens Setup as part of the same requested update and lists
the missing commands/libraries in the log. Leave **Keep my existing desktop
and startup preferences** selected and review the install.
Setup requests administrator authentication when needed, installs the packages,
checks them again, then builds and installs the matching desktop. This also
works when Hyprland already has the correct version; no manual reinstall is
needed. The incoming installer can open Setup even when called by the older
`0.0.0.297-alpha` updater. Passive/background preparation never opens Setup or
installs packages. Cancellation and failed checks remain visible and do not
report a successful update without a completed profile.
Arch-family Setup uses its coordinated system package upgrade, so begin that
step when ready for package changes. Cancellation or failed dependency checks
do not activate an incomplete desktop.

This includes VPN editor support: the dependency check requires the full
OpenVPN, OpenConnect and L2TP GUI plugin packages. A service-only VPN package
does not satisfy the check. See the [Network and VPN guide](NETWORK.md).

![Desktop updates](screenshots/desktop-updates.png)

One session helper checks roughly every 15 minutes, with a short startup delay, and announces available releases. Downloads require **Update!**; the automatic-update checkbox and background-download behavior have been removed. Older saved automatic-update preferences are ignored. Requested updates merge new defaults with personal settings, build native components and validate the complete Hyprland configuration.

During update preparation, the incoming release also initializes standard user
folders for older accounts that never received an XDG directory configuration.
Desktop, Documents, Downloads and the other system-defined folders appear
without a logout or administrator prompt. Existing `user-dirs.dirs` files,
custom locations, unavailable mounts and `enabled=False` preferences are
preserved. Initialization runs as the desktop user, before preparing folder
shortcuts; it never creates folders on another mounted installation. A failure
is recorded in the update log without blocking the desktop update, and the
session retries initialization before starting Files on a subsequent login.

**Requested updates activate at the next Hyprland login, before the session helpers and native effects load.** No forced logout or compositor-plugin replacement occurs while you are working. The badge changes to **UPDATE READY** after preparation. You can choose **Restart** to finish, or let the update activate at a later login. A legacy update downloaded automatically by an older version requires an explicit **Restart** before activation. If a newer release appears while an older one is prepared, the refreshed window offers that newer release and identifies the prepared revision separately.

Each release declares its required compositor in `runtime/manifest.json`. A different installed version or source commit shows **SETUP REQUIRED**; after the fresh check, **Update!** opens the graphical Setup wizard for that release. Background checks never elevate privileges. This foreground wizard uses the release's signed Arch package or Fedora 44 RPM bundle, requests administrator authentication, builds and validates the matching desktop, and installs the merged profile in the same operation. **Restart** is offered afterward to start that pair together, and the restart reminder clears at the next login. The same path repairs a compositor mismatch even when the desktop source revision is already current.

## Keeping personal settings

The installer records the delivered revision, defaults and file ownership in `~/.config/hypr/.xetal-update.json`. The incoming release supplies application files; personal settings use the rules in `updates/file_policy.py`. Older installation records without ownership fields remain supported.

Git checkouts use their own commit. GitHub ZIP and tar downloads use `installer/source-revision.txt`, populated by Git's [`export-subst` archive attribute](https://git-scm.com/docs/gitattributes#Documentation/gitattributes.adoc-export-subst). Registration works offline and does not substitute the current GitHub head for an older download. If an old or incomplete archive has no revision, the installer stops before replacing the profile and asks for a fresh download. The update builder uses the same source identification and still rejects any revision that differs from the announced update.

- Shipped application code, scripts, build inputs, templates, assets and runtime manifests are replaced with the exact incoming versions and permissions. This also repairs modified or missing files when their upstream content has not changed. A copied standalone helper at a newly shipped path is replaced through the same transaction, without fingerprint exceptions or additional Git history lookups. Retired application files are removed, including modified copies, with originals in the rollback backup.
- Declared JSON preferences merge with new defaults; overlapping choices retain the user's value. When an older profile has no baseline for a preference file, existing values are retained and missing defaults are added.
- Hotkeys and other declared text settings use a three-way merge. Overlapping changes keep the local configuration and are reported in the update log. The resulting complete configuration must still pass validation before activation.
- Monitor arrangements, selected wallpapers, generated theme colors, personal taskbar CSS and the private Dolphin profile are retained.
- Launcher favorites, shortcut copies, taskbar pins, groups and window sizes belong to the recipient. Fresh-install defaults (My Computer, Kitty and Calculator) do not repin removed apps or replace those choices during an update. Fusion Files bookmarks, custom menu actions and view preferences remain in its private state directory.
- Unrelated files absent from both release inventories stay in place. Private state, caches and personal Dolphin data are excluded; temporary state created while building an update is never installed over the user's state. Settings retained from a retired preference file stay in place.
- The prepared plan records hashes. If settings change before login, activation stops and the update is prepared again.

The updater does not pull, reset, stash or rewrite a developer's clone. Its own exact-commit checkout lives in a private cache. A local build ahead of `main`, a rewritten branch or unrelated history does not trigger an automatic downgrade.

For direct development installs, finish by registering the delivered commit and its rendered defaults in `.xetal-update.json`, after validating the deployed files. Copying individual fixes without advancing that inventory leaves the checker comparing an older release and can produce a repeated UPDATE notice or merge failure. Do not mark the desktop current from a checkout's HEAD alone: verify the delivered profile first, preserve personal settings and keep a backup. The normal installer/update transaction maintains this record automatically.

After a completed manual deployment, use
`python3 installer/register-local.py --reference /path/to/rendered-release-profile`.
The reference must contain the
release's `.xetal-update.json` and rendered defaults, as a prepared update does.
This verifies the live configuration, required native outputs, every delivered
application file and executable permission before advancing the installed
revision. It installs no files or preferences. The prior inventory and update
status are saved under `updates/registrations/`; a redundant pending update for
that exact revision is cleared. Runtime repairs and explicit rollbacks are kept.
Partial deployments fail verification and retain their previous revision.

The badge also checks that a ready package and matching plan still exist. An
already-installed revision, an obsolete cached label, or a missing package does
not show UPDATE READY. A genuinely newer release remains available, and runtime
repairs can still require activation at the same source revision.

## Failure and recovery

Preparation works in a separate directory. A differing application file no longer blocks an update or needs a manual reinstall. Missing packages, failed builds, invalid configuration or files changed during preparation still leave the current desktop installed. Ordinary update preparation never runs `sudo` or changes system packages; missing dependencies offer foreground Setup, using the downloaded release's package recipes. The full dependency report remains in the update log instead of leaving the user with only the last missing command.

The RDP server's committed `Cargo.lock` is a required build input and survives
the update merge and installation. Temporary `.lock` files are still excluded.
This fixes the `cannot create the lock file ... --locked was passed` failure
when updating an older profile. After a repair is published, close the failed
Setup and use **Check now → Update!** to fetch it; **Retry** in the old Setup
window rebuilds the same downloaded release.

Source downloads and Git history checks share an exclusive process lock. Git
inherits that lock, so terminating its Python parent cannot allow another worker
to remove an active Git lock. After all workers exit or the computer restarts,
the next attempt clears abandoned Git locks and completes an interrupted cache
initialization automatically. Background Git maintenance is disabled for this
private cache. The `git-v2` cache is separate from older releases' unguarded
`repository.git`, which is left untouched even during an upgrade.

Desktop source downloads have no fixed size ceiling. Available storage determines
what can be downloaded and extracted; exact-commit verification and archive path
and entry-type checks still apply. A download or extraction failure leaves the
installed desktop in place.

An older installed updater cannot download its own repair if its legacy cache
is already blocked by `shallow.lock` or its old source-size limit. Install the
current `config/hypr/updates/github.py` into `~/.config/hypr/updates/github.py`,
keeping a backup of the previous file. Then select **Check now** and **Update!**.
New workers load the repaired downloader immediately; no logout, cache deletion,
or administrator authentication is needed.

Activation has a journal, per-file atomic writes and a backup of changed files. The next startup recovers an interrupted transaction. **Roll back** queues the previous completed version for next login. It refuses to overwrite files edited since that update; inspect the message before resolving any difference.

The required native Burn/Cube/Minimize ABI is checked by their builders. A missing adapter or failed build blocks the prepared desktop. Foreground Setup retains a signed copy of the previous compositor before replacement and restores it if preparation fails or is cancelled. A queued profile is checked against the installed compositor again at activation. On Fedora, the exact bundled library/tool/header versions are checked too, including during profile rollback; a changed runtime requires foreground Setup even if Hyprland itself has the same version and commit. Rollback refuses a backup requiring a different compositor; use that release's Setup to restore the matching pair. [Package pin and recovery details](INSTALLER.md).

## Theme preparation: Modern and Raw

On 6 December 2026, a reported `0.0.0.360` → `0.0.0.366` update stopped at
`theme/render_defaults.py`. Headless reproduction found that Xetal Modern
(`modern`) and Xetal Raw (`raw`) failed with `ModuleNotFoundError`; the other
32 designs passed. **The theme assets were present.** These two designs
intentionally have no `modern.py` or `raw.py`: their compositor defaults belong
to the shared backend. The renderer incorrectly imported every design ID as a
module, while live Settings already handled these exceptions. Earlier checks
of HP4 and Hollow Grove missed the problem because both have theme modules.

`installer/update.py::prepare()` renders a separate upstream profile with
`preserve_theme=True` before merging, building or activating it. Preserving the
recipient's Modern/Raw selection exposed the broken dispatch. This failure
occurred before installed desktop files were replaced. The screenshot's generic
“returned non-zero exit status 1” identified the failed step, not its Python
cause; do not assume every renderer exit has this same cause.

Keep these requirements when changing themes, installation or updates:

- Both live Apply and the headless renderer call
  [`backend.compositor_defaults(colors, design)`](../config/hypr/theme/backend.py).
  It supplies Modern's defaults, returns no compositor overrides for Raw, and
  delegates other known designs to their modules. Do not reintroduce an
  unconditional design-module import in
  [`render_defaults.py`](../config/hypr/theme/render_defaults.py), add dummy
  Modern/Raw modules, or reset the user's theme to work around an error.
- Raw rendering retains `theme/hyprlock-raw.conf` and
  `theme/startup-raw.conf` as the lock-screen and startup-terminal templates.
  Updates retain `preserve_theme=True` and personal settings. Fresh rendering
  initializes effect defaults with `--effect-defaults`; updates do not.
- [`installer/install.py::render()`](../installer/install.py) must preserve the
  renderer's stderr/stdout diagnostic in `Theme preparation failed`. Do not
  replace it with only a `CalledProcessError` command summary. Inspect the
  underlying traceback in `~/.local/state/xetal-hyprland/updates/update.log`.

Run this regression suite from repository root:

```bash
python3 -m unittest discover -s tests -p test_theme_rendering.py -v
```

[`tests/test_theme_rendering.py`](../tests/test_theme_rendering.py) reads the
complete `DESIGNS` catalog and runs the real CLI renderer in disposable profiles:
every design × dark/light/contrast × fresh/update. At the repair this meant
**204 render cases across 34 themes**, inside three unittest methods, plus
installer checks for preserved Modern/Raw settings and surfaced diagnostics.
Keep discovery catalog-driven as themes are added; do not freeze it to 34 or
mock successful rendering. The standalone renderer writes into its profile:
do not run it against `~/.config/hypr/` just to test it.

The suite must work without a desktop session or installed Hyprland. The live
ISO uses Openbox before the target compositor is installed. Its fixture mocks
only `install.hypr_compat.uses_lua` to select this release's entry format;
runtime detection has separate tests. An initial ISO guest check exposed this
fixture dependency and was corrected. Do not install/start Hyprland to make
these tests pass, or weaken production runtime checks. The renderer, imports
and palette generation remain real; only the diagnostic test injects a failure.
The suite also passes with `PATH=/nonexistent /usr/bin/python3 -S -m unittest
discover -s tests -p test_theme_rendering.py -v`.

The `theme-rendering` job in
[`installer-compatibility.yml`](../.github/workflows/installer-compatibility.yml)
runs this suite. CustomArchIso's `build.py` and ISO Studio's
`studio/engine/build.py` also require and run the bundled suite before packaging
each edition, recording `theme_preparation.passed` in the image manifest. Keep
these gates: missing or failing tests must stop the build. Before delivering a
release, repeat the suite from shipped source in **both booted final ISOs**;
host-only success is insufficient. Record results and limitations in
[validation](VALIDATION.md#modernraw-theme-preparation--6-december-2026).

## Files and session ownership

| Location | Purpose |
| --- | --- |
| `~/.config/hypr/updates/` | Checker, update UI and merge/transaction engine |
| `~/.config/hypr/.xetal-update.json` | Installed commit and delivered defaults |
| `~/.local/state/xetal-hyprland/updates/` | Settings, cached status, logs, prepared update and rollback backups |
| `~/.cache/xetal-hyprland/updates/` | Exact Git source downloads |

One daemon belongs to the running Hyprland instance; each taskbar reads its cached status. Compositor shutdown closes its socket and stops its owned network/build child processes, including detached compiler descendants. No persistent systemd service, global environment change or other desktop's settings are involved.

Public repositories use GitHub's conditional API requests, cached commit information and rate-limit backoff. Before public release, the private repository can use Git's existing credential helper; the updater never reads or stores tokens itself. Without repository access, checking reports the problem and leaves the desktop unchanged.

## Maintainer checks

The release label lives in `config/hypr/VERSION`, starting at
`0.0.0.199-alpha`. The fourth number advances automatically for each commit,
including an amended commit. Commit hashes still identify, compare and verify
updates; the version is also saved in installation records and restored on rollback.
Old, unnumbered installations continue to display their commit hash.

Enable automatic numbering once in each maintainer checkout:

```bash
python3 tools/version.py --install-hooks
```

The tracked [Git commit hooks](https://git-scm.com/docs/githooks#_pre_commit)
stamp and stage only `VERSION` alongside your changes. Failed commit retries
reuse the same number. Merge commits advance past both parents, and shallow
clones use the recorded build number. Create merge commits using
`git merge --no-ff --no-commit <branch>` followed by `git commit`, so Git runs the
commit hook. ZIP/tar downloads contain the committed
version and need no network access to identify it. Setup and Desktop Updates
display that label; hover over the updater's version line for full commit hashes.
The GitHub check rejects a non-advancing release number if hooks were bypassed.
To change the release series or channel later, edit and stage `VERSION`; the
hook preserves those choices while advancing the build number.

```bash
(cd config/hypr/updates && QT_QPA_PLATFORM=offscreen python3 -m unittest discover -v)
python3 -m unittest discover -s tests -v
./tests/run-desktop-tests.sh
```

The updater tests cover application-file replacement, overlapping preferences, source integrity, interrupted writes, rollback, rate limits, commit ancestry, singleton ownership, logout cleanup and all three theme palettes. A disposable profile based on release `2f75086` with unregistered and modified helpers also completed a full native build, complete configuration validation, activation using that older release's transaction engine, and rollback to the original files.

When adding an editable settings file, declare it in `updates/file_policy.py`; files supplied by a release otherwise belong to the application. Keep personal values in these settings or private state directories rather than editing application source. Replacement tests cover multiple unknown helper collisions, modified code, restored executable permissions, removed application files, missing baselines, rollback originals, disk failures and concurrent edits.

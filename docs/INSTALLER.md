# Hyper Fusion Setup

**Compatible and supported distributions: Arch Linux and CachyOS only.** Both have been confirmed working in current installation testing. **Support for Manjaro, Fedora and Debian has been dropped.** Their legacy installer code and historical notes do not imply maintained support. See the [current support policy](../README.md#supported-distributions).

Run `./x_hyperinstall.sh` from a complete checkout or extracted GitHub ZIP as your regular desktop user. It opens the GTK 3 wizard, using the same lightweight GTK approach as the Echo Linux installer. Welcome, setup choices, review, progress/details and completion all remain in one window. An existing registered Xetal desktop selects the settings-preserving update flow automatically. `--cli` opens the terminal flow; existing command-line options such as `--check`, `--prepare` and `--yes` retain their terminal behavior.

For an existing desktop, **Keep my existing desktop and startup preferences** starts checked. Uncheck it to install the current desktop and startup defaults instead. The Review page shows the selected behavior, and the existing profile is backed up before replacement in either case.

Fresh installs and resets use **Midnight Transit** in dark mode, the **BMW S1000RR HP4** Waybar, **Prison Break** system icons, Enamel cursors and the Stack task switcher. File transfers use **Xetal Raw** with the gold accent `#9D803B`. **Midnight Concourse** is the default wallpaper. Connected monitors receive the Midnight Transit artwork in screen order. Updates keep existing appearance choices.
XMusic uses its own window controls: the extra KDE-mode title bar starts disabled.
It can be enabled for XMusic in **Window controls → Add a title bar above the app**.
Fresh installs always open Welcome at login, including its live `fusion-check`
panel. Disable **Show this dashboard at login** in Welcome after signing in if
desired. Fresh Start menus show the desktop wallpaper across all themes. Window
defaults are 10 px corners, 2 px borders, `5 5 5 5` inner/outer gaps, border-drag
resizing off, animations/blur/shadows on, and focused/unfocused opacity at 1.00.

HDR starts off. Fullscreen videos do not automatically change a display to HDR.
In **Fusion Settings → Displays & arrangement**, select a screen, choose its
**HDR** mode, then **Apply & preview → Keep changes**. HDR stays on until changed;
SDR brightness and saturation adjust normal apps while HDR is on. The preview
restores the previous display settings after 20 seconds unless confirmed.
Updates preserve saved display layouts and explicit per-display color choices.

Dolphin Places are generated for the recipient: Home, existing standard XDG folders, Trash and Network. Drives are discovered on that computer. Developer bookmarks, history and Dolphin runtime data are excluded from both Git and installer copies. Updates keep the recipient's own Places; a fresh/default install generates a clean list.

Dolphin starts with Hyper Fusion's dark colors on a fresh install. Its private `dolphinrc` explicitly selects the bundled `HyperFusion` scheme, so KDE's color-scheme manager cannot fall back to a light theme outside Plasma. That scheme follows the selected Hyper Fusion palette when Dolphin opens; choosing a different scheme in Dolphin remains respected. The standard Dolphin launcher in the Hyprland application directory also uses this private profile. Shared KDE/Plasma settings are untouched. [KDE color-scheme manager behavior](https://api.kde.org/kcolorschememanager.html).

The launcher starts with My Computer, Kitty and the bundled Calculator as its supplied favorites. My Computer opens Fusion Files at This PC. Setup generates clean favorites, shortcut overrides and taskbar pins even if its source checkout has been used as a desktop. Saved favorite layouts, floating sizes and imported shortcut icons are excluded from the payload. The recipient's KDE favorites remain available through read-only discovery. Updates preserve existing launcher choices instead of applying these fresh-install defaults again.

The programmer calculator ships as Python source and SVG assets under `calculator/`, using the PyQt6 dependency already installed for the desktop. Its Hyprland-only application entry has no dependency on CachyOsTools aliases, a developer home path or a separate calculator installation. It opens floating and centered; DEC/HEX and live-result preferences stay in `calculator/state/preferences.ini`, which is excluded from release payloads and updates.

Dolphin's bottom terminal opens by default and uses Konsole's embedded component, which Setup installs and checks. Kitty remains the standalone terminal, including Dolphin's external-terminal action. The embedded terminal uses a private profile whose colors follow the Hyprland Kitty theme when Dolphin is opened; shared KDE/Konsole preferences are not changed. F4 hides or shows the panel, and Dolphin remembers subsequent layout changes.

Fresh profiles show **Places** on the left and hide the redundant **Folders** tree. Existing saved layouts are preserved; F7 hides or shows Folders. The dashboard's taskbar entry reads **Welcome**, without icons for its four companion windows. Super+D continues to open or hide all four together.

During installation, the forward button is disabled, gray and labeled **Installing…**. It becomes **Finish** after success, or **Retry** if setup stops.

Run `fusion-check` inside Hyprland to see which native plugins loaded and respond.
Foreground Setup installs and verifies `/usr/local/bin/fusion-check`. Fusion's
Bash, Zsh and Fish terminals also provide the command from the installed profile
when no command with that name is available, including after a background update
or when the shell omits `/usr/local/bin` from its search path. Existing user aliases
and commands take precedence. This does not change `PATH`, Hyprland environment
directives, or the user's shell startup files. Already-open terminals can run
`/usr/bin/python3 "$HOME/.config/hypr/runtime/plugin_health.py"` directly.

Python and GTK 3 can be bootstrapped from Arch, Fedora or Debian packages if missing. The wizard itself does not need PyQt or PyGObject before starting. On Debian 13, graphical Setup uses the desktop's administrator dialog through `pkexec` when available, with a root-password fallback for accounts without sudo access. Existing sudo-authorized users can use a separate password window through `sudo -A`. Passwords go only to the authentication tool and are never included in the installation log. Details are saved to `~/.local/state/xetal-hyprland/setup.log`.

Minimal installations do not need sudo preinstalled: Setup can use an existing graphical `pkexec` agent or normal `su` authentication with the system root password. It keeps that working authentication method through installation and recovery, even after the sudo package arrives. The Python bootstrap also supports `su`. On Arch-family systems the prerequisite prompt explicitly includes a full package upgrade; signing keys are refreshed first, preventing a partial Python/GTK library upgrade on an older base. A locked root account still needs an authorized administrator authentication method; Setup never resets passwords or disables authentication.

## Tested compositor

`config/hypr/runtime/manifest.json` selects Hyprland **0.57.2**, commit `11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`, official Arch package **0.57.2-1** for x86-64. Arch Linux and CachyOS use this supported runtime; legacy distribution overrides are unsupported. Setup compares both version and commit. The unmodified Arch package (51.6 MB) and detached signature are included in `installer/packages/arch/`. Setup prefers the bundle, reuses verified pacman cache files, and falls back to the official Arch Linux Archive. Both recorded SHA-256 hashes and the package signature are checked. Other dependencies may still need downloads.

The package operation retains pacman's dependency and conflict checks. The [Arch runtime manifest](../config/hypr/runtime/arch.json) includes twelve signed packages totaling 54.5 MB. A temporary local repository selects that complete runtime while a coordinated full upgrade fetches other dependencies from the user's configured repositories. Unsigned local builds, including converted `.deb` applications that share a repository package name, are preserved during this transaction; their dependencies must still resolve. Mandatory runtime packages remain subject to the exact ABI contract. Neither the temporary repository nor local-application holds are added to the persistent configuration.

Setup refreshes the installed distro signing-key packages before the main transaction, so an old keyring does not reject today's valid package signatures. Verification stays enabled. If that upgrade changes Python's major/minor version, the worker restarts with the new interpreter while preserving its arguments and runtime recovery record.

On Arch, **automatic package rollback is optional and off by default**. Setup
still backs up desktop settings and checks the complete forward package
transaction, signatures and matching runtime. With package rollback off, it
does not fetch historical packages; old-package 404s or archive timeouts cannot
block this path. If a later step fails, system package repair may be manual.
The matching new desktop is retained if sign-in setup fails after activation;
the old desktop is not automatically restored against the upgraded compositor.

Enable **Download old system packages for automatic rollback** in Setup, or
pass `--package-rollback` to the CLI installer/update worker, to save and verify
all replaced packages and rehearse the complete reverse transaction. The option
warns that historical packages may return 404 and block the update. Missing
downloads are listed in a dialog with **Retry downloads**, **Cancel
installation**, and **Continue without package rollback**. Closing it cancels;
`--yes` does not accept a missing-recovery waiver. Signature/identity failures,
dependency conflicts and disk errors still stop Setup.

Opted-in recovery downloads retry transient failures up to three times per
source, with a 90-second socket timeout. Incomplete transfers are discarded.
Retrying Setup reuses completed archives from earlier attempts and verifies
them again. A decision to continue without rollback is saved in the root-owned
transaction record, survives a Python upgrade, and never triggers a partial
automatic downgrade. The `--prepare` review-only mode always requires complete
package recovery so it can leave the installed runtime unchanged.

On Arch, `/etc/pacman.d/xetal-hyprland.conf` holds all twelve matching runtime packages through pacman's documented [IgnorePkg and Include settings](https://man.archlinux.org/man/pacman.conf.5.en). Other repository settings and holds are preserved. Setup builds the included native sources on the recipient computer, using all available CPU threads for the Control Panel. Cube, Burn and Minimize builds are required, and the complete configuration is checked before and after compilation. KVM runtime binaries remain separate downloads inside KVM Settings.

<a id="fedora-44"></a>

## Fedora 44 — support dropped

The following describes the legacy implementation and earlier testing. Fedora is no longer a supported distribution.

Mutable **Fedora 44 x86-64**, including KDE and Workstation installations, has a native RPM path selected from `/etc/os-release`. It retains the 0.56.2 commit `efb50993780079460b0cbed1363e2166a2de1d9f` during the Arch migration. Other Fedora releases, derivatives and immutable OSTree variants are not covered by this bundle.

[`runtime/fedora-44.json`](../config/hypr/runtime/fedora-44.json) pins 19 unmodified signed packages from **giperborey/Hyprland on Fedora COPR**. The runtime totals **55,923,257 bytes (55.9 MB)**. Matching Hyprland and Hyprlang source RPMs add 55.4 MB separately for the bundled LGPL components. Every individual file is below GitHub's 100 MB limit; actual RPMs, not LFS pointers, are included in Download ZIP. Other desktop/build dependencies still download from the recipient's configured Fedora repositories. [Bundle provenance, key and licenses](../installer/packages/fedora-44/README.md).

Setup checks SHA-256 hashes, RPM identities, and signatures against an isolated key database containing only the pinned COPR key. It then imports that verified public key into RPM's trust database and uses normal DNF signature/dependency checks. No COPR repository is added or enabled. A read-only DNF resolution precedes package changes. The privileged helper stores and checks the resolved transaction before replay, including copies of the verified local RPMs; it does not use `--allowerasing`, `--nodeps`, or `--nogpgcheck`.

The bundle's compositor, libraries, tools and headers receive exact version/architecture locks in a marked section of `/etc/dnf/versionlock.toml`. Unrelated locks are preserved; overlapping user-owned locks require review. This keeps native effects paired with their libraries. Standard desktop packages remain managed normally. Fedora's package recipe includes PyQt6, the dark Papirus icons, shader/input development headers and its authentication agent. The session launches the agent as an owned child process; it does not enable its systemd service. Fedora's stock Kitty 0.47.1 is accepted after testing the three animated dashboard terminals.

Before replacing a bundled component, Setup saves its exact signed installed RPM from the package cache, an earlier Setup record, or configured repositories. If it cannot obtain that exact recovery RPM, it stops before replacing packages. On failure or cancellation it restores the old bundled components and locks, or removes the bundle if none was previously installed. Standard dependency packages remain installed. Recovery refuses external runtime changes and any resolved removal of unrelated applications. Records live in `/var/lib/xetal-hyprland/fedora-runtime/`; manual recovery uses `sudo python3 installer/system_fedora_runtime.py --restore RECORD`.

A disposable Fedora 44 test environment completed package signature/dependency checks, the complete native desktop build, configuration validation, Kitty dashboard rendering, successful runtime rollback, a real 0.57 → 0.56.2 downgrade with exact 0.57 recovery, DNF lock-file rewrites, and recovery from an injected post-install failure. The Fedora CI job repeats installation, builds and recovery. These checks do not replace a graphical VM login or tests of each GPU/driver combination.

<a id="debian-13"></a>

## Debian 13 — support dropped

The following describes the legacy implementation and earlier testing. Debian is no longer a supported distribution.

**Debian 13 (trixie) amd64** has a native DEB path selected from `/etc/os-release`. The [runtime ZIP](../installer/packages/debian-13/README.md) contains 52 packages totaling **22.3 MB**: Hyprland 0.56.2, matching headers/libraries, Waybar 0.15, Kitty 0.48.2 and SDL3 3.4.18. Corresponding sources and a rebuild helper are included separately; every individual archive is below 100 MB. Ubuntu, Debian 12/14 and derivatives are not accepted by this bundle.

Debian installations can have a separate root account and a desktop user without
sudo access. Graphical Setup uses the existing desktop authentication agent via
[`pkexec`](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html)
for package operations, recovery and account setup. Authenticate using the account
named in that dialog; it may require the root password. A desktop user's password
alone cannot authorize administrative changes if that account lacks permission.

After dependencies are ready, foreground Setup automatically adds the installing
local desktop user to Debian's standard `sudo` group if needed, preserving all
existing groups. The privileged helper identifies the user from the authentication
tool, and verifies the membership after changing it. Setup continues immediately
using administrator authentication; other applications pick up the group at the
next sign-in. Existing members are left unchanged. This persistent account setup
is limited to Debian 13; checks, review-only builds, `--skip-packages` and background
updates do not enroll accounts. It is retained if a later desktop build fails,
just like ordinary dependency packages. No sudoers or PolicyKit rules are changed,
and no passwordless access is granted. See
[Debian's account and group instructions](https://www.debian.org/doc/manuals/debian-reference/ch01.en.html#_permissions_for_groups_of_users_group).

Keep running Setup as the desktop user; only system operations run as root.
If `pkexec` is missing, sessions with active Debian `sudo` membership use their
user password. For a user without sudo access, graphical Setup instead opens a clearly
labeled **root password** dialog before the first APT operation. It submits that
password to Debian's normal [`su`/PAM authentication](https://manpages.debian.org/trixie/util-linux/su.1.en.html)
through a private terminal with password echo disabled. The password is never
passed in a command argument, environment variable, file or installation log.
Cancelling stops the operation, and a wrong password cannot run the command.
The same authentication path remains available through package installation,
account setup and recovery, even if those packages install `pkexec` during Setup.
This requires the root password chosen during Debian installation; it does not
reset or bypass authentication. Terminal Setup uses sudo when available, with a
root-password fallback when sudo is absent.
Authentication denial or cancellation is reported separately from package
repository failures.

After installation, Setup verifies Hyprland's version and source commit as the
authenticated desktop user. This works with sudo, [PolicyKit's invoking-user identity](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html#pkexec-security-notes),
and the Debian root-password fallback. A failed version command reports its
actual diagnostic instead of labelling an installed compositor as missing.

Setup also includes installed system-tool directories in its own command search
path. Debian desktop sessions can omit `/usr/sbin`, which otherwise makes
installed tools such as `dmidecode`, `fsck.fat`, `losetup` and `modinfo` appear
missing. The same lookup applies to Hyprland's launched desktop tools, including
KVM Settings. Existing command overrides keep priority; this does not edit shell
profiles or shared desktop settings.

The bundle combines documented local Debian 13 backports with unmodified trixie-backports packages. These local builds are not official Debian binary releases. Setup verifies the trusted release manifest's SHA-256 hashes, archive contents and DEB identities before passing root-owned copies to APT. Ordinary dependencies still come from configured Debian repositories with normal APT authentication. No testing/backports repository is enabled on the recipient's machine.

Foreground installation and runtime updates prepare Debian's package sources
and refresh its lists before resolving dependencies. On DVD-only installations,
Setup disables active CD-ROM entries in both `.list` and `.sources` files and
adds the [official Debian 13 online repositories](https://www.debian.org/releases/trixie/release-notes/upgrading.en.html#adding-apt-internet-sources)
for `trixie`, `trixie-updates` and `trixie-security`, using the Debian archive
keyring. Existing base mirrors, third-party sources and disabled entries are
preserved. If a security or updates mirror already exists, it is not duplicated.

Setup first verifies the proposed sources with an authenticated APT refresh.
Network or repository errors stop setup without changing the original source
files or any packages. Successful changes are saved after backing up the original
files under `/var/lib/xetal-hyprland/apt-sources/`; the backup's `record.json`
identifies new files and records original permissions. Repeating Setup does not
add duplicate repositories. An Internet connection is required for downloads.
The [DVD-only regression test](../tests/debian_sources_container.py) reproduces
the installation-media error and verifies repair, dependency resolution, retries
and failed-refresh behavior with real APT in a disposable Debian container.

Setup resolves the full transaction without removing existing applications, saves exact previous packages and downloads dependencies before installation. It records recovery under `/var/lib/xetal-hyprland/debian-runtime/`. Dedicated version pins in `/etc/apt/preferences.d/xetal-hyprland` keep the compositor and its native libraries/headers together. Other preferences and package holds are preserved. If a previous package is unavailable for recovery, installation stops before changes.

Recovery restores replaced versions and the old pins. It removes newly introduced runtime packages and their newly introduced dependants when needed, while retaining ordinary dependencies such as system services. It refuses to remove pre-existing applications or overwrite externally changed package versions or pins. Manual recovery uses `sudo python3 installer/system_debian_runtime.py --restore RECORD`.

The native runtime has passed installation from a clean Debian root using standard repositories, a complete desktop build with all three effects, full configuration validation, rollback that preserves pre-existing packages, and recovery from a forced failure after a real compositor installation. The existing QEMU binary starts unchanged with the bundled SDL3 backport; EDK II firmware remains unchanged. Graphical VM login, VM launches and GPU passthrough require separate testing. The Debian CI job repeats native installation, builds and recovery on a fresh container.

## Cancellation and recovery

Before replacing installed Arch packages, Setup rehearses the full upgrade in a disposable package database with an empty filesystem root and scriptlets disabled. Package rollback is off by default. When enabled, Setup saves exact signed archives for every changed or replaced installed package, including ordinary libraries such as OpenSSL and libjxl, then rehearses their restoration with dependency checks enabled. Unavailable downloads open the recovery choice; incompatible recovery still stops before the live transaction. Root-owned records under `/var/lib/xetal-hyprland/arch-runtime/` contain the original package configuration, holds, inventories, and whether package rollback is available, plus saved archives and hashes when enabled. The existing Hyprland profile is separately backed up before replacement.

**Stop after this step** waits for the current package transaction or build command to finish. When available, Arch package recovery restores all upgraded versions and removes newly introduced packages in one dependency-checked libalpm transaction, then verifies the complete previous inventory. This also handles compatibility-library file ownership changes such as `openssl-3`. Recovery refuses to overwrite later external changes. With package rollback disabled, cancellation or failure after package changes does not undo those changes; rerunning Setup or manual repair may be necessary. Recovery does not restore application data or undo arbitrary package-script migrations; it is not a filesystem snapshot. Older recovery records retain their original behavior. Debian recovery also removes newly introduced dependants when restoring its runtime. A successful install leaves the matching runtime held and the profile ready for the next login. The current graphical session is never forcibly restarted.

For manual Arch runtime recovery when package rollback was enabled and completed, use `sudo python3 installer/system_arch_runtime.py --restore /var/lib/xetal-hyprland/arch-runtime/RECORD`, replacing `RECORD` with the printed backup name. A record marked as unavailable refuses package restoration instead of attempting a partial downgrade. Older compositor-only records still use `installer/system_runtime.py --restore /var/lib/xetal-hyprland/runtime/RECORD`. Both verify saved packages and refuse to overwrite packages changed by another operation. Restore the associated desktop profile using the installer backup command printed at completion. Profile restoration refuses a declared compositor mismatch.

## Future version changes

Theme preparation is shared by fresh installs and updates. Before changing
theme dispatch, profile rendering or source packaging, read
[the Modern/Raw incident and rendering contract](UPDATES.md#theme-preparation-modern-and-raw).
Modern and Raw intentionally have no separate theme modules; use
`backend.compositor_defaults()` in both live and headless rendering. Preserve
Raw templates and the recipient's theme during updates.

Require `python3 -m unittest discover -s tests -p test_theme_rendering.py -v`
from repository root. Keep this complete-catalog suite runnable without an
installed compositor, and retain both ISO builders' packaging gates. Repeat it
inside the final online and offline ISO guests before delivery. A default-theme
install or successful live theme switch alone does not cover these paths.

Update the runtime manifest only after validating the new compositor, native effect adapters and complete desktop together. Keep the package/signature hashes and commit in agreement. The updater compares the incoming requirement before building and again before activation. A system package change goes through foreground Setup; ordinary background updates continue without sudo. A compositor upgrade or downgrade therefore carries the matching profile and rebuilt plugins with it.

Automatic compositor installation is supported on **Arch Linux and CachyOS x86-64 only**. Retained installer paths for other distributions are unsupported. Pinning Hyprland does not pin the complete operating system; dependency checks and native builds remain necessary on every recipient machine.
## Optional Fusion sign-in

The **Use Fusion sign-in at boot instead of my current login screen** checkbox is off by default on a new install. Leaving it off does not change system login services, PAM, SDDM, GDM or LightDM. Updates keep the existing choice. Welcome's own startup preference is independent.

An always-visible note above the checkbox states **Tested on Arch with SDDM only**, including before the option is selected.

When selected, Setup shows a warning **below that checkbox**, including the changed paths, backup directory, recovery command and a request to **take a picture of the screen for safety**. The options page scrolls so the entire warning is accessible on small displays.

Fusion runs its sign-in UI in a dedicated, unprivileged Hyprland greeter session. `greetd` authenticates the selected account with the distribution's PAM stack and then starts that account's selected desktop. The user's desktop, startup applications and optional Welcome dashboard do not run before authentication. There is no automatic login into a person's desktop behind the password field. Passwords are sent only to greetd's Unix socket and are never written to disk or logs.

Installed sessions are discovered from `/usr/share/wayland-sessions/*.desktop` and `/usr/share/xsessions/*.desktop`. Hyprland, KDE Plasma, XFCE and other installed desktops retain their own session commands. Wayland sessions start directly; X11 sessions use `startx` on the authenticated user's console. The greeter remembers the selected desktop separately for each account. PAM also unlocks GNOME Keyring and an installed KDE Wallet PAM module with the login password.

**Power** at the top right offers **Restart…** and **Shut down…**, each with a
confirmation whose default is Cancel. The greeter asks logind asynchronously and
keeps sign-in usable if the request fails. Other sessions and shutdown inhibitors
remain subject to system policy; there are no forced shutdowns or passwordless
shell commands. Design previews never send power requests. A dedicated polkit
rule permits only the two ordinary power actions for the local, active
`fusion-greeter` account.

The desktop and Fusion sign-in profiles set `ecosystem:no_update_news = true`
to suppress Hyprland's release-notes window after compositor upgrades. The Lua
renderer supplies this default when the updater preserves an older personal
`hyprland.conf`.

The dedicated login compositor uses the same ABI-checked startup-notice adapter
as the pinned Hyprland desktop. Setup installs its own root-owned copy and
validates the greeter configuration as `fusion-greeter`, using a private runtime
directory even when Setup runs from a TTY. Hyprland 0.57 uses generated
`hyprland.lua` and its Lua exit command; 0.56 retains `hyprland.conf` and its
legacy exit command. The legacy configuration remains the source for keyboard
and other administrator settings. Configuration errors remain visible, including
the compositor's actual diagnostic output when validation fails.

The four themes, Dark/Light/High contrast modes, and GIF/PNG/JPG account images come from each person's Fusion profile. Public copies of account artwork are kept in `/var/lib/xetal-fusion-login/profiles/<uid>/`; the greeter does not need access to private home directories. Applying a Fusion theme refreshes those copies without administrator access.

Before changing settings, Setup creates a dated, root-only backup under **`/var/lib/xetal-fusion-login/backups/`**. The backup records original contents, modes, owners, symbolic links and paths that did not previously exist. Relevant paths are:

- `/etc/xetal-fusion-login/greetd.toml`, `hyprland.conf` and generated `hyprland.lua`.
- `/etc/pam.d/greetd` and existing `/etc/greetd/config.toml`.
- `/etc/polkit-1/rules.d/49-xetal-fusion-login.rules` (the scoped power-action rule).
- `/etc/X11/default-display-manager`, if supplied by the distribution.
- `/etc/systemd/system/xetal-fusion-login.service`, `display-manager.service`, `default.target`, and affected service enablement links.
- `/usr/local/lib/xetal-fusion-login/` (the system-owned greeter code).
- When migrating the earlier VM setup: `/etc/systemd/system/getty@tty1.service.d/99-xetal-autologin.conf` and the marked Fusion autostart block in the installing user's `~/.zprofile`.
- A temporary `/run/systemd/system/greetd.service` installation guard, restored immediately after package installation.

Only opting in installs the additional greetd/keyring/X11 helpers and creates the `fusion-greeter` system account. It enables `xetal-fusion-login.service` for the **next boot**, sets `graphical.target`, and disables the previous login manager without stopping the current session. A setup failure restores the backed-up configuration automatically. Installed packages and the dedicated system account remain available after recovery.

If sign-in fails after reboot, press **Ctrl+Alt+F2**, log in normally and run:

```bash
sudo /usr/local/lib/xetal-fusion-login/system_setup.py --restore original
sudo systemctl reboot
```

The original backup remains available across later Fusion sign-in updates. A specific dated backup can also be supplied to `--restore`. Unchecking the option in a later foreground Setup restores the original login configuration. Neither choosing another desktop nor disabling the Welcome dashboard changes this opt-in setting.

Foreground Setup migrates an already-enabled Fusion greeter when the compositor
or its adapter changes, including when no new login-screen choice is supplied.
It backs up and updates the greeter's own plugin, configuration and exit command
before completing the coordinated upgrade. It preserves the original recovery
backup and existing keyboard settings. A failed greeter refresh restores its
files; a failed coordinated update restores the previous desktop before
package recovery when that recovery is available. With package rollback
disabled, the new matching desktop and old settings backup are kept instead.
The current session is not restarted.

A disabled greeter stays disabled. An already-matching greeter does not request
another administrator authentication solely for a runtime refresh. For a full
greeter UI update, run foreground Setup with **Use Fusion sign-in at boot**
selected. Ordinary background profile updates do not replace system-owned files.

### Existing KDE wallets

Setup and desktop updates include an automatic wallet startup check. It runs
after HyperFusion has its Wayland display and before desktop clients and startup
applications. An installed, enabled KWallet is initialized when the user already
has a KDE wallet, a pending KWallet PAM login, or a running KWallet service.
The helper completes the distribution's `pam_kwallet_init` handoff, then starts
the installed KWallet 5/6 service if necessary. On newer KDE installations it
starts the `ksecretd` backend before the compatibility frontend.

An already-running Secret Service is preserved. The check respects a disabled
KWallet and does not install KDE, change browser storage flags, copy passwords,
rewrite wallet configuration, or change another desktop's autostart. Missing
helpers, unavailable D-Bus and startup timeouts are nonfatal. Automatic unlocking
still requires the distribution's PAM integration and a compatible wallet;
otherwise an application can prompt to unlock the existing wallet normally.

Fusion sign-in defers keyring startup for HyperFusion and Plasma until their
graphical sessions are ready. Fresh Fusion accounts without an existing KDE
wallet keep the GNOME Keyring fallback. When Fusion sign-in is explicitly
installed, Setup detects an existing KWallet PAM module and the newer
`ksecretd` binary for its optional greetd hooks, preserving an explicit daemon
choice. Other display managers' PAM configuration stays unchanged. Updating
the system-owned Fusion sign-in launcher requires foreground Setup with
**Use Fusion sign-in at boot** selected; ordinary profile updates include the
session helper but do not replace system-owned login files.

### Screen-sharing portal readiness

At login, the session checks that the desktop portal exposes monitor sharing
before launching startup applications. A portal activated earlier from a TTY
can retain an empty desktop environment even after Hyprland has published the
correct session information. Fusion starts the matching capture backend and
repairs that verified service activation. It preserves healthy portals and
owners belonging to another desktop, without editing shared activation variables
or service configuration. The result is recorded in the current Hyprland
instance's `portal-session.json`, with diagnostics in `portal-session.log`.

To repeat the check inside a Fusion desktop, without sudo:

```bash
python3 ~/.config/hypr/scripts/portal-session.py
```

An application that already fell back to X11 capture may need to be fully closed
and reopened after portal recovery. In Echo, that fallback can capture individual
XWayland apps while whole-monitor images remain black. No reboot or application
reinstallation is needed for this portal startup issue.

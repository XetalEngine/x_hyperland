# KVM Settings

Open **Apps → KVM**, between Control Panel and Fusion Settings. The chip icon opens a centered, floating 1820 × 920 window, reduced when necessary to fit the screen. It follows the active desktop colors, controls and dialogs; maximize and restore remain available. Clicking KVM again focuses the existing window. Clicking X saves the setup and closes immediately, without a confirmation. Unapplied OpenCore edits are retained as a draft; closing never applies boot-file changes. A component install already in progress finishes in the background. Dialogs remain compact. It closes with the Hyprland session.

The integrated editor retains vmstart_2's Windows and Apple profiles: Single GPU, Virtual GPU, Dual GPU, CPU pinning and features, memory, disks, PCI/USB, machine/network, SMBIOS, TPM, Mac/OpenCore, boot arguments, launch hooks, command preview and saved presets. The original development checkout is not used at runtime.

## Layout and navigation

The November layout refresh makes Single GPU, CPU pinning, Memory, SMBIOS
identity, Machine & network and PCI/USB more compact at the default window size.
Guest RAM and Backend options align with Hugepage backing on the Memory page.
The Single GPU page gives launch controls, detected hardware and history a
tighter layout; **Clear history** clears the log without closing KVM Settings.
Tables and long output can still scroll when their content needs it.

**Paths & tools** is split into four tabs:

| Tab | Contents |
| --- | --- |
| **KVM components** | Editions, installed/available components and downloads |
| **QEMU & firmware** | QEMU, OVMF, SMBIOS and TPM paths; Mac profiles show their firmware, NVRAM and OpenCore paths |
| **Kernel & helpers** | Kernel module options, module environment, host/guest helpers and runtime paths |
| **ACPI tables** | Additional ACPI files in launch order; OpenCore's own ACPI entries remain in the Mac editor |

## First setup

1. Select Windows or Mac. Each has its own captured vmstart_2 baseline and saved configuration.
2. **Downloads** is the first wizard page. **Install / download missing** fetches the compatible components. No KVM binaries are included in the desktop download. Component paths are filled in even before installation.
3. Review the detected Intel/AMD processor and IOMMU state. On GRUB systems, **Apply** previews kernel parameters and asks for administrator access. It backs up the defaults and generated boot menu, detects concurrent edits, and restores both if generation fails. Reboot is required for changed boot parameters. Other bootloaders show manual instructions.
4. Review memory, CPU allocation, GPU, USB devices and disks. The baseline preserves the author's tuning, with no assigned host disks, PCI devices or USB passthrough devices. The wizard adapts hardware placement to the recipient and retains existing device options when choices are unchanged. Disk selection can be skipped; OpenCore, firmware and support media are retained. The wizard is opened from the top button. Its vBIOS field starts empty: use **Browse** for an existing ROM or **AutoDump** to read and validate the selected GPU's ROM with administrator access. AutoDump strips any pre-header and fills the private file path; Next assigns it only to the graphics function. Failed reads show recovery instructions. The PCI/USB and Dual GPU pages also share this dumper.
5. Finish to save the profile, then choose a launch mode. The configured Mac OpenCore boot image and shared-store driver ISO are downloaded with the components. Guest operating-system disks and installation media are supplied by the user.

Administrator access is requested when launching a VM. On **Windows → Virtual GPU**, the optional **Do not ask for sudo again for this VM setup** checkbox remembers permission for that approved setup. It starts unchecked. The first launch asks for your password; later matching launches use a protected launcher. Other sudo commands retain their normal authentication. Single GPU can detach the host graphics card and end the desktop; its existing confirmation and recovery hooks remain part of that workflow.

Changing the VM configuration, selected disk identity, kernel, installed component release or launch code requires approval again. Enhanced still requires Echo sign-in. Uncheck the box or choose **Forget VM launch permission** to remove the exception. Single GPU, Dual GPU, Mac profiles, physical PCI/USB passthrough and custom module scripts continue to use ordinary administrator authentication. Remembered Virtual GPU supports ordinary RAM, file-backed hugepages, NAT/bridged networking and explicitly approved physical VM disks.

The exception names a root-owned, no-argument broker under `/usr/local/libexec`, with its own validated sudoers rule. It runs a protected copy of the approved configuration, launch code and components under `/var/lib/hyperfusion-kvm-launch/<uid>/`. Copies use additional disk space; previous snapshots remain available to an already-running guest. QEMU runs with a restricted filesystem and no Linux capabilities; writable VM files are opened with the desktop user's access, and physical disks are checked against their approved identities. Arbitrary scripts, Python commands and `systemd-run` are never added to passwordless sudo. No password or Echo token is saved in the permission. The desktop remains responsive while authentication, component approval and preflight checks wait.

Remembered launches also support private `0600` disk/NVRAM files and TPM sockets
inside `0700` folders. Disk access uses already-authorized file descriptors;
small ACPI/SMBIOS inputs become read-only copies, and the TPM connection uses the
desktop account's credentials. This fixes the earlier sandbox permission error
that ended a launch with status 1. Launch logs remain readable by the desktop
account even when the administrator's umask is `0077`. After updating launch
code, reopen KVM Settings; the next remembered launch requests approval for the
new snapshot. An already-running VM keeps its existing snapshot.

Permission checks run with `python3 -m unittest test_launch_permission test_launch_policy_container` from `config/hypr/kvm`. The container tests exercise real sudo approval, denial and revocation, private VM files, TPM peer credentials and readable launch logs in disposable user namespaces; they do not change the host's sudo policy.

After a **Virtual GPU** or **Dual GPU** launch reports that the guest is running,
KVM Settings minimizes itself once. The viewer stays open. Failed starts or
viewer-launch errors leave Settings visible, and restoring Settings does not
minimize it again. **Super+Ctrl+Z** hides or shows the minimized effects while
apps keep running; the taskbar icons can still restore them.

Virtual GPU and Dual GPU open their console/viewer as a floating window by default. The **Floating** checkbox beside the launch-page preview/setup buttons saves separately for each mode and profile; uncheck it to tile newly opened screens. It also applies to SPICE, VNC and Looking Glass opened while a guest is running. The rule belongs only to that viewer launch.

**Machine & network → Create Bridge** appears when the selected host bridge is missing. One click selects the connected Ethernet adapter, requests administrator authentication, preserves its IP/DNS settings, and selects the new bridge for the guest. NetworkManager checkpoints recover the original connection if setup fails; the original Ethernet profile is retained. Existing bridges are reused. Ambiguous, Wi-Fi-only or complex enterprise connections explain the alternative instead of guessing. **NAT — share the host connection** works without a bridge, including on Wi-Fi. The wizard offers both choices at Finish and defaults to NAT when the baseline bridge is unavailable. Host network changes are blocked while a guest is running.

Single GPU saves the selected devices' original drivers before handoff and restores them after a failed start, including a device left unbound. It ends the initiating graphical login and refuses handoff while another graphical user session is active. The launch service preserves the recipient's private workspace path for all three modes; Mac helpers run from the installed source directory. Failed starts and termination signals clean up the supervisor's owned processes before restoring the host.

## Adding a virtual disk

Open **Disks & storage → Add Virtual Disk**, immediately after **Add NVMe controller**.
Select **Create new**, choose the storage folder, filename and capacity in GiB,
then click **Create and add**.
The default is a 64 GiB disk in `~/VirtualMachines/`. Names without an extension
receive `.img`; `.img` and `.raw` files use the existing raw-image storage path.

Select **Use existing** to browse for a raw `.img` or `.raw` disk and click
**Add disk**. This preserves its contents and capacity: it does not recreate,
resize or format the image. The dialog checks the image in the background and
rejects duplicate active attachments, including links to the same file.
Container formats such as QCOW2, VMDK and VHD are not supported by this raw-image
path. After a filename-already-exists error, switching to **Use existing**
prefills the same path so that you can attach the disk directly.

Creation runs in the background and adds the disk card only after success. The
image is sparse, so host storage is consumed as the guest writes data. Existing
files, folders and symlinks are never overwritten. Images attach to a free
SATA port; the card's **Guest** and **Bus** controls can subsequently move them
to another interface. If all six SATA ports are occupied, free a port first.
Initialize or format the blank disk inside the guest as needed. Removing its
card removes the VM attachment and leaves the image file available for reuse.

## Components and updates

**Paths & Tools → KVM components** offers **Basic free**, **Enhanced free** (build 1963), and a disabled Xetallic MAX placeholder. Basic is the fresh-install default and needs no account or installation token. It includes upstream QEMU/OVMF and uses system KVM. Enhanced is free with an active Echo account; MAX is coming soon and reserves NOS MAX eligibility. The **Switch to Basic** and **Switch to Enhanced** buttons prepare missing components before selecting the edition; a failed download leaves the current selection intact. Each edition has its own signed feed, installed versions and download cache. Switching remaps managed tools and read-only firmware while retaining disks, NVRAM, TPM state and guest identity. Custom paths survive ordinary refreshes; explicitly choosing an edition selects its QEMU/OVMF pair. The internal feed identifiers remain `stock` and `xetallic`.

Downloads use the [community release service](https://www.xetal.net/community/site/kvm.php). A check does not replace components automatically. Enhanced's first download retains the existing installation-registration flow. Every Enhanced launch rechecks the Echo session on the authoritative server; banned, suspended, expired or revoked accounts cannot start a new VM. Hover over an available version for compressed and installed sizes; **Open components** opens the selected edition's files.

If **Launch VM** asks you to log in to Echo, a successful login continues the same launch through its checks and administrator authentication. No second launch click is needed. Cancelling or failing login, closing KVM Settings or replacing the profile cancels that pending launch.

The header beside **Save current setup** shows **Logged in as username**, with **Download Echo** and **Logout** underneath. Each opening starts logged out: click **Login** and authenticate with Echo again, including a current authentication code if enabled. **Save password in the system password wallet** only prefills that form after clicking Login; it never restores a session or signs in automatically. Without a wallet, no password is saved. Closing Settings clears its session even if a download or login is still finishing, while retaining an explicitly saved password. **Logout** also removes the saved password. Existing guests continue running. Profiles, presets and **Save current setup** contain no Echo credentials. Older saved session tokens are never read and are removed on the next successful sign-in or Logout.

The desktop contains signed download metadata and the editor, with no KVM executables, firmware, disk images or compressed runtime archives. QEMU, OVMF, TPM, OpenCore, Looking Glass, the current AMD KVM module and baseline support files download only when requested in KVM Settings. Missing components make Paths & Tools pulse red. QEMU is built for generic x86-64, with the custom features retained. The publisher and server accept only these seven runtime components: no QEMU, EDK II, kernel, TPM or Looking Glass source trees are shipped.

**Paths & Tools also pulses red when an installed component has a newer compatible release.** Its tooltip and page banner name the components and show installed → available versions. Checks run when KVM Settings opens, including while a VM is running, or through **Check for updates**. Previously verified release metadata supplies the notice while offline. Each update notice clears when that component is updated; unrelated diagnostics remain. Missing optional components, older releases and builds for another CPU/kernel do not count as available updates. These notices do not block launching a VM or install anything automatically.

The signed module catalog can contain multiple kernel releases. KVM Settings
selects the exact running CPU/kernel match. **Install compatible KVM kernel** lists published releases
newest first, selects the running release when available, and lets the user
choose another supported release. Kernel and matching header packages are
verified before installation; reboot into the chosen kernel is required before
using its module. Automatic installation currently supports exact Arch `linux`
builds. Older published module versions remain available, and each module still
requires its matching kernel ABI.

Setup saves signed recovery packages for the installed kernel and headers before
replacing them. It tries readable packages and signatures from the configured
[pacman cache directories](https://man.archlinux.org/man/pacman.conf.5.en#CacheDir),
then downloads the exact versions it still needs. An unreadable cache file or
signature does not stop that search. Cache ownership and permissions stay
unchanged, and incomplete cache copies are discarded. If the signed recovery
packages cannot be obtained, setup stops before replacing the kernel.

Use the documented `git clone --depth 1` install command to avoid fetching past bundles. Older Git history still contains earlier binary releases; removing files from the current checkout does not erase that history.

Basic free disables the custom KVM module. Enhanced free exposes it as an optional choice, requiring an AMD CPU and the exact published kernel release. Downloading does not load it. Before loading, the helper checks compatibility, authenticated image integrity and both module vermagic values, then retains the existing idle-VM checks and rollback loader. This edition loads modules for the current boot only; persistent installation is rejected. Selecting Basic unloads an idle custom module before restoring the system module. A distribution module that was previously overwritten by an older manual install must first be restored; no kernel package is changed automatically.

When the published module is enabled, its normal load action works in all three
launch modes. Virtual GPU and Dual GPU use the same loader before preparing the
guest; they continue to skip Single GPU's display teardown and other shell hooks.

**Paths & tools → Kernel & helpers** includes the Windows batch template and host helper on every supported desktop build, including ZIP installs. With Enhanced selected and the custom module enabled, KVM Settings downloads the compatible package and authenticates, decrypts and loads its modules **before starting the VM**. After Windows reaches the desktop, the BAT enables native CPUID timing on those already-loaded modules. KVM modules cannot be replaced underneath a running guest; if Windows was started with standard KVM, shut it down and relaunch with the compatible custom module.

Click **Enable local SSH** beside **Copy** and authenticate with your Linux administrator password. Then click **Copy**, save the result as a `.bat` file inside Windows, and run it after Windows reaches the desktop. Copy fills the current Linux username, local IPv4 address, SSH port, host helper, QMP socket and guest name (for example, QEMU's `guest=win10` becomes `win10`). SSH allocates a terminal so the host helper can request your Linux administrator password through sudo after SSH login. No passwordless-sudo rule is required or installed. Windows OpenSSH Client must be available.

The helper checks the selected guest's name, KVM acceleration and running state before changing CPUID interception. It verifies both loaded modules against their authenticated ELF identities, recorded by the loader in root-owned `/run/xetal-kvm-modules.json` for this boot. This public record contains no keys or plaintext modules; the helper does not depend on a source checkout or decrypted `.ko` files on disk. After upgrading an older client, relaunch the VM once through KVM Settings to create the record. A successful BAT run reports **CPUID interception is OFF**. Before rebooting Windows within the same running VM, run `your-helper.bat on` to restore interception for Windows CPU enumeration; run it normally again after Windows reaches the desktop. The setting affects all AMD KVM guests on the host.

The loader and timing helper accept the published modules' 23-character hexadecimal
`srcversion` identities as well as conventional 24-character values, and require an
exact match with the loaded modules. An older desktop client can reject the
published package with **Invalid module srcversion metadata** before loading it.
Install the corrected desktop client, reopen KVM Settings and launch again; this
fix does not require republishing or downloading the module package again.

Copy refreshes the connection values without overwriting the shipped template or custom scripts. Old managed helper paths migrate to the desktop's maintained helpers; custom paths remain unchanged. Custom scripts with their own login remain unchanged; an explicit login placeholder is filled automatically. The timing helper requires the matching custom AMD module and is unnecessary for standard system KVM.

Local SSH setup runs in a worker, including while a VM is running. It installs OpenSSH if needed and enables a dedicated `xetal-kvm-ssh.service` on TCP **2222**, with its configuration in `/etc/ssh/xetal-kvm-local.conf`. Normal account passwords or SSH keys are accepted only for users who enabled the feature, from loopback and private IPv4 ranges (`10/8`, `172.16/12`, `192.168/16`). Root login and SSH forwarding are disabled. The service also uses systemd IP filtering. Existing SSH configuration and port 22 are preserved. Active UFW/firewalld receive only source-restricted rules for this port; custom firewall policies may require an administrator's rule. Failed setup restores managed files and removes only rules added by that attempt. Disable the endpoint with `sudo systemctl disable --now xetal-kvm-ssh.service`.

Address selection prefers the selected bridge, then the default network interface. Standard QEMU NAT can use `10.0.2.2` when the host has no LAN address. Ambiguous or unavailable bridged addresses are shown as errors instead of copying an unusable login. IPv6-only networks require manual SSH configuration. Copying uses this computer's account and addresses; no developer login, password or IP is shipped.

Updates verify the pinned RSA signature, archive size and SHA-256 before bounded extraction. Each component installs into a new version directory and becomes current by an atomic symlink switch. Failed downloads or extraction leave the previous component active. Previous versions remain available on disk. Updates and profile changes are blocked while they would interfere with an active component operation or guest.

## Private data and builds

All writable VM settings live in `~/.local/share/xetal-kvm/`, with a separate `macos/` profile. Components are under `editions/<stock|xetallic>/components/<name>/current`; `edition.json` remembers the selection. Each launch pins that selection in its service environment. An existing pre-edition installation is adopted as Enhanced, preserving its component directories through compatibility links. Guest NVRAM is copied once and is never replaced by an edition switch or update. TPM identity, state, local certificate authority, presets and disks are not part of the theme or desktop update.

The captured SMBIOS binary/template, 12 AML tables, GPU ROMs, public TPM identity properties and separate Windows/Mac NVRAM seeds arrive in the baseline support package. They are copied into the private workspace once. The configured OpenCore image is likewise copied out of its runtime package before editing. Updates never overwrite those writable copies. `defaults/manifest.json` records the captured profile and asset hashes.

Pages with invalid settings pulse red and show their reasons. **TPM → Install / initialize TPM** downloads missing tools and creates keys/certificates only for an empty private state directory. Existing keys are preserved; replacement remains an explicit operation. Checks inspect a disposable copy of the NV state, leaving the live state alone. The local CA does not supply hardware-vendor attestation.

The TPM page opens with eight choices: copy the host's public identity, generate an identity, use the published build, use the physical TPM, or apply AMD, Intel, Infineon and STMicroelectronics presets. Each action prepares, verifies and saves the selection for the next VM start. Identity changes use a separate runtime and new guest state; **Undo last TPM change** restores the previous selection without deleting its keys. Encrypted guests may require recovery after changing TPMs. Advanced fields and diagnostics remain available behind **Advanced settings** and **Details**. Host identity copying never copies private hardware keys or writes to the host TPM; physical passthrough is a separate explicit choice.

TPM commands support older saved socket entries without a raw command string;
their backend, id and path are serialized when generating the preview or launch
command. Physical mode omits the emulator socket but retains its configuration
through save/reopen, so switching back preserves a custom socket path. Invalid
structured entries block launch and replace the command preview with an error.
Fixing command generation does not require resetting TPM state or guest keys.
Run `python3 -m unittest test_tpm_commands test_private_tpm` from
`config/hypr/kvm` for command-generation and private-state regression coverage.

Custom identities require the recipient's local TPM builder, configured in Paths & Tools; unavailable choices explain the missing capability. The developer workstation uses its private builder. Builds run in the background into a new private prefix, restore the builder's identity inputs, and verify the properties actually reported by the resulting TPM before activation. Published binaries still ship without source trees, and the published TPM option needs no builder.

TPM runtime helper scripts are seeded into `tpm-workspace/` without replacing existing edits or identity. Source-dependent rebuilds are optional: provide your own local source/build paths in the editor. The published runtime packages need no compilation. Setup installs the native compilers, autotools, development libraries, hardware utilities, TPM tools, OpenCore disk tools and remote viewer; it does not supply private custom source checkouts. No TPM state, libvirt encryption keys, guest system disks or private publisher keys are included. Matching Looking Glass guest components are still required.

## Development and verification

### Edition runtime (November 4, 2026)

The edition cards are shared in `edition_ui.py`; the active client connects them
to component preparation and saved edition selection. Install the full runtime
together: the former presentation-only cards cannot launch the newer packages.
At startup `edition_migration.py` adopts an existing component installation as
Enhanced, verifies runtime metadata against signed catalogs, and repairs the
QEMU placeholder left by the old installer. It retains existing directories and
cached downloads, never opens guest disks, and does not rewrite saved profiles.
The migration is idempotent and resumable; new installs still default to Basic.
The updated module preflight validates the installed runtime images without
looking for plaintext `.ko` files or calling `modinfo` on them. No logout is needed
after installing this client; reopening KVM Settings loads the updated runtime.
Virtual/Dual GPU device checks use `runtime_probe.py` after launch authorization:
it holds QEMU in memory and inspects a diskless paused fixture. It loads no custom
module or guest hook, retains the short-lived authorization for the actual launch,
and returns only public capability/PCI data. The GUI caches that data by component
identity; Basic and external QEMU binaries retain their ordinary direct probes.

`editions.py`, `echo_account.py`, `runtime_access.py`, `vm_session.py` and
`vm_memory.py` implement selection, account access and the launch lifetime.
All three launch modes and the integrated test runner enter the supervisor
before host/GPU handoff. A short-lived root-owned kernel key carries the Echo
session across Single GPU desktop teardown; only its serial is stored under
root-owned `/run/xetal-kvm-auth`. It expires after 180 seconds and is revoked
once the launch images are resident. Credentials never enter VM JSON or argv.

The Xetallic publisher packages QEMU's main ELF and both KVM modules with
AES-256-GCM, independent nonces, component/path associated data, and signed
ciphertext hashes. Ciphertext remains cached on disk. HTTPS authorization
returns a content key only after a fresh native Echo Resume. The supervisor
decrypts directly into anonymous memfds, authenticates before use, seals new
writes, and pins the mappings until its child exits. Root-only descriptor
passing gives the QEMU/module wrappers access without a named plaintext file.
The module helper reads bounded ELF metadata directly from the descriptor and
uses `finit_module` with flags zero, retaining the kernel's ABI and signature
checks. It does not depend on `modinfo` accepting anonymous paths.
`mlockall`, per-image `mlock`, disabled core dumps and no disk fallback are
mandatory. Failure stops before hardware handoff. Stock uses normal files.

This is account-gated distribution, not host-owner attestation: root can inspect
memory, and privileged hibernation/kernel dumping is outside the loader's
control. Do not describe it as unextractable or rely on OVMF being unusable with
another QEMU. Existing developer build outputs and older previews are not
deleted. Distribution must retain the upstream license notices and satisfy
QEMU/Linux corresponding-source obligations independently of account access.

The community website adds `api/kvm-session.php` and `lib/kvm_sessions.php`.
It reuses the native Echo PHP bridge's Login/Resume, including current bans,
session revocation and paid `nos_level` (MAX is exactly 2). No Echo database or
server binary modification is required. Its private content-key directory
must be outside the HTTP document root and mode 0700. See the master publisher
README for deployment order. Website source changes do not deploy that endpoint.

Focused offline checks: `python3 -m unittest test_editions test_module_image test_packages
test_runtime_setup test_activity test_network_bridge -v`. The opt-in
`sudo python3 test_memory_runtime.py --offline-fixture` uses a synthetic token
and `/usr/bin/true` only: it tests locked memory, kernel-key permissions,
descriptor passing and execution without networking or loading a module.
Actual signed QEMU artifacts were installed in disposable directories and
checked with `--version`; real VM boots and GPU handoff remain host qualification.

`config/hypr/kvm/backend/ORIGIN.json` records the imported vmstart_2 revision. The publisher and private signing key live only on the development machine, outside this desktop repository. The publisher creates independently versioned `.tar.xz` archives with maximum xz compression and uses signed, resumable uploads with an atomic release commit.

Run the offline package/boot-edit tests from `config/hypr/kvm` with `python3 -m unittest test_packages test_boot test_activity test_runtime_setup test_setup test_network_bridge -v`. `QT_QPA_PLATFORM=offscreen python3 app.py --smoke-dir /tmp/kvm-smoke` opens all Windows and Mac pages using isolated settings and captures screenshots. The backend's original pytest suite also includes real VM and network integration tests; those are separate from the desktop test runner.

Local SSH verification (November 8, 2026): `test_setup`, `test_runtime_setup`, `test_guest_connection` and `test_local_ssh` passed 65 checks, including responsive UI work, personalized clipboard text, custom-script preservation, package setup and failure recovery. `tests/kvm_local_ssh_guest.py` also passed in a disposable Arch cloud VM: real authenticated setup/retry, password and key login, private-source acceptance, non-private-source rejection, root rejection, preservation of the existing SSH service, and disabling the new endpoint. The integration runner refuses to run without its explicit disposable-VM marker. UFW/firewalld and Debian package-start prevention have simulated regression coverage; this run did not execute the Windows batch file or custom KVM module.

Validation covers signed package handling, corruption and traversal rejection, interrupted installs/uploads, kernel/CPU gates, guest NVRAM preservation, rollback of synthetic GRUB files, complete UI navigation, and relocated executable probes. Actual guest booting, physical GPU passthrough and live GRUB/module changes require testing on the intended host.

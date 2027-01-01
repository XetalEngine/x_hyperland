<h1 align="center">Hyper Fusion ALPHA</h1>

<p align="center"><a href="https://drive.google.com/drive/folders/1bkAs8SiMqnbCihzMGPYzlOXB5mXGfs_Y?usp=sharing"><strong>Download the ONLINE and OFFLINE ISOs — Google Drive</strong></a></p>

**Making a bootable USB? We recommend balenaEtcher or Ventoy instead of Rufus.** In our previous Rufus test, a filename containing punctuation caused a file to become unusable. Use one of the recommended tools for these ISOs.

<p align="center"><a href="https://youtu.be/eUuaaynZhfk"><strong>▶ Arch + Hyper Fusion few clicks install video</strong></a></p>

<p align="center"><a href="https://youtu.be/z3_uTzZglvg"><strong>▶ Watch Hyper Fusion in action on YouTube</strong></a></p>

<p align="center"><strong>Your workspace. Your colors. Your kind of Linux desktop.</strong><br>A complete Hyprland desktop with Fusion Files, native settings, four window modes and a little Compiz nostalgia.</p>

<p align="center">
  <a href="#what-makes-up-hyper-fusion">Code &amp; components</a> ·
  <a href="#recent-desktop-updates">Recent updates</a> ·
  <a href="#fusion-files">Fusion Files</a> ·
  <a href="#software-made-for-hyper-fusion">Software</a> ·
  <a href="#a-smarter-kitty-terminal">Terminal</a> ·
  <a href="#default-settings">Save &amp; restore settings</a> ·
  <a href="#four-window-modes">Window modes</a> ·
  <a href="#altf9-screen-recording">Recording</a> ·
  <a href="#copy-cut-and-move-with-fusion-files">File engine</a> ·
  <a href="#two-ways-to-install-hyper-fusion">Install</a> ·
  <a href="docs/GALLERY.md">Gallery</a> ·
  <a href="#documentation">Documentation</a>
</p>

## Welcome to Hyper Fusion

If you’ve used Windows your whole life, you already know your way around a computer. You know where to look for your downloads and what to try when you right-click a file. I built Hyper Fusion as a complete Arch Linux desktop where those instincts still count.

The graphical installer walks you through choosing a drive, creating your account and picking your apps. When you sign in, you’ll find a Start menu, a taskbar and windows you can drag by their title bars. Open Fusion Files to find your photos. In Fusion Settings you can connect to Wi-Fi and arrange your monitors the way they sit on your desk. The Control Panel lets you see what hardware is connected and install software without memorizing terminal commands.

I believe Linux should fit the person sitting at the keyboard. If gaming brought you here, you can try a favorite Windows game with Proton. If you already love tinkering with Linux, try tiling windows on one workspace and moving them freely on another. And if all you want to do today is open a browser, the rest can wait.

Hyper Fusion is still in Alpha. Hardware support varies, and some apps and games take extra setup or don’t run yet. If something that felt obvious on Windows leaves you guessing here, I’d love to hear about it.

— Xetal

## Languages:

Choose your display language in **Fusion Settings → Language**. Both the online and offline ISO installers show all 18 languages on the first screen, before you select a drive. [Display languages and contributor guide](docs/LANGUAGES.md)

### AI Translations:

| Language | Message for native speakers |
| --- | --- |
| <img src="config/hypr/language/flags/us.png" width="24" alt="United States flag" /> English (United States) | We used AI to translate Hyper Fusion from English. If you spot a mistake in your native language, please download [ECHO][echo-download] or [Discord][discord-download] and message **xetal** with screenshots and the correct translation. Thank you! |
| <img src="config/hypr/language/flags/br.png" width="24" alt="Brazil flag" /> <span lang="pt-BR">Português (Brasil)</span> | <span lang="pt-BR">Esta tradução foi feita com inteligência artificial. Se o português é sua língua materna, baixe o [ECHO][echo-download] ou o [Discord][discord-download] e envie uma mensagem para **xetal** com capturas de tela e a tradução correta. Obrigado pela ajuda!</span> |
| <img src="config/hypr/language/flags/es.png" width="24" alt="Spain flag" /> <span lang="es-ES">Español (España)</span> | <span lang="es-ES">Esta traducción se ha hecho con inteligencia artificial. Si el español es tu lengua materna, descarga [ECHO][echo-download] o [Discord][discord-download] y envíale a **xetal** un mensaje con capturas de pantalla y la traducción correcta. ¡Gracias!</span> |
| <img src="config/hypr/language/flags/de.png" width="24" alt="Germany flag" /> <span lang="de-DE">Deutsch (Deutschland)</span> | <span lang="de-DE">Diese Übersetzung wurde mit KI erstellt. Wenn Deutsch deine Muttersprache ist, lade bitte [ECHO][echo-download] oder [Discord][discord-download] herunter und schick **xetal** eine Nachricht mit Screenshots und der richtigen Übersetzung. Vielen Dank!</span> |
| <img src="config/hypr/language/flags/cn.png" width="24" alt="China flag" /> <span lang="zh-Hans-CN">普通话（简体中文）</span> | <span lang="zh-Hans-CN">本界面由人工智能翻译。如果普通话是你的母语，请下载 [ECHO][echo-download] 或 [Discord][discord-download]，把截图和正确的译文发给 **xetal**。谢谢！</span> |
| <img src="config/hypr/language/flags/tw.png" width="24" alt="Taiwan flag" /> <span lang="zh-Hant-TW">繁體中文（台灣）</span> | <span lang="zh-Hant-TW">這個介面是用 AI 翻譯的。如果台灣華語是你的母語，請下載 [ECHO][echo-download] 或 [Discord][discord-download]，私訊 **xetal** 並附上畫面截圖和正確的譯文。謝謝你的幫忙！</span> |
| <img src="config/hypr/language/flags/hk.png" width="24" alt="Hong Kong flag" /> <span lang="yue-Hant-HK">廣東話（香港繁體）</span> | <span lang="yue-Hant-HK">呢個介面係用 AI 翻譯嘅。如果你嘅母語係廣東話，請下載 [ECHO][echo-download] 或者 [Discord][discord-download]，將畫面截圖同正確嘅譯文傳畀 **xetal**。唔該晒！</span> |
| <img src="config/hypr/language/flags/in.png" width="24" alt="India flag" /> <span lang="hi-IN">हिन्दी (भारत)</span> | <span lang="hi-IN">यह अनुवाद एआई की मदद से किया गया है। अगर हिन्दी आपकी मातृभाषा है, तो कृपया [ECHO][echo-download] या [Discord][discord-download] डाउनलोड करें और **xetal** को स्क्रीनशॉट और सही अनुवाद भेजें। धन्यवाद!</span> |
| <img src="config/hypr/language/flags/fr.png" width="24" alt="France flag" /> <span lang="fr-FR">Français (France)</span> | <span lang="fr-FR">Cette traduction a été réalisée à l’aide de l’IA. Si le français est votre langue maternelle, téléchargez [ECHO][echo-download] ou [Discord][discord-download] et envoyez à **xetal** un message avec des captures d’écran et la traduction correcte. Merci !</span> |
| <img src="config/hypr/language/flags/sa.png" width="24" alt="Saudi Arabia flag" /> <span lang="ar" dir="rtl">العربية الفصحى</span> | <span lang="ar" dir="rtl">استُخدم الذكاء الاصطناعي في هذه الترجمة. إذا كانت العربية لغتك الأم، فيُرجى تنزيل [ECHO][echo-download] أو [Discord][discord-download] وإرسال رسالة إلى **xetal** تتضمن لقطات شاشة والترجمة الصحيحة. شكرًا لك!</span> |
| <img src="config/hypr/language/flags/bd.png" width="24" alt="Bangladesh flag" /> <span lang="bn-BD">বাংলা (বাংলাদেশ)</span> | <span lang="bn-BD">এই অনুবাদটি কৃত্রিম বুদ্ধিমত্তার সাহায্যে করা হয়েছে। বাংলা আপনার মাতৃভাষা হলে অনুগ্রহ করে [ECHO][echo-download] বা [Discord][discord-download] ডাউনলোড করুন এবং স্ক্রিনশট ও সঠিক অনুবাদসহ **xetal**-কে বার্তা পাঠান। ধন্যবাদ!</span> |
| <img src="config/hypr/language/flags/id.png" width="24" alt="Indonesia flag" /> <span lang="id-ID">Bahasa Indonesia</span> | <span lang="id-ID">Terjemahan ini dibuat dengan bantuan AI. Jika bahasa Indonesia adalah bahasa ibu Anda, silakan unduh [ECHO][echo-download] atau [Discord][discord-download], lalu kirim pesan kepada **xetal** dengan menyertakan tangkapan layar dan terjemahan yang benar. Terima kasih!</span> |
| <img src="config/hypr/language/flags/pk.png" width="24" alt="Pakistan flag" /> <span lang="ur-PK" dir="rtl">اردو (پاکستان)</span> | <span lang="ur-PK" dir="rtl">یہ ترجمہ مصنوعی ذہانت کی مدد سے کیا گیا ہے۔ اگر اردو آپ کی مادری زبان ہے تو براہِ کرم [ECHO][echo-download] یا [Discord][discord-download] ڈاؤن لوڈ کریں اور **xetal** کو اسکرین شاٹس اور درست ترجمے کے ساتھ پیغام بھیجیں۔ شکریہ!</span> |
| <img src="config/hypr/language/flags/th.png" width="24" alt="Thailand flag" /> <span lang="th-TH">ไทย (ประเทศไทย)</span> | <span lang="th-TH">คำแปลนี้จัดทำขึ้นด้วยความช่วยเหลือของ AI หากภาษาไทยเป็นภาษาแม่ของคุณ โปรดดาวน์โหลด [ECHO][echo-download] หรือ [Discord][discord-download] แล้วส่งข้อความถึง **xetal** พร้อมภาพหน้าจอและคำแปลที่ถูกต้อง ขอบคุณที่ช่วยตรวจคำแปล!</span> |
| <img src="config/hypr/language/flags/jp.png" width="24" alt="Japan flag" /> <span lang="ja-JP">日本語（日本）</span> | <span lang="ja-JP">この翻訳には AI を使用しています。日本語が母語の方は、[ECHO][echo-download] または [Discord][discord-download] をダウンロードして、スクリーンショットと正しい訳文を **xetal** 宛てにお送りください。ご協力ありがとうございます！</span> |
| <img src="config/hypr/language/flags/ru.png" width="24" alt="Russia flag" /> <span lang="ru-RU">Русский (Россия)</span> | <span lang="ru-RU">Для этого перевода использовался искусственный интеллект. Если русский — ваш родной язык, пожалуйста, скачайте [ECHO][echo-download] или [Discord][discord-download] и отправьте **xetal** сообщение со скриншотами и правильным переводом. Спасибо!</span> |
| <img src="config/hypr/language/flags/kr.png" width="24" alt="South Korea flag" /> <span lang="ko-KR">한국어 (대한민국)</span> | <span lang="ko-KR">이 번역에는 AI를 사용했습니다. 한국어가 모국어이신 분은 [ECHO][echo-download] 또는 [Discord][discord-download]를 다운로드한 뒤 **xetal**에게 스크린샷과 올바른 번역을 메시지로 보내 주세요. 감사합니다!</span> |
| <img src="config/hypr/language/flags/it.png" width="24" alt="Italy flag" /> <span lang="it-IT">Italiano (Italia)</span> | <span lang="it-IT">Questa traduzione è stata realizzata con l’aiuto dell’intelligenza artificiale. Se l’italiano è la tua lingua madre, scarica [ECHO][echo-download] o [Discord][discord-download] e manda a **xetal** un messaggio con gli screenshot e la traduzione corretta. Grazie!</span> |

[echo-download]: https://www.xetal.net/community/site/?p=echo#download
[discord-download]: https://discord.com/download

## What makes up Hyper Fusion?

**December 8, 2026 · Hyper Fusion 0.0.0.375-alpha**

The Hyper Fusion desktop accounts for **56.0%** of the measured source, from Fusion Files and the Control Panel to setup and updates. The Hyprland compositor handles rendering, input and window management. The Compiz-related code brings effects and task switchers to the desktop.

[![Source composition for Hyper Fusion 0.0.0.375-alpha. Of 428,869 nonblank lines across 2,753 files, the Hyper Fusion desktop accounts for 56.0%, Hyprland for 37.5% and Compiz-related components for 6.5%.](docs/media/code-composition-2026-12-08.svg)](docs/media/code-composition-2026-12-08.svg)

| Component | Nonblank lines | Files | Share | What this includes |
| --- | ---: | ---: | ---: | --- |
| **Hyper Fusion desktop and integrations** | 240,004 | 1,425 | **56.0%** | Apps, settings, file transfers, KVM management, themes, launcher, desktop services, the desktop installer and updater. |
| **Hyprland compositor** | 160,985 | 1,228 | **37.5%** | The source of the pinned 0.57.2 compositor shipped as a runtime package, including window management and Wayland integration. |
| **Compiz-related effects and switchers** | 27,880 | 100 | **6.5%** | Burn, Cube, Wobbly, Minimize and the task switchers, including Hyper Fusion adapters, controls and preserved Compiz reference sources. |
| **Total** | **428,869** | **2,753** | **100.0%** | Includes comments and tests. |

Since November 25, the measured total grew by **25,824 lines (+6.4%)**. The desktop layer added 25,366 lines and the Compiz-related components added 458. Fusion Files, transfers and archives saw the largest desktop increase at **5,249 lines**. [Previous snapshot](docs/metrics/code-composition-2026-11-25.json) · [Current snapshot and counting rules](docs/metrics/code-composition-2026-12-08.json)

These shares measure source size. The desktop layer includes integrated projects such as CachyOsTools and vmstart_2. Separate engines and libraries, including Linux KVM, QEMU, Qt, GTK, KIO, Kitty and 7-Zip, fall outside the count. [Component credits and licenses](THIRD_PARTY_NOTICES.md)

### Inside the HyperFusion layer

The Control Panel, KVM management and Fusion Files together account for **130,500 lines**, just over half of the desktop layer.

#### KVM: virtual-machine setup, devices and the launch lifecycle

The KVM application integrates the vmstart_2 backend into a native, themed editor. Its **36,996 measured lines** cover VM management, launch services and their tests.

| Area | What HyperFusion provides |
| --- | --- |
| **Profiles & setup** | Separate Windows and Mac profiles, saved presets, a guided first setup, hardware detection, validation, component paths, launch hooks and a command preview. Personal disks and passthrough devices are selected on the recipient's computer. |
| **Three launch modes** | Single GPU handoff, Virtual GPU and Dual GPU workflows. The launcher coordinates authorization, preflight checks, the guest process, viewers and cleanup. Single GPU has explicit handoff confirmation and driver-restoration handling for failed starts. |
| **CPU & memory** | CPU allocation, topology/pinning and feature controls; guest RAM, memory backends and hugepage options. IOMMU/GRUB preparation includes a preview, administrator authentication and backups. |
| **Graphics & devices** | PCI/USB selection, GPU ROM selection and authenticated ROM dumping, virtual display options, and SPICE/VNC/Looking Glass viewer integration. Viewer windows can start floating or tiled, independently per mode/profile. |
| **Disks & storage** | Attach storage, configure controllers and buses, or create a sparse virtual disk in the background. The Add Virtual Disk path accepts raw `.img`/`.raw` images; it does not imply QCOW2/VMDK support. Removing an attachment leaves its disk file intact. |
| **Networking** | NAT sharing or a selected bridge. Create Bridge can preserve an Ethernet connection's IP/DNS settings through NetworkManager, with checkpoint recovery on failure. Host network changes are guarded while a guest is running. |
| **Firmware & identity** | UEFI/OVMF paths, SMBIOS, ordered ACPI inputs, Mac/OpenCore editing and private NVRAM. TPM setup, initialization, identity choices, diagnostics and Undo preserve existing keys unless replacement is explicitly chosen. Available capabilities depend on the selected runtime and hardware. |
| **Components & updates** | Edition selection, compatible component downloads, signed catalogs, size/hash verification, staged installation and versioned directories. A failed component update leaves the previous version active. Guest disks, TPM state and private firmware copies are kept separately. |
| **Permissions & diagnostics** | Fresh authentication for privileged work; optional remembered permission for an approved Windows Virtual GPU setup. Changes to that setup require approval again. Logs, launch history, validation errors and helper configuration stay accessible in the UI. |

The application orchestrates QEMU/KVM, firmware and viewer components; it does not replace those upstream engines. Guest operating-system media and personal VM disks are supplied separately. [Full KVM guide](docs/KVM.md) · [KVM source](config/hypr/kvm).

#### Fusion Files: browsing, Copy / Cut / Paste and file transfers

Fusion Files is a native Qt/C++ file manager with KIO integration, a local streaming transfer worker and a shared animated job interface. **Fusion Files, its transfer UI and the archive integration account for 32,166 measured lines**, including their tests.

| Area | What happens behind the interface |
| --- | --- |
| **Browse & remember** | Tabs, Back/Forward navigation, selection/scroll restoration, reopening closed tabs, five folder views and per-folder preferences. This PC offers eleven layouts, storage groups, mount actions and discovered Wine/Proton/Steam C: drives. |
| **Find & preview** | Name/wildcard search, optional text/regex content search, exclusions, size/date filters, encoding choices and parallel workers. Saved search presets, thumbnails, file previews and CSV result export complement ordinary folder filtering. |
| **Copy immediately** | Local copying starts while a background scan continues counting files and bytes. The transfer card reports progress and supports pause, resume and cancellation, avoiding a mandatory full-tree scan before the first file transfers. |
| **Cut / Paste & Move** | Same-filesystem moves use a rename where possible. Other moves verify copied data before removing unchanged originals. The UI distinguishes copied-but-pending items from completed moves and items whose originals were kept. |
| **Drag & drop** | Folder drops use Move by default; holding Ctrl requests Copy and updates the dragged icon. The sidebar follows the same policy. Same-folder copies use numbered names such as `photo_copy1.png` instead of overwriting the source. |
| **Conflicts & errors** | An expanding **Items needing attention** drawer lists paths, stages, errors and results while other files continue. Retry, Skip, Replace and matching-item choices apply to the relevant job; permission failures can request administrator access scoped to that transfer. |
| **Accurate completion** | Directory merges keep unrelated destination files. Attribute processing has its own progress phase; skipped items and retained originals are reported. Filesystem sockets are skipped and logged without treating ordinary `.sock` filenames as sockets. Save report retains the affected paths and outcomes. |
| **Undo & deletion** | Supported operations integrate with Undo; Trash and Restore use the system's file-operation facilities. Permanent deletion requires confirmation, and a missing Trash facility never silently becomes deletion. Replacing a destination does **not** preserve its previous contents for Undo. |
| **One job interface** | Local transfers, KIO jobs and archive publishing share themed progress cards. Questions and answers belong to their specific job, so simultaneous transfers do not share an overwrite decision. Tracked file work can continue after the last browser window closes. |
| **Archives** | A native browser and dialogs integrate the bundled 7-Zip engine: compression controls, encryption, split volumes, selected extraction and supported archive updates. New archives are tested before publishing; extraction validates paths/links in private staging before the transfer worker publishes files. RAR is extraction-only. |
| **Desktop integration** | FileManager1 routing opens/reveals files in Fusion Files. File associations, desktop icons, application picking, executable/install-file handling and authenticated private-folder access share the desktop's existing services. Remote operations, Rename, Trash and Restore use KIO rather than the local streaming worker. |

[Fusion Files guide](docs/FILES.md) · [Local transfer worker](config/hypr/file_manager/transfer_worker.py) · [Shared job UI](config/hypr/file_jobs) · [Archive engine and provenance](config/hypr/archive_manager/README.md).

<details open>
<summary><strong>The rest of the desktop: applications, settings, appearance and system services</strong></summary>

#### Control Panel, Software and Windows applications

- **Control Panel:** a native Qt interface integrating the CachyOsTools engine, with tool search, favorites, persistent work and themed dialogs. Its tools cover drives, SMART information, backup/restore, Btrfs restore points, kernel management, devices, users/groups, services, logs, environment variables, cleanup and system information. [Tool inventory](docs/CONTROL-PANEL.md#tools-and-feature-coverage).
- **Software:** a category tree, cached app metadata, icons, descriptions and featured banners. Pacman is the default source; Yay/Paru add optional AUR access. Installed/Repair pages, uninstall actions and validated vendor-installer flows complete the app lifecycle. Successful installs can add Apps favorites; the supported `.run` flow downloads and runs the installer for the user, while Linux Studio uses its tarball. [Software guide](docs/CONTROL-PANEL.md#software-catalog).
- **Proton:** the integrated XetalProton library manages Windows application shortcuts, isolated Wine-prefix configurations, runner versions, Winetricks dependencies, per-app launch options, process logs and browser sign-in handlers. The downloader supports 13 providers; Proton/UMU remain separately downloaded upstream tools. Prefix separation is configuration separation, not a security sandbox. [Proton guide](config/hypr/control_panel/proton/README.md).
- **GRUB, recovery & removable media:** preview and edit boot entries, order, default selection, timeout and appearance; review backups, apply with authentication and undo supported changes. System ISO, backup/restore and the Ventoy integration add system-copy and USB workflows around their respective engines. [GRUB guide](docs/GRUB-BOOT-EDITOR.md) · [Ventoy guide](config/hypr/control_panel/ventoy/README.md).

#### Fusion Settings, saved configurations and hardware controls

- **System Monitor:** choose the app for the dashboard and Super+Esc, with optional Sudo, AppImage compatibility, and explicitly approved per-app password remembering. [System Monitor guide](docs/SYSTEM-MONITOR.md).
- **VPN setup:** Fusion Settings → Network has **Add VPN Connection…** for manual setup and profile import, with OpenVPN, OpenConnect and L2TP editor packages included in installation. [Network and VPN guide](docs/NETWORK.md).

- **Everyday settings:** the home dashboard and pages for hotkeys, input, displays, default applications, context menus, calendars, recording, terminal behavior, power, networking, Bluetooth and phone integration. Settings reuse the shared theme and launch the relevant native/system service when needed.
- **Save / Load / Reset:** Default Settings groups the inventory into **16 selectable categories**, with Select All, search and per-value inspection. It includes window geometry/title bars, themes, hotkeys, audio, file-manager preferences, KVM/Proton configuration, supported system settings, GRUB and package inventories. Load and Reset create a recovery archive first. Reset Defaults uses the desktop preferences shipped with the installed release. [Default Settings guide](docs/DEFAULT_SETTINGS.md).
- **Devices & power:** audio-device selection, output/microphone levels and an application mixer; monitor arrangement and supported hardware brightness/contrast/RGB controls with Keep/Revert; CPU governor, energy preference, boost, supported charge limits and separate AC/battery idle/lid policies. These controls use the capabilities exposed by the host and its drivers. [Audio guide](docs/AUDIO.md) · [Persistent system controls](docs/CONTROL-PANEL.md#persistent-system-tweaks).

#### The desktop shell and window behavior

- **Apps, Waybar & workspaces:** a searchable launcher covering installed applications, Control Panel tools and Fusion Settings pages; favorites, desktop shortcuts, taskbar controls, tray integration and per-monitor workspace management. Tray activation can reveal an existing app on its current workspace/monitor. Four to ten workspaces can become the sides of each monitor's cube.
- **Window management additions:** per-workspace Individual, Force tiling, Force floating and KDE-style modes; title-bar/button preferences per application or window; remembered size/position; snapping layouts, top-edge maximize and default-on title-bar protection. These controls and their persistence live in the HyperFusion layer; rendering/input foundations remain Hyprland's. “KDE mode” describes the window-control style, not a separate Plasma session. [Window modes](#four-window-modes).
- **Compiz integration** brings Burn, Wobbly, Cube/3D windows, Minimize and the switcher family to Hyprland through native adapters and Wayland previews. These components account for **6.5%** of measured source. Switcher choices include Fusion Cards, Application, Static Application, Ring, Shift Cover, Shift Flip, Stack and Scale. [Switcher implementation and credits](config/hypr/switcher/README.md)

#### Themes, media, sound and small applications

- **Appearance:** coordinated application palettes, taskbars, launchers, window controls, icon/cursor choices and per-app overrides. The theme collection includes Amazon and BMW S1000RR HP4; the HP4 set has six wallpapers. Artwork contributes to the experience but is excluded from the source-line graph.
- **Wallpapers & sound** supports per-monitor pictures and muted looping videos, separate media folders, still fallbacks and fullscreen/battery pause choices. **Audio → System Audio** includes **33 theme sound sets and 264 MP3 cues**. Browse for a local file for any of the eight events, preview it, and save your mix as a named preset. Personal presets appear above the bundled packs. [Sound collection](config/hypr/sounds/README.md).
- **Recording & sharing:** Alt+F9 monitor recording integrates wf-recorder/FFmpeg with encoding selection, desktop audio, saving and notifications. Screen-share selection and portal readiness support other applications' capture workflows. [Recorder](#altf9-screen-recording).
- **Remote access & phones:** saved outgoing RDP/VNC connections, wallet credentials and incoming monitor sharing with explicit address, port, frame-rate and input choices. KDE Connect supplies supported phone pairing, file/clipboard sharing and SMS integration. These services remain distinct from VM console viewers. [Remote desktop guide](config/hypr/control_panel/rdp/README.md).
- **Daily tools:** Fusion Viewer, calculator, clipboard history/pins, calendar, quick panel, media controls, notifications, desktop menus, the Welcome window and the desktop tour. XMusic is installed as the music player for its supported audio formats; its application source is a separate project, not part of this source-count bucket.

#### Terminal, installation and keeping the desktop working

- **Kitty & the shell:** Kitty supplies the terminal emulator; the bundled Enhanced Bash integration adds live command/argument coloring, suggestions, completion and Ctrl+R history search using ble.sh and completion definitions. Fusion Settings controls history retention/sharing/clearing, scrollback, appearance and the welcome screen without changing the account's login shell. [Terminal guide](docs/TERMINAL.md).
- **Setup & desktop updates:** dependency planning, native builds, validation, a pinned compositor/runtime, installation into the user's profile and first-install baselines. The updater rechecks the remote revision, prepares the update, preserves personal preferences, shows failures and coordinates activation/rollback rather than replacing files blindly. [Setup](docs/INSTALLER.md) · [Updates](docs/UPDATES.md).
- **Session services & compatibility:** launch wrappers, ABI checks, monitor/output routing, startup supervision, diagnostics and shared theme/configuration helpers connect independently running components. Tests exercise those boundaries as well as individual applications. **Arch Linux and CachyOS are the supported host distributions**; Manjaro, Fedora and Debian support has been dropped. Compatibility source retained in the tree is not a promise of current support.

</details>

<details>
<summary><strong>Desktop source by component and changes since November 25</strong></summary>

The rows below divide the **240,004-line desktop layer** by directory. Tests inside a component stay with it. The repository-wide `tests/` directory has its own row.

| Source group | Nonblank lines | Files | Change in lines |
| --- | ---: | ---: | ---: |
| Control Panel and integrated tools | 61,338 | 284 | +2,136 |
| KVM manager and launch services | 36,996 | 146 | +463 |
| Fusion Files, transfer UI and archive integration | 32,166 | 146 | +5,249 |
| Themes, wallpapers, icons, cursors and sound | 21,138 | 168 | +2,646 |
| Launcher, taskbar, desktop menus and other window controls | 21,158 | 150 | +3,749 |
| Repository-wide regression tests | 20,010 | 142 | +3,819 |
| Setup, updates and runtime coordination | 12,084 | 79 | +630 |
| Fusion Settings and settings archives | 10,595 | 62 | +2,658 |
| Other applications, helpers and integration code | 24,519 | 248 | +4,016 |
| **Desktop total** | **240,004** | **1,425** | **+25,366** |

The count uses the desktop revision bundled in the December 8 ISOs and the exact Hyprland commit in its runtime manifest. It includes regular source files, scripts, shaders and build helpers with the listed extensions. It excludes symlinks, vendored library directories, artwork, binaries, documentation, configuration and translation catalogs (including Qt XML files with a `.ts` extension). The separate ISO builder is outside this repository. [Hyper Fusion release source](https://github.com/XetalEngine/x_hyperland/tree/3c5e331d5ac8be6989c8895a3a1cf6a052d2a2fe) · [Runtime manifest](config/hypr/runtime/arch.json) · [Pinned Hyprland source](https://github.com/hyprwm/Hyprland/tree/11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947)

Of the 27,880 lines in the Compiz-related directories, **10,527** are preserved original switcher reference sources. The snapshot records directory membership, eligible extensions, exclusions, revisions and the SHA-256 checksum of the upstream archive. It computes each share from the full line count and rounds the display to one decimal place. [Measurement data](docs/metrics/code-composition-2026-12-08.json)

</details>

---

[![Fusion Files in the 7D layout, with themed drive groups, a Linux system-drive icon and the live storage preview](config/hypr/docs/features/fusion-files/7d.png)](docs/GALLERY.md#fusion-files)

<p align="center"><strong>Meet the new Fusion Files.</strong> Eleven This PC layouts. Your theme. Your controls.<br><sub>7D is the fresh-install default. Actual native UI with a sample drive inventory; click to explore the gallery.</sub></p>

## Recent desktop updates

The [changes since 0.0.0.352](docs/CHANGES-SINCE-0.0.0.352.md) cover editable
calendar notes and persistent reminders, Fusion Files network discovery and
saved computers, network credential management, illustrated sharing Help and
Control Panel home sharing.

The November 22–25, 2026 updates bring more everyday settings into the desktop and refine the existing tools.

| Area | What's new |
| --- | --- |
| **Kitty terminal** | Live Bash command coloring, inline suggestions, completion menus and shared searchable history. **Fusion Settings → Terminal** adds typing, history and Kitty appearance controls alongside the existing welcome screen. [Explore Terminal →](#a-smarter-kitty-terminal) |
| **Default Settings** | The last Fusion Settings page offers **Save System Settings**, **Load**, and **Reset Defaults**, with category checkboxes, **Select All**, a searchable value inventory and automatic recovery. Includes individual window geometry/title bars, sound preferences, Pacman/AUR package lists, CPU policy, GRUB and system settings. Reset Defaults restores Fusion desktop preferences at the next sign-in. [Explore the three tabs →](#default-settings) |
| **Reachable title bars** | Protection is enabled by default under **Theme → Window effects → Window Behavior**. After dragging, a title bar obscured by Waybar or the screen edge moves smoothly back within reach. The saved off switch keeps its choice across logins and updates. |
| **Audio organization** | **Audio → Devices** contains the device controls, application mixer and a **Test** button for the current theme's success sound. Output selection includes connected **HDMI/DisplayPort monitors by name**, even when their audio profile is inactive; selecting one activates its connection and routes playback to it. Each app starts on **System Default**, following the main output until you choose an individual device. Waybar's speaker button opens a **live popup mixer** with fixed main volume, room for ten app columns on larger screens and horizontal scrolling for overflow. **Audio → System Audio** contains the sound packs, previews and event choices previously under Theme. [Audio guide](docs/AUDIO.md). |
| **New theme sounds** | All 33 themes include the replacement MP3 sound sets: eight cues per theme, with 3.6-second startup and 1.1-second shutdown sounds. Waveforms and preview timing match the new audio. [Sound collection and authoring guide](config/hypr/sounds/README.md). |
| **Software catalog** | **Control Panel → Software** now has a category tree, app cards, descriptions and six featured banners. Pacman is selected by default, with optional Yay/Paru search and integrated Linux installers for Echo, Linux Studio, XMusic and Xetal Video Editor. [Explore the new Software page →](#software-made-for-hyper-fusion) |
| **Remote desktop** | **Control Panel → RDP** now handles RDP and VNC in both directions. RDP remains the default for outgoing connections; existing saved Windows PCs and wallet credentials are preserved. Incoming sharing shows when it is starting, listening or connected, with stable buttons and readable logs. |
| **Video wallpapers** | **Super+W** switches between **Pictures** and **Videos** and remembers the choice. Picture and video folders are managed separately. Local videos loop silently per monitor, with fullscreen/battery pause options and a still-image fallback. |
| **Universal search** | The Start menu searches installed apps, Control Panel tools and Fusion Settings pages together. Try `grub`, `phone`, `governor` or `rdp`. |
| **Phone integration** | **Fusion Settings → Phone** adds KDE Connect pairing, file/clipboard sharing and supported Android SMS. WhatsApp opens its official linked web client; an optional link handler opens WhatsApp links there. |
| **Persistent power settings** | CPU governor, energy preference, boost and supported battery charge limits survive reboot and resume. Separate AC/battery idle and lid choices live in **Fusion Settings → Power**, also reachable from the taskbar and Start menu. |
| **Per-monitor picture controls** | **Displays & arrangement** adds color-space presets, supported hardware brightness/contrast/RGB controls, and a 20-second **Keep/Revert** preview. Saved hardware choices follow the monitor. |
| **Desktop polish** | Fusion Viewer has a centered toolbar and navigation below the image. Right-click a picture to rotate it, set it as wallpaper or edit it in Paint. Choose another picture editor under **Control Panel → Default Apps**. Floating wallpaper cards open centered without an enclosing border; the calendar opens only on click; clipboard history is taller. |
| **Window appearance** | Focus styling joins shape, opacity and shadows in **Window effects → Window appearance**, with an interactive preview and preferences preserved when applying themes. Fresh profiles coordinate borders, shadows and headers, enable a **3 px** active-window glow and use **8 px** shadows with no exclusions. The experimental Visuals pages are hidden for now. |
| **KVM and boot tools** | More compact KVM pages, aligned Memory panels, tabbed Paths & tools and a working Clear history action. Remembered launch permission works with private VM files and TPM sockets. GRUB supports menu ordering, remembered selection, registering this installation in UEFI and the **Killer Instinct · One More Credit** wallpaper preset. |
| **Updating older installations** | Desktop Updates opens at **772 × 758** pixels by default. One Update click rechecks GitHub and continues through preparation, opening Setup when packages are needed. Existing preferences are kept, errors stay visible, and the RDP server's pinned Cargo lockfile survives the update merge. |

The repository and installer source include the desktop integrations and the new Software catalog. ISO contents depend on the image's release. WhatsApp uses its web client, and display controls do not yet provide ICC calibration. Physical hardware and Windows RDP input/audio checks remain listed in the [recent changes and remaining work](docs/DESKTOP-ROADMAP.md).

<!-- Feature showcase: shared with config/hypr/FEATURES.md. Keep both copies aligned. -->
## Highlighted features

- **[Fusion Files](#fusion-files)** — eleven This PC layouts, Wine/Proton drives, network shares and My Google Drive.
- **[Alt+F9 screen recording](#altf9-screen-recording)** — capture a monitor with audio, automatic GPU encoding and MP4 saving.
- **[Four window modes](#four-window-modes)** — Individual, Force tiling, Force floating and KDE mode, chosen per workspace.
- **[One cube per monitor](#one-cube-per-monitor)** — 4–10 independent workspace sides on each display, with live windows and optional 3D depth.
- **[Fusion's file-transfer engine](#copy-cut-and-move-with-fusion-files)** — Copy, Cut/Paste and Move with animated progress, visible decisions, verified moves and Undo.

### Fusion Files

**Your whole computer, in one place.** Fusion Files brings system disks, connected media and Windows-app prefixes into a native file manager built for Hyper Fusion. The redesigned **This PC** keeps your main drive first, puts mounted and removable storage within reach, and gives unmounted internal drives their own section at the bottom.

**Choose from eleven layouts.** Fresh installs open in **7D**, with compact drive tiles and your theme's colors and background gradient. Existing saved choices stay yours.

| Look | View buttons | What changes |
| --- | --- | --- |
| **Fusion** | Original · Cards · List | Separate disk headings, uniform cards or compact storage rows; system-partition controls stay with their disk. |
| **Classic Windows styles** | ME · 7 · 10 · 11 | White main panes: ME's small icons and information column, 7's grouped tiles, 10's folders and drives, or 11's larger tiles. |
| **Your theme colors** | MED · **7D** · 10D · 11D | The same four layouts with Fusion Files' palette, selections, capacity bars and background gradient, in dark, light or high-contrast mode. |

| ME · classic icons and information | 10D · folders and drives in your theme |
| :---: | :---: |
| [![Fusion Files ME view with a white icon grid and information column](config/hypr/docs/features/fusion-files/me.png)](config/hypr/docs/features/fusion-files/me.png) | [![Fusion Files 10D view with standard folders, grouped drives and a themed background gradient](config/hypr/docs/features/fusion-files/10d.png)](config/hypr/docs/features/fusion-files/10d.png) |

- **Click a drive to understand it.** The slim preview shows its label, model, capacity, filesystem and location. Mounted drives add a space-usage chart; unmounted drives show the information already available. Open **Full properties…** for the complete overview.
- **Find your Windows-app files.** Custom prefixes from **Control Panel → Proton**, Wine and Steam appear as browsable **C:** drives. Connected CD/DVD and ZIP media come before USB devices; the Linux system disk keeps its little penguin.
- **Keep the theme you love.** Follow the current desktop theme or pick a separate theme for Files in **⋮ → Configure Fusion Files… → Browsing → Appearance**. The D layouts carry that palette and gradient into This PC.
- **Choose what stays visible in This PC.** The **Show unmounted drives** switch filters the final section while connected removable media stays available. All This PC controls start visible. You can hide individual layout buttons, the entire set or the filter switch and keep your selected view and filter.

<details>
<summary><strong>See the new This PC settings</strong></summary>

Open **⋮ → Configure Fusion Files… → This PC**, choose the controls you want, then **Save**.

[![Fusion Files This PC settings with individual Original, Cards, List, ME, 7, 10, 11, MED, 7D, 10D and 11D visibility checkboxes](config/hypr/docs/features/fusion-files/this-pc-settings.png)](config/hypr/docs/features/fusion-files/this-pc-settings.png)

</details>

**More than a drive browser:** tabs with reopen-closed-tab support, five folder views, remembered folder settings, local thumbnails, image/text previews, name and content search, network locations, configurable menus and the bundled **7-Zip** archive manager. Copy, Cut/Paste and Move use [Fusion's streaming transfer engine](#copy-cut-and-move-with-fusion-files), with an attention queue and Undo.

*Screenshots show the actual native application with sample drives and usage figures.* [Compare the layouts →](docs/GALLERY.md#fusion-files) · [Fusion Files guide →](docs/FILES.md)

#### Network and My Google Drive

Open **Network** to find Windows PCs, Linux shares and NAS devices. Saved computers appear in the sidebar with their online or offline status. Double-click one to browse its shares, or choose **Connect to computer…** to enter an SMB address.

To connect a Google account, open **Network → Other connections → My Google Drive**. Choose **Download JSON** when creating your Google Desktop app. In Fusion Files, select **Import JSON…** beside the credential fields, then **Connect**. After sign-in, Drive appears in the sidebar. [Drive setup walkthrough](docs/FILES.md#my-google-drive)

**Keep browsing while files transfer.** Copy files in either direction, or drop them onto the mounted Drive shortcut. Active uploads and downloads continue if you change folders or close every Fusion Files window during your desktop session. Reopen Files in any folder during an upload and the top bar shows its current progress. Choose **Upload status** to see each file’s bytes sent, total size and speed. [Per-file upload view and sharing controls](docs/FILES.md#drive-transfers-and-sharing)

[![The Network page shows a Drive upload at 16% while two saved computers are online and a third is offline](config/hypr/docs/features/fusion-files/network-uploads.png)](config/hypr/docs/features/fusion-files/network-uploads.png)

Right-click a Drive file or folder and choose **Share → Anyone with the link → Generate link** to create a viewer link. Choose **Share → Private** to turn off general link access.

Under **⋮ → Configure Fusion Files… → Network**, choose which of the seven connection shortcuts appear and where large files opened from a share are downloaded. **MED, 7D, 10D and 11D** are the default layout buttons. You can also show **ME, 7, 10 or 11**, or hide the selector. [Network settings](docs/FILES.md#network)

### Alt+F9 screen recording

Press **Alt+F9** to record the monitor under your pointer. Press it again, or click the taskbar's **REC** timer, to stop and save. The recording stays on that monitor when you move the pointer or switch workspaces.

The defaults are **64 FPS · MP4 · desktop audio · high quality · your Videos folder**. Open **Fusion Settings → Recorder** to choose the frame rate, quality, GPU/CPU encoding, desktop audio/microphone/no audio, filename pattern and save location. The saved-recording notification opens Fusion Files with your video selected.

**Recording and codec support are included in Setup:** `wf-recorder` captures the desktop, and FFmpeg supplies encoding/decoding support and MP4 finalization. Automatic encoding probes **NVIDIA NVENC** and **VA-API**, with a software fallback; you can also choose CPU encoding directly. Capture performance depends on your hardware and display. [Recording guide →](config/hypr/recording/README.md)

[![Live Fusion Settings Recorder page in KDE mode, with the added title bar above the application's own header](config/hypr/docs/features/kde-recorder.png)](config/hypr/docs/features/kde-recorder.png)

*Author-supplied live desktop capture. The thin bar at the very top belongs to KDE mode; the Recorder page and its own header remain below it.*

### Four window modes

Each workspace remembers its own mode. **Left-click the mode indicator between Keys and Update** to cycle **Individual → Force tiling → Force floating → KDE mode**. Right-click the indicator to see the workspace number and choose a mode directly. You can also right-click a numbered workspace and choose **Force window layout**. Different workspaces and monitors can use different modes at the same time.

**Fresh installs default to KDE mode on every workspace**, including new workspaces and Cube faces added later on any monitor. Per-workspace choices override that default. Updates keep existing users' workspace settings.

[![Taskbar showing the KDE workspace-mode indicator beside Keys and Update](config/hypr/docs/features/kde-taskbar.png)](config/hypr/docs/features/kde-taskbar.png)

| Mode | How windows behave |
| --- | --- |
| **Individual** | Normal Hyprland behavior and each app's saved floating/tiling choices. Returning here releases layout forcing and keeps the current arrangement. |
| **Force tiling** | Managed app windows join the tiling layout, including newly opened or incoming windows. Maximize/restore remains available within that layout. |
| **Force floating** | Managed app windows float, using remembered dimensions fitted to the display. Activating a window brings its drawing and input to the front together, including over maximized apps. |
| **KDE mode** | Floating behavior plus a dedicated title bar above app content, with gear, minimize, maximize/restore and close. This is a mode inside Hyprland; it does not switch your session to KDE Plasma. |

These policies manage application windows. Menus, tooltips and desktop panels keep their own behavior. [Workspace guide →](config/hypr/workspaces/README.md)

### Title bars and Super overlays

**KDE mode extends the window above its content.** Its title bar is **30 pixels tall with the default 18-pixel buttons**, and grows with your chosen button size. Drag the bar without Super, or double-click its title area to maximize/restore. Maximization leaves space for the bar; true fullscreen hides it. Apps retain their own headers.

**Super-key overlay controls appear over the existing window.** Hold Super over a window to reveal Fusion's controls without adding a permanent title bar. The gear editor offers modifier-only, Always, Nearby and Off visibility, plus button size, position, insets and background choices.

| | Full title bar | Super-key overlay controls |
| --- | --- | --- |
| **Placement** | A reserved strip above the app's content. | Buttons drawn over the app's existing surface. |
| **Visibility** | Present while enabled; hidden in true fullscreen. | Modifier-only by default; Always, Nearby and Off are also available. |
| **Actions** | Gear, minimize, maximize/restore and close. | Gear, tile, minimize, maximize/restore and close. Tile is omitted where floating is forced. |
| **Moving windows** | Drag the title area without Super; the bar moves and wobbles with the window. | Super+left-drag remains available; overlays hide while the window moves or settles. |
| **Saved choices** | KDE and the other modes keep separate app and window choices. | Standard app/window settings, with optional workspace overrides. |

To disable the added bar, open its **gear**, uncheck **Add a title bar above the app**, choose **Only this window** or **All windows of this app**, and **Apply**. Individual choices are remembered by application, window identity and occurrence; app choices cover all matching windows. Both are included in **Default Settings** archives. KDE returns to its overlay controls for that window/app. Hold Super to reach the gear again when those controls are hidden. KDE choices stay separate from the other modes.

To add the full title bar in **Individual**, **Force tiling** or **Force floating**, hold **Super** over the app, click the gear, check **Add a title bar above the app** and click **Apply**. Choose the window scope for a one-time change or the app scope to remember it. Clear the same checkbox when you prefer the app’s built-in header.

Outside KDE mode, the workspace's **Force modifier buttons** menu independently selects **Individual** (your app/window choices), **On** (shared, always-visible controls), or **Off** (hide all Fusion overlay buttons, including under Super). KDE temporarily uses its own settings and preserves that workspace choice for when you leave KDE mode.

<details>
<summary>See the Super-overlay settings editor</summary>

[![Mystery 98 window-controls editor with modifier-only visibility, button-size and position settings](config/hypr/docs/features/super-overlay-settings.png)](config/hypr/docs/features/super-overlay-settings.png)

*Author-supplied screenshot of the overlay editor. It shows the settings for controls drawn on the target window; it is not an extra title bar on that target.*

</details>

[Window-controls guide →](config/hypr/effects/window_close/README.md)

### Clipboard history and KDE snap layouts

**The clipboard icon beside Notifications, or Super+Shift+V, opens clipboard history.**
The themed dropdown follows your monitor and top/bottom bar, and uses the same
close effects as Apps and Power, including Burn when enabled. Search recent text and images, pin
useful entries, delete items, or pause collection. Enter copies the selected
item and returns you to the app; Ctrl+V pastes. Recent history stays in memory,
while explicit pins survive logout. [Clipboard guide →](config/hypr/clipboard/README.md)

**KDE mode supports snap layouts.** Drag to a side for halves or a corner for
quarters. Hold at the top edge and release to **maximize**, or move down into
the compact picker to choose halves, quarters and thirds. Pause briefly over
the preview, then release. Drag the shared border between snapped windows to
resize them together. A half beside two quarters shares its edge with both.
The first drag updates immediately, including while
monitor layout initialization settles. Restore after maximizing returns to the
previous normal geometry. Dragging away from a half, quarter or third restores
the window's previous size; Escape cancels snapping. The gear editor includes
an **Apply snap settings** control for all KDE workspaces. Other workspace modes
keep their existing drag behavior.

### One cube per monitor

**Each monitor owns a cube with 4–10 workspace sides, numbered locally on its own taskbar.** Hold **Ctrl+Alt+left mouse** and drag to rotate the cube on that monitor. Release to choose a face; Escape cancels. The other monitors keep their current workspaces. Use **+** to add a side, up to ten. The red **×** removes an empty workspace while keeping at least four. Added and removed sides are saved for future logins. **Super+0** selects side 10 when it exists.

**Super+1–0** switches faces on the monitor under the pointer; **Super+Shift+1–0** sends the active window to a face there. Choose standard workspace animations or automatic cube rotation when switching normally. Customize wall transparency, ceiling/floor artwork, moving skies and the spacing/thickness of raised **3D windows**.

[![Midnight Transit cube with live application windows and themed ceiling artwork](config/hypr/docs/features/monitor-cube.png)](config/hypr/docs/features/monitor-cube.png)

*Actual compositor preview of one monitor's cube, captured in an isolated session. Each connected monitor has its own cube and workspace selection.* [Cube guide →](config/hypr/effects/cube/README.md)

### Copy, Cut and Move with Fusion Files

**Fusion Files has its own streaming engine for local Copy, Cut/Paste and Move operations.** Files begin transferring while totals are counted in the background. The themed card shows the current file, file counts, bytes, speed and progress, with pause/resume and cancel controls.

| Compact progress | Expanded attention queue |
| :---: | :---: |
| [![Animated transfer-card preview with file counts, bytes, speed and pause/cancel controls](config/hypr/docs/features/transfer-card.png)](config/hypr/docs/features/transfer-card.png) | [![Expanded transfer preview showing a completed retry, a name conflict and per-item action controls](config/hypr/docs/features/transfer-attention.png)](config/hypr/docs/features/transfer-attention.png) |

- **Keep useful work moving.** Accessible files continue while conflicts or errors collect in an expandable attention panel below the same card.
- **See what your choice did.** Retry, Skip, Replace and administrator-access actions update each row's status. Apply a decision to similar issues, filter the queue, or save a report.
- **Move with verification.** Same-filesystem moves use an atomic rename when possible. Cross-filesystem moves copy and compare the contents before removing unchanged, verified originals. Skipped items stay at the source.
- **Undo local transfers.** A disk-backed journal records the operation, and Undo checks for changed files before removing copied results.
- **Use the same progress interface for archives.** The bundled **7-Zip** manager handles compression and extraction with Fusion's animated cards and attention queue.

*The transfer pictures are previews with sample jobs; their speeds and counts are examples.* [File-engine guide →](config/hypr/file_manager/README.md#dragging-files) · [Archive manager →](config/hypr/archive_manager/README.md)

### More of the desktop, built in

**Wobbly windows, Burn closing effects, per-monitor minimize docks and live task switchers** bring the Compiz-style desktop together. **Real Desktop icons** show your files and folders, with positions remembered per monitor. Theme presets coordinate the launcher, panels, controls, icons, cursors, sounds, wallpapers and transfer animations, while Mix & match lets you choose pieces independently.

**Fusion Files, Fusion Viewer, the Control Panel, KVM tools, the Proton application manager and remote desktop** are part of the desktop. **Control Panel → RDP** combines outgoing RDP/VNC connections and incoming desktop sharing in two tabs. RDP keeps its native session window, saved connections, wallet credentials and auto-hiding toolbar; VNC connections use TigerVNC. [Desktop icons →](config/hypr/desktop_menu/README.md) · [Control Panel →](config/hypr/control_panel/README.md) · [Remote desktop →](config/hypr/control_panel/rdp/README.md)

**Video wallpapers, unified Start search, phone integration, persistent power settings and per-monitor picture controls** extend the everyday desktop. Super+W remembers Pictures or Videos, and the Start menu finds apps, Control Panel tools and Fusion Settings pages together. Phone, Power and Displays & arrangement live in Fusion Settings.

<!-- End feature showcase. -->

## See the desktop in action

[![Midnight Transit desktop with Fusion Files and Apps Favorites](docs/screenshots/midnight-transit-desktop.png)](docs/GALLERY.md#current-theme-midnight-transit)

<p align="center"><sub>Midnight Transit · Real applications and desktop effects, captured in an isolated headless session. <a href="docs/GALLERY.md#current-theme-midnight-transit">View the current-theme gallery</a></sub></p>

## Two ways to install Hyper Fusion

1. **Install the custom Arch Linux ISO — ONLINE or OFFLINE**

   **[Download the ONLINE and OFFLINE Arch Linux ISOs](https://drive.google.com/drive/folders/1bkAs8SiMqnbCihzMGPYzlOXB5mXGfs_Y?usp=sharing)** — both installers are in this shared Google Drive folder.

   **Offline:** Includes Arch Linux, KDE, and the entire Hyper Fusion system.

   **Online:** This includes the same setup as the offline version, but downloads the packages from the Arch Linux servers during installation. Since Arch is a rolling release, future package or library changes could cause compatibility issues.

2. **Install it on your existing system**

   Download or clone the [GitHub repository](https://github.com/XetalEngine/x_hyperland), open a terminal in the repository folder, and run the installer as your regular desktop user. Make it executable first if needed:

   ```bash
   chmod +x x_hyperinstall.sh
   ./x_hyperinstall.sh
   ```

   See the [detailed installation instructions](#install) below.

[**GitHub repository**](https://github.com/XetalEngine/x_hyperland) — feel free to contribute ideas or submit pull requests!

---

Hyper Fusion brings the whole desktop together: a launcher you can arrange yourself, coordinated visual styles, a configurable taskbar, native settings, themed file tools, virtual-machine management and original Compiz effects adapted to Hyprland. The graphical installer builds the included desktop components for your system, and the updater keeps your personal choices between releases.

Fresh installations use **Prison Break** for system icons and **Papirus-Dark** for other applications. Desktop updates preserve your saved icon choices.

**Control Panel → Software & maintenance → Proton** includes our custom Windows application manager, with isolated prefixes, Proton downloads, dependencies and launch controls. [See it in action below.](#windows-apps-with-our-custom-proton-manager)

## Supported distributions

<table>
  <tr>
    <td align="center" width="50%"><a href="https://archlinux.org/"><img src="docs/media/distros/archlinux.svg" width="52" height="52" alt="Arch Linux"><br><strong>Arch Linux</strong></a></td>
    <td align="center" width="50%"><a href="https://cachyos.org/"><img src="docs/media/distros/cachyos.svg" width="52" height="52" alt="CachyOS"><br><strong>CachyOS</strong></a></td>
  </tr>
</table>

**Arch Linux and CachyOS are the only compatible and supported distributions.** Both have been confirmed working in current installation testing.

**Support for Manjaro, Fedora and Debian has been dropped.** Hyper Fusion is maintained by one developer. Ongoing testing, compatibility fixes and maintenance are limited to **Arch Linux and CachyOS**.

| Distribution | Current testing and installation scope |
| --- | --- |
| **Arch Linux** | Current installation confirmed working on x86-64; development desktop and fresh-install testing. |
| **CachyOS** | Current installation confirmed working on x86-64; repository checks include v3/v4 packages. |

These notes describe project testing, not certification of every release or GPU. Setup checks the recipient's repositories and dependencies before changing the compositor. Legacy installer paths, bundled packages and older validation notes for other distributions remain historical material and do not imply maintained support. See [dependencies and compatibility](docs/DEPENDENCIES.md) for implementation details; the support policy above takes precedence over older platform notes.

> **Control Panel compatibility:** Software management, Pacman/Paru/Yay, package repair and kernel tools target Arch Linux and CachyOS.

## Install

Open a terminal in your graphical Linux session and run as your **regular desktop user**:

```bash
git clone --depth 1 https://github.com/XetalEngine/x_hyperland.git
cd x_hyperland
./x_hyperinstall.sh
```

Prefer a ZIP? Choose **Code → Download ZIP**, extract the entire archive, open a terminal in `x_hyperland-main`, and run `bash ./x_hyperinstall.sh`. A Git checkout is not required. When testing a newer download, extract it into a new folder.

**Hyper Fusion Setup** guides you through Welcome → Your setup → Review → Install → Ready.

- Adapts monitor resolution, placement and scale to your computer.
- Lets you keep existing desktop/startup preferences or install the current defaults.
- Offers an **optional Fusion sign-in screen** with your theme, animated account photo, account selector and installed desktop sessions, including Hyprland, KDE Plasma and XFCE. It is off by default; selecting it reveals a warning with the changed files, backup location and console recovery command. Take a picture of that warning before continuing.
- Installs required packages with a separate administrator-password prompt and builds native components locally. The Control Panel uses all available CPU threads.
- Shows an expanded installation log that grows with the window; **Installing…** stays disabled until the operation finishes. Failed steps show their useful diagnostic and a **Retry** action.
- Backs up the existing profile and validates the complete configuration before replacement. Package recovery is prepared before changing the compositor.

When Setup finishes, **log out, select Hyprland and sign in again**. Your current session is not forcibly restarted. The desktop keeps its themes, Dolphin profile and startup helpers separate from KDE/Plasma and shared desktop preferences.

### Matched compositor and effects

The supported setup targets **Hyprland 0.57.2** with matching Hyper Fusion adapters. Setup checks the exact source commit and builds the effects for that ABI. **Compiz Wobbly Windows stays in charge:** the 0.57 adapter prevents native Hyprland wobble from activating, including after reloads or explicit enable requests. See the [migration validation status](docs/VALIDATION.md#hyprland-0572-migration--21-november-2026).

| Supported runtime | Download ZIP contains |
| --- | --- |
| **Arch Linux / CachyOS** | Signed official Hyprland **0.57.2-1** with eleven matching library/companion packages — **54.5 MB total**. |

Each bundled package is below 100 MB. Other desktop dependencies still download as needed. Future compositor changes go through foreground Setup together with matching desktop/effect builds. Legacy Fedora and Debian bundles are retained without ongoing support. [Installer, signatures and recovery →](docs/INSTALLER.md)

<details>
<summary><strong>Terminal options and troubleshooting</strong></summary>

```bash
./x_hyperinstall.sh --cli                          # Use the terminal installer
./x_hyperinstall.sh --check                        # Check dependencies and versions
./x_hyperinstall.sh --dry-run                      # Preview the installation plan
./x_hyperinstall.sh --skip-packages                # Use dependencies already installed
./x_hyperinstall.sh --prepare /tmp/fusion-review   # Build/validate a new review directory
./x_hyperinstall.sh --fusion-login                 # Opt in to Fusion sign-in; back up system login settings
./x_hyperinstall.sh --no-fusion-login              # Restore the login settings saved before opting in
./x_hyperinstall.sh --restore /path/to/backup       # Use the backup path printed by Setup
```

The installation log is `~/.local/state/xetal-hyprland/setup.log`. Include the source revision and the first compiler/package error when reporting a failure. Setup keeps the existing desktop profile if preparation fails. Arch prepares signed recovery archives for all upgraded packages and rehearses recovery in a copied package database before installation. Compatible new dependencies may remain after recovery.

The 0.57 session renders the managed configuration as Lua; 0.56 sessions retain the `.conf` entry point. [Compatibility notes →](docs/DEPENDENCIES.md)

</details>

## Your desktop. Your style.

**Midnight Transit**, the theme shown here, pairs teal enamel and cream lettering with amber highlights and rainy railway wallpapers.

[![Midnight Transit Apps menu with pinned favorites and themed navigation](docs/screenshots/midnight-transit-apps.png)](docs/screenshots/midnight-transit-apps.png)

Explore Xetal Raw, Xetal Modern, BreakPoint, Binary Knife and more in the [theme gallery](docs/GALLERY.md#apps-in-every-style).

Colors follow you through Apps, the taskbar, Fusion Settings, Control Panel, KVM, file pickers, notifications, lock screen and session tools. Choose **Dark**, **Light** or **High contrast**, with a separate wallpaper for each monitor.

Fresh installations start with **Midnight Transit · Dark**, the BMW S1000RR HP4 Waybar, and Xetal Raw file transfers with a gold accent (`#9D803B`). The cube includes Gilded Hollow's **Lantern Crossing** ceiling and **The Gilded Hollow** floor, a moving image sky, 65% wall opacity and raised windows. Cube, 3D-window and Wobbly defaults use the tuned desktop settings; upgrades retain existing preferences.

**Fusion Settings → Theme** lets you mix the pieces: any Start menu with any palette, Classic/Modern/Gallery/Studio navigation, an account picture or animated GIF, menu backgrounds and transparency, custom cursors, task switchers and transfer animations. Click a preset to choose its color mode and components. Individual settings apply as you edit them. Save your combination as a named **Custom** preset and restore it selectively later.

**Mix & match** brings the independent styles together in one quick editor. Its applied choices persist and stay synchronized with the detailed tabs, without creating another preset. Fusion Files' optional **Selection marker** starts **Off** in every theme; choose a Glass curve or Ink line in **Design** or **Mix & match**. Mouse effects include a separate **General effects** gallery and an **Enable mouse trail** switch.

The **Presets** gallery shows every theme in a full-width banner. Search by name, color or mood; hover or keyboard-focus the right side to reveal its wallpapers. Expanded collections use a grid of previews that widens on hover or focus when needed. The previews disappear when you move away. Choose the banner to select which parts of the theme to apply. **File Transfer** has an independently scrolling style column, with a responsive live preview and settings beside it. Each theme includes its own three-screen default wallpaper set, with extra artwork available individually where included. The [gallery](docs/GALLERY.md) shows the original Xetal World designs, their tools and artwork.

**[Midnight Transit](config/hypr/theme/MIDNIGHT_TRANSIT.md)** brings teal enamel, cream pinstripes and amber station lights to the whole desktop, with its own Platform Twelve minimize container, icons, cursor, transfer animation, sound pack and three rainy railway wallpapers.

**Ghost Spectre** pairs obsidian panels and lavender folders with cyan highlights. A ghost in crescent headphones appears in three moonlit wallpapers, and ghost couriers carry files between portals during transfers. [Preview Ghost Spectre](config/hypr/theme/GHOST_SPECTRE.md)

**[Blackwood](config/hypr/theme/BLACKWOOD.md)** pairs walnut headers and aged-brass fittings with sage controls and serif text. Its Harbour Cabinet minimize dock, brass icons and cursor, document-boat transfers and Harbour bells accompany three original coastal wallpapers.

**[Atomic Afterglow](config/hypr/theme/ATOMIC_AFTERGLOW.md)** combines olive graphite, brass fittings and phosphor green. Its Containment Bay minimize dock, atomic icons, custom cursor, continuously orbiting file transfers and Phosphor signals sound pack accompany three original research-complex wallpapers.

**[Mycelium](config/hypr/theme/MYCELIUM.md)** brings plum velvet, lilac mushroom caps and ivory roots to the desktop. Its Spore Cradle minimize container, woodland icons, mushroom cursor, continuously drifting file transfers and Spore songs accompany three original enchanted-forest wallpapers.

**[Platform 95](config/hypr/theme/PLATFORM95.md)** brings classic ivory bevels, espresso headers and antique-gold selections to the desktop. Gold folders, a clock cursor, luggage-cart transfers, the Parcel Shelf minimize dock and Golden departure sounds accompany three original railway wallpapers. Light mode follows the concept, with dark and high-contrast alternatives.

**[Midnight Run](config/hypr/theme/MIDNIGHT_RUN.md)** brings rainy Tokyo nights to the desktop: graphite surfaces, cyan edges, magenta selections and neon outline icons. Its wheel cursor, courier-car file transfers, Neon Pit Lane minimize dock and After-hours signals sound pack accompany nine original wallpapers. The original sedan, expressway and sakura canal scenes remain, alongside three Audi Avant scenes and three slammed black **2014 Audi A4 sedan** wallpapers: Sakura Stance, Neon Profile and Midnight Return. The A4 trio follows the neon Tokyo concept from front, side and rear angles, with tucked silver wheels and a very low stance. Dark, light and high-contrast modes are included.

**[Infernal Encore](config/hypr/theme/INFERNAL_ENCORE.md)** turns the desktop into a gothic concert stage: blackened metal, brass bevels, crimson switches and riveted folder icons. The Infernal Blade cursor, speaker-to-speaker file transfers, Amplifier Rack minimize dock and Backstage signals sound pack accompany three original wallpapers: a fiery live performance, a cathedral venue and an ember-lit backstage guitar. Includes dark, light and high-contrast modes.

**[Polaris](config/hypr/theme/POLARIS.md)** pairs midnight navy glass with luminous cyan controls and violet depth. Sapphire folder icons, the Starlight cursor, orbital document transfers, the Orbital Glass minimize dock and Northern lights sounds accompany three original wallpapers: Tux Starlight, Northern Lights and Orbital Glass. Dark, light and high-contrast modes are included.

**[Amazon](config/hypr/theme/AMAZON.md)** brings emerald enamel, leaf-gold edges, ivory text and coral selections to a moonlit rainforest desktop. Golden Leaf cursors, matching icons, river-leaf transfers, the Riverbank dock and eight original River chimes accompany three wallpapers. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/amazon-preview.png).

**[BMW S1000RR HP4](config/hypr/theme/HP4.md)** provides the default Waybar. Its complete theme includes the Midnight Pit wallpaper. It brings black carbon, cobalt controls and silver seams to the desktop. Six dark motorcycle wallpapers include a barefoot blue-haired anime rider performing a wheelie. Carbon Apex cursors, matching icons, pit-lane transfers, the Pit rail dock and eight original sound cues complete the theme. Every palette stays dark, including the graphite alternative under Light mode. [Preview](config/hypr/theme/assets/hp4-preview.png).

**[Leviathan](config/hypr/theme/LEVIATHAN.md)** brings obsidian surfaces, amethyst selections and engraved brass details to the desktop. Brass icons, the Gilded cursor, animated puzzle-cube transfers, the Puzzle Reliquary minimize dock and Brass echoes sounds accompany three labyrinth wallpapers. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/leviathan-preview.png).

**[Ghostbusters](config/hypr/theme/GHOSTBUSTERS.md)** brings neon slime green, midnight enamel and playful dripping edges to the desktop. Green folder icons, the Ectoplasm cursor, slime-courier transfers, the Ghost Trap minimize dock and eight original synth cues accompany three Slimer, Ecto-1 and containment-room wallpapers. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/ghostbusters-preview.png).

**[Windows 98 Mystery](config/hypr/theme/MYSTERY98.md)** brings walnut casework, emerald title bars, antique-gold bevels and parchment text to the desktop. Brass keys and book icons, a pocket-watch cursor, sealed-letter transfers, the Writing Desk dock and eight original clockwork cues accompany three Victorian library and manor wallpapers. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/mystery98-preview.png).

**[Prison Break](config/hypr/theme/PRISONBREAK.md)** brings comic-book purple neon, graphite steel and orange hazard markings to the desktop. Orange folders, an Escape Key cursor, sliding-gate transfers, the Cellblock Dock and eight original synth cues accompany three illustrated prison wallpapers. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/prisonbreak-preview.png).

**[777 Facadas Exu](config/hypr/theme/FACADAS_EXU.md)** pairs black lacquer and oxblood selections with ivory text and copper edges. Three candlelit wallpapers accompany matching folder icons, Ivory Flame cursors, smoke-ribbon transfers, the Candlelight Rail dock and eight original Copper whispers sound cues. Includes dark, parchment-light and high-contrast palettes. [Preview](config/hypr/theme/assets/facadasexu-preview.png).

**[Mortal Kombat II](config/hypr/theme/MORTAL_KOMBAT_II.md)** brings jade selections, charcoal stone, antique-gold bevels and ivory serif lettering to the desktop. Living Forest, Scorpion's fire finisher and Shang Tsung's soul steal wallpapers accompany jade folder icons, Outworld Jade cursors, portal transfers, the Outworld Arcade dock and eight original synthesized sound cues. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/mortalkombat2-preview.png).

**[StarCraft II](config/hypr/theme/STARCRAFT.md)** brings gunmetal command panels, silver bevels, cobalt folders and psionic cyan lighting. Three detailed Koprulu-sector wallpapers accompany Terran Command cursors, pylon cargo transfers, the Command Deck dock and eight original Koprulu comms sounds. Dark, light and high-contrast palettes are included. [Preview](config/hypr/theme/assets/starcraft-preview.png).

**[Killer Instinct · 1994 collection](config/hypr/theme/KILLER_INSTINCT.md)** includes four complete variations: Arcade 94, Jade Temple, Primal Storm, and Fire & Ice. Sixteen wallpapers shared across monitors feature the classic roster, Eyedol and a Midway arcade cabinet. Each variation has its own icons, animated cursors, file transfers, minimize dock and eight original sound cues, with dark, light and high-contrast palettes. [Preview](config/hypr/theme/assets/killerinstinct-collection-preview.png).

Tidal Glass, Porcelain Ink, Obsidian Forge, and **Candy Cloud** bring four distinct atmospheres to the gallery. Obsidian Forge pairs machined basalt panels and copper edges with three original volcanic wallpapers: Basalt Reach, The Forge, and Ashen Observatory. Its Cinder wake mouse trail lifts embers from a cooling fissure; its file-transfer animation carries glowing documents through basalt presses.

Candy Cloud adds sculpted satin controls, pill-shaped navigation, a pearlescent taskbar, and three floating-island wallpapers: Sugar Sky, Cloud Palace, and Moon Ribbon, assigned left to right. Its Cloud nine trail releases small clouds and four-point stars, while cloud couriers carry envelopes along a ribbon during file transfers. These styles, its Orchid cursor, and its Start menu can be mixed independently through their detailed tabs or Mix & match. Every preset starts dark; Candy Cloud also includes pastel light and high-contrast modes. Kitty stays dark in every mode, and the optional selection marker starts Off. Wallpaper generation prompts are kept beside each atmosphere's artwork.

**Shadow Edge** brings smoked glass, silver edges, and crimson rain to the same gallery. Its ribbon navigation and cut-corner launcher accompany three original wallpapers, assigned left to right: Silent Approach, Shadow Edge, and Moonlit Watch. The Blade wake mouse trail sheds silver crescents and crimson needles; sealed dispatches cross a cutting arc during file transfers, including the expanding question panel. The menu, trail, and transfer style are independently mixable. Dark is the preset default, with steel-light and high-contrast variants; Kitty remains dark and selection markers start Off. [Artwork and built-in imagegen prompts](config/hypr/wallpaper/shadowedge/prompts.json) are included in the repository.

## Make the desktop yours

### Apps, favorites and shortcuts

Press and release **Super** to open or close the Start menu, then start typing. Arrange favorites into named groups, drag them into place, and mix medium tiles with compact icons. Resize the menu without losing your layout. Right-click an app to pin it to Favorites or the taskbar, assign a global hotkey, edit its command/icon, or choose terminal and floating behavior.

Favorite columns remain reachable in narrow menus through a horizontal scrollbar.
Moving a group brings it into view, and keyboard navigation or dragging near the
left/right edge scrolls across columns. Existing layouts with groups saved off
screen recover without moving or rewriting their favorites.

Search finds **installed apps, all 35 Control Panel tools and Fusion Settings pages** together. Results such as `grub`, `phone`, `governor` and `rdp` open the relevant tool or settings page directly. Settings destinations appear in search without filling the ordinary installed-app list.

The refresh icon beside **Favorites** (or **F5**) reloads installed applications while keeping your search and pins. Apps also refreshes whenever you open the menu and watches for new application folders created by installers. Newly installed applications are not automatically pinned.

On fresh installs, the first row of **Favorites** shows **My Computer**, **Calculator**, and **Paint**. **Kitty** and **XMusic** are also pinned. My Computer opens Fusion Files at This PC. Your existing KDE favorites can also appear; the developer's pins and shortcut copies are never imported. While dragging a favorite, a small trash icon appears beside **Favorites**. Drop the tile there to unpin it; the application remains installed. Updates keep your own pins and layout.

**Calculator** supports decimal fractions and division, exact integer arithmetic, DEC/HEX conversion, selectable word sizes, bit operations, optional live results and session history. It runs locally and saves its preferences inside the Hyprland profile.

**Fusion Torrents** opens `.torrent` and `.magnet` files from Fusion Files and accepts `magnet:` links from your browser. Find it under **Apps → Internet**. Choose a download folder before adding a transfer. The list shows progress, peer counts and transfer speeds. Completed downloads seed until paused. Closing the app saves the queue, and reopening it resumes active transfers. Removing a transfer keeps the downloaded files.

**Ctrl+click** launches an app floating once. Floating windows remember their size, open centered, and support Maximize/Restore. **Super+F** brings the active window to the front; **Super+B** sends it behind overlapping windows. These actions preserve its size and position.

### Settings and desktop menus

**Super+K** opens Fusion Settings: editable hotkeys with validation and recovery, per-application audio routing, network/Bluetooth controls, keyboard/mouse/touchpad options, phone integration, power preferences, calendar, session controls and display arrangement with timed **Keep/Revert** protection.

**Calendar** has compact weekday and week-number headers and editable day notes.
Double-click a day or select it and type; click away or press **Ctrl+Enter** to
save, **Enter** for another line, and **Esc** to cancel. Notes remind you when
their date arrives or you log in that day. The themed popup stays until closed;
**Open calendar** returns to that date. Dismissal is remembered, while changing
today’s note creates a fresh reminder. Notes survive desktop preference resets.

**Start → Themes → Presets** lets you choose a theme, then select which components to apply. Reselect a preset to restore its chosen components; unchecked components keep their current appearance. If an apply fails, a dialog explains the error and your choices remain available to retry in the same window.

In **Wallpapers**, select a monitor or **All displays** before choosing an image, wallpaper set or fit. Each choice applies to the selected displays.

Right-click the wallpaper for your desktop menu. Its editor supports commands, icons, headings, submenus, hotkeys, multiple columns and live styling previews. Save/load presets to reuse a layout.

### Phone, power and display settings

**Phone** uses KDE Connect to discover and pair devices, send files or clipboard text, ring a paired phone and open SMS on supported Android devices. WhatsApp opens the official linked web client for text, voice recordings and audio/video attachments. Its optional `whatsapp://send` handler is enabled only when selected; Fusion does not implement a separate native WhatsApp chat client.

**Power** saves CPU governor, energy preference, boost and supported battery charge limits through authenticated transactions with backups and restore. Hardware choices persist across boot and resume. Separate AC/battery idle and lid settings honor idle inhibitors and can lock before sleep; they remain disabled until enabled by the user. Hibernate requires a working swap/resume configuration. Power settings are also available from the Waybar power panel and Start menu's session/power page.

**Displays & arrangement** offers per-monitor color-space presets plus hardware brightness, contrast and RGB gain where supported. External monitor controls require DDC/CI. A **20-second Keep/Revert preview** restores unconfirmed hardware changes even if the editor closes. Kept values follow the monitor's EDID identity across login, reconnect and resume. These controls do not yet include ICC profile calibration.

### Remote desktop in both directions

Open **Control Panel → RDP**. **Connect to a PC · RDP / VNC out** keeps RDP as the default and also saves VNC PCs, with TigerVNC handling their session windows. Existing RDP connections and wallet passwords are preserved. VNC requires encryption by default and has its own clipboard, resizing, full-screen and view-only options.

**Share this desktop · RDP / VNC in** shares a monitor from the logged-in session through RDP or authenticated TLS VNC, one hosting protocol at a time. Choose the monitor, listening address, port and sharing password, then **Start sharing**. The status reports **Starting**, **Listening · waiting for a connection**, connection counts or **Off**. Logs show readable text, and background refreshes leave the buttons stable. RDP includes remote input, clipboard and mirrored audio; VNC also offers view-only sharing.

Hosting starts disabled and bound to the local computer, with automatic startup off. Choose a LAN address to connect from another computer and verify the displayed certificate fingerprint. Sharing ends at logout; it does not provide a remote login screen. [Connection options, hosting and verification →](config/hypr/control_panel/rdp/README.md)

### A taskbar for each display

Workspaces, running apps, draggable pins and your chosen status modules stay close to the screen where you work. **Right-click → Options** moves the bar to the top or bottom and shows/hides individual modules. **Hide Update Ready** hides the ready/restart notice while updates keep checking normally. The clock opens a calendar **only when clicked**, without an overlapping hover calendar. Power opens a compact system dashboard with access to Power settings. Clipboard history uses a taller popup, bounded to the display. A session helper restores the bar if it exits unexpectedly.

The indicator between **Keys** and **Update** shows that display's active workspace mode with one window for Individual, four panes for Force tiling, three overlapping windows for Force floating, or **KDE** text. Click to cycle or right-click to see all four choices. Start Menu search also opens **Window mode**, **Snap layouts** and the **Refresh rate** control. [Compare the modes and their controls above.](#four-window-modes)

Every theme has its own taskbar materials and details. **Theme → Mix & match → Taskbar variation** offers **Full** (one continuous bar), **Partial** (floating sections) and **Centered** (workspaces in the middle). Combine any taskbar design and variation with any desktop palette. Workspace context menus and their overrides remain available in every layout.

### Wallpaper carousel

**Super+W** opens a flowing ribbon of wallpaper cards, with search, collections and a slideshow preview. Choose **Pictures** or **Videos** from the dropdown; your last selection is remembered. All bundled theme pictures are included. **Wallpaper Selector** settings manages picture folders and video folders separately. Folder choices stay on your computer, and removing a folder never deletes its files.

**Theme → Wallpapers → Wallpaper Selector** defaults to **Floating cards**, which places the carousel and compact controls directly over your desktop without an enclosing square border, shadow or focus glow. It opens centered on the monitor under the pointer, including after an accidental move. The original **Gallery window**, **Frame Lab** and **Orbit Atlas** are also available. Your chosen style is used by Super+W, and all four styles share your media libraries.

The center card opens on the current wallpaper for the display hosting the selector, even if its image is outside your selected folders. Choose a display from a preview of your real monitor arrangement; a single display applies immediately. Pictures support **Bloom**, **Crossfade**, **Silk sweep**, **Ripple**, **Iris** and **Glide** transitions behind your apps. **Random** picks an animated effect each time; **Instant** and reduced-motion settings skip the animation. Picture choices are saved per monitor and theme, and also appear in Fusion Settings.

Local videos play muted and loop on the chosen monitor, with a still-image fallback, fullscreen auto-pause and optional pause on battery. Saved playback returns at login or monitor reconnect. Applying a picture or theme wallpaper stops video on that monitor. [Picture and video wallpaper guide →](config/hypr/wallpaper/README.md)

### Screen recording

**Alt+F9** records the monitor under your pointer, with **64 FPS MP4**, **desktop audio**, and automatic saving to **Videos** by default. Press the shortcut again or click the taskbar's **REC** timer to stop and save. The **Recording saved** notification has a **📂 Show in folder** button that opens Fusion Files with the video selected; the action also works from notification history during the same desktop session.

Choose frame rate, quality, encoding, desktop/microphone/no audio, the filename pattern and save folder in **Fusion Settings → Recorder**. [Recorder screenshot and encoding details above →](#altf9-screen-recording) · [Screen recording guide →](config/hypr/recording/README.md)

### Welcome and startup

Welcome opens in the center of workspace **1** on the primary display. Start with [Fusion Files](config/hypr/tour/first-steps/fusion-files.html) to find network shares, preview a picture, check drive space or pack a folder with 7-Zip. Each topic offers an illustrated offline guide and a button to open the corresponding app or setting.

Explore the [Start menu and Waybar](config/hypr/tour/first-steps/start-menu.html), [wallpapers and theme presets](config/hypr/tour/first-steps/wallpapers-themes.html), the [YouTube MP3/MP4 downloader](config/hypr/tour/first-steps/media-download.html), or [Control Panel’s ISO tools](config/hypr/tour/first-steps/control-panel.html). The original walkthroughs cover [monitor refresh rate](config/hypr/tour/first-steps/displays.html), [window modes and title bars](config/hypr/tour/first-steps/window-modes.html), [minimizing](config/hypr/tour/first-steps/minimize.html) and the [desktop cube](config/hypr/tour/first-steps/cube.html). Welcome also links to the full tour and to Echo and Discord for help from **xetal**.

Welcome opens at the first sign-in on a fresh install or after upgrading from the original dashboard, even if you turned that dashboard off. Uncheck **Show this at login** in the new window to skip it on later sign-ins and updates. **Super+D** opens it whenever you want, and **Control Panel → Startup Applications** has the same login preference. **Num Lock starts on by default**, with a matching switch in Startup Applications and Fusion Settings → Input.

## Default Settings

**Your setup, down to the individual window.** Open **Fusion Settings → Default Settings**, the last item in the sidebar, to save your configuration in one `.hfsettings` archive. Choose among **16 categories**, use **Select All**, and expand or search the inventory to see the values included.

[![Default Settings in Polaris, with category checkboxes, Select All and expanded window settings](docs/screenshots/default-settings.png)](docs/screenshots/default-settings.png)

| Tab | What it does |
| --- | --- |
| **Save System Settings** | Select the categories to export and inspect their settings. Administrator-protected values can be inspected with **Inspect system values**; Save reads every selected category again. |
| **Load** | Open an archive and choose which categories to restore. Review package changes before including installed applications. A recovery archive is created before changes begin. |
| **Reset Defaults** | Restore the desktop defaults for the installed version, including themes, Waybar, hotkeys, mouse settings and Cube. Fusion saves a recovery copy first. |

**The details come with you:** remembered window sizes and positions, individual KDE title bars, effects, workspaces, themes and artwork, sounds, hotkeys, taskbar pins, Fusion Files preferences, remote connections and KVM/Proton settings. System categories include CPU power policy, services, networking, firewall rules, GRUB themes and Pacman/AUR package inventories.

| Load only the categories you choose | Restore desktop preferences |
| :---: | :---: |
| [![Load tab with themes, windows and audio selected while other categories remain unchecked](docs/screenshots/default-settings-load.png)](docs/screenshots/default-settings-load.png) | [![Reset Defaults with the Back button and the desktop preferences it restores](docs/screenshots/default-settings-reset.png)](docs/screenshots/default-settings-reset.png) |

Desktop restores activate at the **next normal sign-in**; system and boot changes may require a restart. Privileged operations request fresh administrator authentication. Installed apps are recorded as package lists and use available packages when restored; personal documents and VM disks stay in place.

*Actual native Qt interface in Polaris, captured headlessly with example settings. The Load image shows category selection. The Reset image shows which desktop settings it restores. No settings were applied to create these pictures.*

Headless archive, UI, window and isolated administrator-helper checks passed. A full VM sign-in after reset, real package operations during Load and hardware governor changes still need end-to-end verification. [Complete guide, category list and test coverage →](docs/DEFAULT_SETTINGS.md) · [Gallery →](docs/GALLERY.md#default-settings)

## Compiz spirit. Hyprland desktop.

**Theme → Window effects → Window appearance** combines shape, spacing, opacity, shadows and Focus. Click the sample windows to preview their active and inactive appearance. Edits apply automatically. Focus preferences and app exceptions survive theme preset changes and future logins; themes supply the accent colors. The experimental **Visuals**, **Glass & materials**, **Quality & previews** and **Workspace tools** pages, including the new large taskbar-hover preview option, are hidden for now. [Window appearance guide →](docs/VISUALS-057.md)

| Burn close animation | Desktop Cube |
| :---: | :---: |
| [![A Fusion Files window dissolving into the real Compiz Burn flame](docs/screenshots/midnight-transit-burn.png)](docs/screenshots/midnight-transit-burn.png) | [![Rotated workspace cube with Midnight Transit station artwork and application windows](docs/screenshots/midnight-transit-cube.png)](docs/screenshots/midnight-transit-cube.png) |

**Burn** closes windows with the original Compiz particle flame and smoke. Tune the color, direction, particle count, size, lifetime and timing, or try a disposable preview window.

**Super+Z** sends the active window into a burning **Fireball** slot in an animated dock. Each monitor has its own dock, positioned opposite Waybar by default, with a distinct design for every theme. Choose any design independently, or keep the classic Left/Right edge stack. Click a slot to restore it; scroll when it fills up. In **Theme → Window effects → Minimize → Dock behavior**, choose **Slide away** or **Burn away**. Burning can leave a small **Fire indicator** along the hidden dock's edge until every window is restored. Adjust hide delay, transition time, size, proximity and hover zoom; **Preview hiding** demonstrates the effect without touching your windows. Splat is currently disabled. Apps keep running and remain accessible from their original workspace's taskbar icons. [Minimize guide →](config/hypr/effects/minimize/README.md)

| Platform Twelve minimize dock | Burning away |
| :---: | :---: |
| [![Midnight Transit's Platform Twelve dock holding three minimized applications](docs/screenshots/midnight-transit-dock.png)](docs/screenshots/midnight-transit-dock.png) | [![The same dock dissolving along a glowing fire edge](docs/screenshots/midnight-transit-dock-burning.png)](docs/screenshots/midnight-transit-dock-burning.png) |

**Desktop Cube + 3D Windows** gives each monitor its own 4–10 workspace sides. Hold **Ctrl+Alt+left mouse** and drag to rotate; release to select or press Escape to cancel. Adjust transparency, edge colors, ceiling/floor artwork, a moving sky, and raised windows with depth and spacing. **Standard animation is the default for ordinary workspace switching**; automatic cube rotation is an option. The drag gesture works with either choice.

[![Fusion Files, a terminal and transfer cards raised above the cube faces with visible 3D thickness](docs/screenshots/midnight-transit-3d-windows.png)](docs/screenshots/midnight-transit-3d-windows.png)

*Real compositor captures with sample windows. [Capture details and full gallery →](docs/GALLERY.md#current-theme-midnight-transit)*

**Alt+Tab** uses Ring Switcher by default, with seven alternatives: Fusion Cards, Application, Static Application, Shift Cover, Shift Flip, Stack and Scale overview. Live previews follow your selected monitor and style. [Task switcher guide →](config/hypr/switcher/README.md)

Five cursor designs add optional Comet, Soft glow or Stardust trails and click ripples. Cursor effects start disabled and stop rendering when idle. [Cursor guide →](config/hypr/cursors/README.md)

The native [Burn](config/hypr/effects/burn/README.md), [Cube](config/hypr/effects/cube/README.md) and [Minimize](config/hypr/effects/minimize/README.md) sources are included, along with Compiz attribution for Burn, Cube and the minimize flame. Setup selects the matching **0.56.2 or 0.57.2 x86-64/OpenGL** adapter; effects remain individually configurable. Front/Back also handles floating windows above maximized windows and preserves their order across workspace switches.

## KVM Settings

Open **Apps → KVM** for the integrated Windows/Mac VM editor and setup wizard.

- **Single GPU, Virtual GPU and Dual GPU** launch modes, with floating console/viewer controls.
- CPU pinning/features, RAM, disks, PCI/USB passthrough, UEFI firmware, TPM, SMBIOS, OpenCore settings, command previews and saved presets.
- A first-run wizard that downloads missing components and walks through the recipient computer's hardware.
- **Create Bridge** for a suitable wired NetworkManager connection, preserving IP/DNS settings with recovery checkpoints. **NAT** shares the host connection and also works over Wi-Fi.
- Signed downloads for QEMU, OVMF, TPM, OpenCore, Looking Glass and support files. **Paths & Tools pulses red** for missing required components or a newer compatible installed-component release; updates remain an explicit action.
- Private disks, TPM state and writable NVRAM stay separate from component and desktop updates.
- Compact Single GPU, Memory, CPU pinning, SMBIOS, Machine & network and PCI/USB pages reduce scrolling; Memory panels align, and **Clear history** clears the log without closing KVM Settings.
- **Paths & tools** separates **KVM components**, **QEMU & firmware**, **Kernel & helpers** and **ACPI tables** into tabs.

The **Custom KVM module · Ultra AMD Stealth Interceptor** is **optional** and appears last in Downloads. A signed multi-kernel catalog selects the published matching AMD CPU/kernel build; standard system KVM remains available when it does not match. **Install compatible KVM kernel** lists available releases newest first and recognizes a matching running kernel. Older published builds remain available. The built-in Windows guest-script preview and **Copy** action are available before downloading that module; using the script still requires a compatible custom host module and SSH setup.

For supported **Windows → Virtual GPU** setups, **Do not ask for sudo again for this VM setup** remembers permission for an approved launch snapshot after the first authentication. Configuration, kernel or component changes require approval again, and other administrator actions keep their normal prompts. [Permission scope and revocation →](docs/KVM.md#first-setup)

Runtime components download inside KVM Settings; they are not bundled with the desktop. Supply your own guest installation media and disks. Physical GPU passthrough and guest behavior still depend on the host hardware. [KVM setup, components and recovery →](docs/KVM.md)

## A smarter Kitty terminal

**Color as you type. Complete with Tab. Find it again with Ctrl+R.** Fusion's
enhanced Bash prompt keeps your aliases, adds inline suggestions and completion
menus, and shares history between open terminals.

[![Kitty terminal settings with a colored command preview, completion controls and shell preferences](docs/screenshots/terminal-settings.png)](docs/TERMINAL.md)

Open **Fusion Settings → Terminal** to control history size, recording and
clearing; scrollback; fonts, opacity, cursor and tabs; or the existing welcome
logo. Command history and output scrollback have separate limits. Preferences
are included in Save / Load / Reset System Settings.

[Terminal guide and shortcuts →](docs/TERMINAL.md)

## Software, made for Hyper Fusion

**Find your next favorite.** Open **Control Panel → Software** for a native app
catalog with a Fusion Files-style category tree, recognizable icons and clear
descriptions. It follows your desktop theme, with **Top picks** ready when you
open the page.

[![Software Top picks in Polaris, featuring Echo, Linux Studio, XMusic and Xetal Video Editor above Discord, Chrome and desktop essentials](docs/screenshots/software-catalog-polaris.png)](docs/GALLERY.md#software-catalog)

*Your apps, front and center. Actual Software interface in the Polaris theme; click to explore the gallery.*

| Start with Xetal | Make it yours |
| --- | --- |
| **Echo** | A Discord alternative. Chat, call and play emulator games online with friends. |
| **Linux Studio** | A native C++ IDE. Write, build and debug your next project in one familiar workspace. |
| **XMusic** | A Winamp clone with skins, an equalizer and animated visualizers. |
| **Xetal Video Editor** | Simple, fast video editing. Trim, arrange and export everyday projects. |

Discord and Chrome join the featured lineup, with more desktop essentials below,
including **VLC · All plugins** for complete playback, streaming and visualization support.

| Explore a category | See what an app offers |
| :---: | :---: |
| [![Expanded Development category with Editors and IDEs selected, showing native app cards with icons, descriptions and package actions](docs/screenshots/software-development-polaris.png)](docs/screenshots/software-development-polaris.png) | [![Echo app details describing chat, calls and online emulator gaming, with official website, Linux downloads, Open and Uninstall actions](docs/screenshots/software-echo-details-polaris.png)](docs/screenshots/software-echo-details-polaris.png) |

- **Pacman first, AUR when you want it.** Pacman starts selected. Optional Yay and Paru checkboxes remember your choice and share one AUR search. Missing helpers have a setup link.
- **Browse quickly.** Cached app information and local icons keep categories and search responsive. **All apps** focuses on desktop applications; **All packages** includes command-line tools and libraries.
- **Install Xetal apps directly.** Software verifies the published download, makes `.run` installers executable and runs setup. Linux Studio uses its tarball, installs in your account and gets a menu entry. Portable download-only formats remain available.
- **Ready in Favorites.** Successful app installations add their launchers automatically, including Pacman, Yay, Paru and converted `.deb` packages.
- **XMusic included.** Fresh installs include XMusic as the default player for its supported audio formats, with a verified installer bundled for offline setup.
- **Choose how to install.** Validated apps offer package-manager and **.deb installer** routes. The first visit offers an authenticated package-list refresh; normal browsing uses the local cache.
- **Keep maintenance close.** **Installed** and **Repair** sit beside Browse. Package installation keeps the existing review and authentication flow; installed apps offer **Open** and **Uninstall…**.

[Software guide →](docs/CONTROL-PANEL.md#software-catalog) · [More screenshots →](docs/GALLERY.md#software-catalog)

## Windows apps with our custom Proton manager

**XetalProton is built into Hyper Fusion's Control Panel.** Manage Windows applications and games from a native interface that follows your desktop theme, with your library, prefixes, downloads, dependencies and process logs together. Open **Control Panel → Software & maintenance → Proton**.

[![Proton Library with large Windows app icons, app search, Task Manager and a selected-app Launch card](docs/screenshots/proton-library.png)](docs/screenshots/proton-library.png)

*The Library keeps everyday actions beside a large app gallery. Setup and maintenance live in Settings; the app's More menu holds export, command details and other advanced actions. Click either screenshot to view it at full resolution.*

- **Custom, isolated prefixes:** create a separate Windows environment for each application, or share a prefix between a launcher and its games. Each prefix keeps its own Windows files, registry and dependencies. Import existing prefixes, rename them, choose their storage location, measure disk usage and open their C: drive.
- **Proton versions per prefix and per app:** select a default runner for each prefix and override it for an individual shortcut. Install newer builds alongside older ones while keeping your existing selections.
- **A Windows application library:** add installers and executables, drag and drop programs, and keep their extracted icons in a spacious gallery. Search with **Ctrl+F**, then double-click or press **Enter** to launch. **App settings** holds per-app options, and **More** holds export, duplicate and removal.
- **Dependencies and Windows utilities:** install Winetricks components into the selected prefix, review their status and retry failed installs. **Settings → Windows tools** holds run-once and maintenance actions, with Wine configuration, Registry Editor, Windows Control Panel, Task Manager, Explorer and Command Prompt under **More tools**.
- **Browser sign-in:** configure per-app URL handlers so your Linux browser can return authentication links to the correct Windows app, prefix and runner. Choose URL arguments, Hyprland defaults and private output; exported launch scripts retain the setup. Task Manager also has a direct button and an app context-menu action.
- **Detailed launch controls:** configure arguments, working directories, graphics and synchronization options, custom environment variables and wrappers. Preview or copy the generated command, export an executable `.sh` launcher, and follow each application's log under **Processes and logs**.

[![Proton download manager showing Proton-GE releases, archive variants, sizes, availability and download controls](docs/screenshots/proton-downloads.png)](docs/screenshots/proton-downloads.png)

*Downloads → Available: browse Proton-GE releases, compare versions and sizes, then select a build to download and install.*

The downloader includes **13 tool providers**, including Proton-GE, CachyOS and UMU. Search releases, browse older versions, choose archive variants, filter prereleases and inspect CPU compatibility. Downloads show progress, support cancellation and recovery of resumable partial files, verify published checksums and stage extraction before installation. **Installed** manages downloaded tools; **Updates** finds newer matching builds without switching existing prefixes automatically.

UMU is prepared automatically when downloading Proton, and Steam is optional. Existing XetalProton prefixes, shortcuts and downloaded tools are reused; desktop updates keep that personal data separate. [Full Proton feature guide and setup instructions →](config/hypr/control_panel/proton/README.md)

## Tools that fit the desktop

| Control Panel | File picker with previews |
| :---: | :---: |
| [![Midnight Transit Control Panel with a Favorites star on each tool](docs/screenshots/midnight-transit-control-panel.png)](docs/CONTROL-PANEL.md) | [![Midnight Transit Fusion file picker with Places, wallpaper thumbnails and an image preview](docs/screenshots/midnight-transit-file-picker.png)](docs/FILE-PREVIEWS.md) |

| Tool | What you get |
| --- | --- |
| **Control Panel** | A searchable native interface built from CachyOsTools: hardware, storage, services, startup apps, backups, system tools and shortcuts. Package and kernel tools target **Arch Linux and CachyOS**. [Feature map and platform requirements →](docs/CONTROL-PANEL.md) |
| **[Software](#software-made-for-hyper-fusion)** | A category browser with cached app cards, featured Xetal apps, Pacman by default, optional Yay/Paru AUR search and direct Linux downloads. Installed-package management and repairs share the same page. |
| **Proton** | Our integrated XetalProton manager: Windows application library, custom prefixes, per-app runners, Proton downloads and updates, Winetricks, launch options and process logs. [Proton guide →](config/hypr/control_panel/proton/README.md) |
| **GRUB Boot Editor** | Automatically load your menu, edit names, commands and order, choose the default and timeout, remember your last selection, or register this Linux installation in UEFI. Detect other systems, customize appearance, and keep backups with undo. [Boot editor →](docs/GRUB-BOOT-EDITOR.md) |
| **Remote desktop** | **Control Panel → RDP** brings outgoing RDP/VNC connections and incoming session sharing together. Saved PCs, wallet credentials, monitor/address selection, certificate details and live sharing status. [Remote desktop guide →](config/hypr/control_panel/rdp/README.md) |
| **Session log protection** | Enabled by default. Clears oversized Hyprland and Hyper Fusion session logs above 64 MiB every minute to protect runtime space. **Control Panel → System Tweaks → Hyprland** also offers **Disable session logs to file**, effective at the next login. [Log guard →](docs/CONTROL-PANEL.md#hyprland-log-guard) |
| **System ISO** | Create an Arch-based system clone, then restore through a graphical Hyper Fusion wizard with drive cards, review and progress, plus an automatic console fallback. Choose whether the ISO requires a fresh administrator account or preserves existing accounts. Try **Control Panel → System ISO → Preview installer…** with sample drives first. [Restore wizard →](docs/CONTROL-PANEL.md#system-iso) |
| **[Ventoy USB](config/hypr/control_panel/ventoy/README.md)** | Turn a USB disk into a multiboot drive from Control Panel, then copy ISO files onto it with Fusion Files. Ventoy 1.1.18 is bundled and verified for offline use. Includes updates that preserve ISO files, MBR/GPT, Secure Boot support, protected-disk checks and exact-disk erase confirmation. |
| **[ISO Burner](#iso-burner)** | Write an installer to a direct-boot USB drive or optical disc, or add a recovery partition to the GRUB menu. |
| **RAM Cleaner** | Manual **Normal** and **Aggressive** cache cleanup with before/after readings. It keeps applications running and does not reclaim their active memory. Linux already reclaims cache when needed; this is an occasional troubleshooting tool. |
| **Disk Visualizer** | A directory-size tree and treemap, folder navigation, allocated/apparent sizes, and confirmed file actions inside System Cleaner. |
| **[Fusion Files](#fusion-files)** | Eleven **This PC** layouts, with **7D** as the fresh-install default; grouped drives, Wine/Proton/Steam prefixes, storage previews and individual control visibility. Tabs, five folder views, editable addresses, theme selection, configurable menus and bundled **7-Zip** complete the file manager. **Ctrl+F** searches names or contents; **Ctrl+Shift+F** filters the current folder. [Full guide →](docs/FILES.md) |
| **Dolphin** | Available separately with recipient-specific **Places** and an embedded terminal; its private profile remains independent of KDE/Plasma. |
| **File pickers** | Matching Places and image/text/folder previews in Xetal, Qt Widgets and standard GTK 3 dialogs. Custom application and portal pickers have their own integration limits. [Coverage →](docs/FILE-PREVIEWS.md) |
| **[7-Zip archives](config/hypr/archive_manager/README.md)** | Pinned engine and complete source included. Compress, browse, test and extract; select compression methods, passwords, AES encryption, split volumes and CPU threads. Archive jobs use Fusion's animated transfer window and expandable attention queue. No separate 7-Zip installation needed. |
| **File transfers** | Animated transfer-card designs for Fusion Files, built-in archive jobs and Dolphin/KIO, with real progress, pause/cancel where supported, error details and appearance controls. |
| **Fusion Viewer** | Formerly Xetal Images. Centered Fit/100%/zoom/fullscreen/Open toolbar, navigation below the image, GIF playback and a right-click menu for rotation or setting wallpaper. Multiple monitors open the display picker. The file picker fits one display; extra KDE title bars and injected controls default to off. |
| **Capture and sharing** | Alt+F9 screen recording with audio, 64 FPS MP4 saved to Videos by default, area/all-display screenshots, clipboard support and a custom Hyprland screen-share picker. Recording options live in Fusion Settings → Recorder. |
| **Media downloader** | Highlight a YouTube URL and press **Super+Ctrl+P**. The downloader opens with the link filled in. Choose MP3 for Music or MP4 for Videos, then click Download. For a copy-protected video, choose **Watch on YouTube** to open it in your browser. |
| **Kitty** | Matching colors, animated cursor, a draggable scrollback scrollbar and a configurable Fastfetch welcome. |
| **Network Monitor** | Open **Control Panel → Network → Network Monitor** to inspect connections, executable paths and packet bytes. Right-click a connection to exclude its app, ping the peer or trace its route beside the hex/ASCII view. IP registration lookup and persistent system-wide firewall blocks are available, with a separate drop log. |

### ISO Burner

Right-click an ISO in Fusion Files or on the desktop and choose **Burn ISO…**. The image opens in **Control Panel → ISO Burner** with its path already selected.

[![Fusion Files context menu with Burn ISO highlighted just below 7-Zip](docs/screenshots/fusion-files-burn-iso-menu.png)](docs/screenshots/fusion-files-burn-iso-menu.png)

Choose a destination and confirm the write. For this Windows USB, each stage has its own progress bar, from preparing the boot files to writing, syncing and verifying the USB. The operation log shows which files the writer is processing.

[![ISO Burner preparing a direct-boot Windows USB, with separate progress bars for each stage and a timestamped operation log](docs/screenshots/iso-burner-progress.png)](docs/screenshots/iso-burner-progress.png)

### File transfers

Midnight Transit's animated transfer card shows progress, file counts, transferred bytes and speed. Items needing attention expand beneath the same card while other files continue copying. Retry, skip, replace and administrator-access actions stay together with per-item results.

[![Midnight Transit animated transfer card showing a sample copy operation](docs/screenshots/midnight-transit-transfer-card.png)](docs/screenshots/midnight-transit-transfer-card.png)

<details>
<summary>See the expandable attention drawer</summary>

[![Transfer drawer with a successful retry and an existing file awaiting a choice](docs/screenshots/midnight-transit-transfer-detail.png)](docs/screenshots/midnight-transit-transfer-detail.png)

</details>

*These native UI previews use sample jobs; the displayed speed and counts are examples.*

## Shortcuts at a glance

| Shortcut | Action |
| --- | --- |
| **Super (release) / Super+R** | Open or close the Start menu and search |
| **Super+K / Super+A** | Fusion Settings / audio mixer |
| **Super+Q / Super+Enter** | Kitty |
| **Super+E** | Fusion Files |
| **Super+D** | Show/hide Welcome |
| **Super+W** | Wallpaper carousel, slideshow preview and display picker |
| **Alt+Tab / Alt+Shift+Tab** | Switch applications forward/backward |
| **Super+1–0** | Select a cube workspace on the monitor under the pointer |
| **Super+Shift+1–0** | Move the focused window to that workspace |
| **Ctrl+Alt+left mouse drag** | Rotate this monitor's cube |
| **Super+V** | Toggle floating |
| **Super+Z** | Minimize the active window |
| **Super+Ctrl+Z** | Hide/show minimized Fireball and Splat effects |
| **Super+F / Super+B** | Bring to front / send to back |
| **Super+Shift+F** | Toggle fullscreen |
| **Super+left / right mouse drag** | Move / resize a window |
| **Super+C** | Close the focused window |
| **Super+/** | Show window shortcut hints |
| **Super+Ctrl+P** | MP3/MP4 downloader |
| **Print / Shift+Print** | Capture an area / all displays |
| **Alt+F9** | Start/stop recording the monitor under the pointer; save an MP4 with desktop audio |
| **Super+L / Super+M** | Lock / confirm logout |

Turn Cube off for global workspace numbering and add/remove controls. All bindings remain editable in Fusion Settings.

**Super+Shift+S**, which sends a window to Stash, is disabled by default. Enable
**Send window to Stash scratch workspace** in Fusion Settings → Hotkeys to use it.

## Updates that keep your settings

The taskbar's **UPDATE** badge announces a newer desktop release. Opening Desktop Updates checks GitHub again; **Update!** appears only after a successful fresh check. Downloads start when you choose Update, with another release check immediately beforehand. Preparation merges personal settings, builds native components and validates the result. **UPDATE READY** activates at the next Hyprland login, without forcing you to log out.

Click the badge to inspect the live log, check again or queue a rollback. Background checks provide notices; there is no automatic-download setting. The log follows new output, and the main button changes from **Update!** to **Updating…** to **Restart** when ready. Restart requires your confirmation; updates never reboot the computer automatically. A changed compositor requirement shows **SETUP REQUIRED** and opens the graphical installer so the system runtime and desktop move together. KVM component updates are managed separately in Paths & Tools.

Your hotkeys, monitor arrangement, chosen wallpapers, private Dolphin Places and startup preferences are preserved. Conflicting edits stop an update for review. [Update behavior and recovery →](docs/UPDATES.md)

## Documentation

| Guide | Details |
| --- | --- |
| [Changes since 0.0.0.352](docs/CHANGES-SINCE-0.0.0.352.md) | Calendar notes/reminders, Network discovery and saved computers, credentials, sharing Help and home sharing |
| [Recent desktop changes and remaining work](docs/DESKTOP-ROADMAP.md) | November integrations, UI fixes, completed checks, deferred features and ISO rebuild status |
| [Default Settings](docs/DEFAULT_SETTINGS.md) | Save/Load categories, complete value inventory, packages and system settings, factory baseline, recovery and activation timing |
| [Illustrated feature guide](config/hypr/FEATURES.md) | The Fusion Files redesign, recording, window modes, per-monitor cubes and the file engine; also available in the installed profile |
| [Workspace modes](config/hypr/workspaces/README.md) | Per-workspace layouts, mode cycling and independent button settings |
| [Window controls](config/hypr/effects/window_close/README.md) | KDE title bars, Super overlays, app/window overrides and live previews |
| [Window appearance and testing](docs/VISUALS-057.md) | Shape, spacing and persistent focus styling with an interactive preview |
| [Fusion Files](docs/FILES.md) | This PC layouts, drive previews, Network controls, My Google Drive, search and file transfers |
| [Start here: project and AI guide](IA_START_HERE.html) | Offline architecture map, source/live paths, development, privacy, testing and releases; open the HTML in a browser or read its source |
| [Full gallery](docs/GALLERY.md) | Fusion Files layout comparisons, themes, panels, menus, transfer cards and wallpapers |
| [AI theme creation guide](AI_Theme_creation.md) | Complete theme integration map, three-wallpaper requirement, builds and verification |
| [Installer](docs/INSTALLER.md) | GUI choices, pinned runtimes, backups and recovery |
| [Dependencies](docs/DEPENDENCIES.md) | Distro scope, required tools and compatibility checks |
| [Desktop updates](docs/UPDATES.md) | Settings preservation, activation and rollback |
| [KVM Settings](docs/KVM.md) | VM setup, downloads, networking and private state |
| [Control Panel](docs/CONTROL-PANEL.md) | Software discovery, package maintenance, administration tools, RAM Cleaner and Disk Visualizer |
| [Remote desktop](config/hypr/control_panel/rdp/README.md) | RDP and VNC connections, incoming sharing, credentials and status |
| [Picture and video wallpapers](config/hypr/wallpaper/README.md) | Super+W, separate libraries, selector styles, monitor choices and playback |
| [Screen recording](config/hypr/recording/README.md) | Alt+F9, audio, video settings and saved-recording notifications |
| [File previews](docs/FILE-PREVIEWS.md) | Supported applications, Places and preview behavior |
| [Validation](docs/VALIDATION.md) | Test suites and the limits of automated coverage |
| [Desktop reference](config/hypr/README.txt) | Configuration and component layout |

<details>
<summary><strong>Development checks</strong></summary>

```bash
python3 -m unittest discover -s tests -v
./tests/run-desktop-tests.sh
python3 tests/run-file-preview-checks.py
```

The [installer compatibility workflow](.github/workflows/installer-compatibility.yml) includes Arch-family repository checks and legacy Fedora/Debian container jobs. Legacy jobs do not extend the supported distribution list; ongoing validation and maintenance target **Arch Linux and CachyOS**. Graphical login, GPU/driver and physical passthrough testing remain separate.

</details>

## Credits and licenses

Made by **Xetal**, on [Hyprland](https://github.com/hyprwm/Hyprland), with Qt, GTK, Waybar, Kitty, Dolphin and the wider Linux desktop community. Compiz effects retain their original authorship and licenses; the Control Panel includes the CachyOsTools engine. Modern takes visual inspiration from [Noctalia](https://github.com/noctalia-dev/noctalia).

See the [repository license](LICENSE), [third-party notices](THIRD_PARTY_NOTICES.md), [asset manifest](assets-manifest.json) and [distro icon sources](docs/media/distros/README.md). Distribution names and logos identify project platform targets and do not imply endorsement.

Screenshots may show separately installed applications. Echo, XMusic, Linux Studio, Xetal BV and other featured projects are available separately; their presence in the launcher or project gallery does not install them. Personal bookmarks, credentials, browser profiles and runtime caches are excluded from this repository.

<p align="center"><strong>Hyper Fusion · Made for your workspace.</strong><br><a href="https://www.xetal.net/community/site/">Explore Xetal's other projects</a> · <a href="docs/GALLERY.md">See every panel</a></p>

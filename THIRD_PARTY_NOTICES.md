# Third-party notices

The Xetal scripts, custom UI components, installer and configuration are supplied under the repository's MIT license unless otherwise stated. The following components and assets retain their own terms:

- Brazilian Portuguese reuses messages and flag artwork from the bundled CachyOsTools Control Panel. Its original notices and GPL license accompany the backend. Additional messages were drafted with Helsinki-NLP’s OPUS-MT English–Portuguese translation model and edited for Hyper Fusion. [Original catalog](config/hypr/control_panel/backend/translations/cachyostools_pt_BR.ts) · [Model and CC BY 4.0 license](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-pt)

- German reuses translations and flag artwork from the bundled CachyOsTools Control Panel. Additional Spanish and German text was drafted locally with Helsinki-NLP’s OPUS-MT models and edited for Hyper Fusion. [German catalog](config/hypr/control_panel/backend/translations/cachyostools_de.ts) · [English–Spanish model](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-es) · [English–German model](https://huggingface.co/Helsinki-NLP/opus-mt-en-de)

- The Taiwan Mandarin catalog adapts the Simplified Chinese translation using OpenCC’s Taiwan vocabulary and editorial revisions. [OpenCC](https://github.com/BYVoid/OpenCC)
- The Mandarin and Cantonese catalogs were drafted locally with Tencent’s HY-MT1.5 model and edited for Hyper Fusion. [Translation model](https://huggingface.co/tencent/HY-MT1.5-1.8B)

- French and Arabic drafts use Helsinki-NLP’s OPUS-MT models. Hindi drafts use Meta’s M2M-100 model. The translations were generated locally and edited for Hyper Fusion. [English–French model](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-fr) · [English–Arabic model](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-ar) · [M2M-100 model](https://huggingface.co/facebook/m2m100_418M)

- Bengali, Indonesian, Urdu and Thai drafts use Meta’s M2M-100 1.2B model, with revisions to desktop controls and installer prompts. [Translation model](https://huggingface.co/facebook/m2m100_1.2B)

- Japanese, Russian, Korean and Italian drafts use MADLAD-400-3B-MT and M2M-100 1.2B. The installer’s disk and account prompts and common desktop controls include editorial revisions. [MADLAD-400 model](https://huggingface.co/google/madlad400-3b-mt) · [M2M-100 model](https://huggingface.co/facebook/m2m100_1.2B)

- Noto Sans Devanagari, Noto Sans Arabic, Noto Sans Bengali, Noto Nastaliq Urdu and Noto Sans Thai provide offline script coverage. The bundled Bengali and Urdu fonts carry Google Inc.’s 2017–2022 copyright, and the Thai font carries its 2016 copyright. [Font sources](https://github.com/notofonts/noto-fonts/tree/ffebf8c1ee449e544955a7e813c54f9b73848eac/hinted/ttf) · [SIL Open Font License](config/hypr/assets/fonts/NotoSansIndicArabic-LICENSE.txt)

- The Spanish, mainland Chinese, Taiwanese, Hong Kong, Indian, French, Saudi Arabian, Bangladeshi, Indonesian, Pakistani, Thai, Japanese, Russian, South Korean and Italian flag images come from Hampus Borgos’s country-flags collection. [Flag artwork and source information](https://github.com/hampusborgos/country-flags/tree/3e7d4213e5a29c9e46af79243bff8ecb144a4f45)

- Noto Sans CJK 2.004 provides regional glyphs for Simplified Chinese, Taiwan and Hong Kong Traditional Chinese, Japanese and Korean in the offline installer and desktop. [Font source](https://github.com/notofonts/noto-cjk/tree/523d033d6cb47f4a80c58a35753646f5c3608a78) · [SIL Open Font License](config/hypr/assets/fonts/NotoSansCJK-LICENSE.txt)

- **XetalProton integration:** the supplied application backend is integrated into the GPLv3 Control Panel with a native Qt frontend. [Origin and feature coverage](config/hypr/control_panel/proton/README.md) and [original file hashes](config/hypr/control_panel/proton/ORIGIN.json) are retained. The vendored JSON header is **MIT**, copyright Niels Lohmann; its [license](config/hypr/control_panel/proton/third_party/nlohmann/LICENSE.MIT) is included. `stb_image.h` retains its embedded MIT/public-domain notice. Proton, UMU and other downloaded tools retain their respective upstream terms and are not bundled in the desktop source.

- **Compiz Burn:** the native Burn port, particle sprite, native test and extracted option metadata in [`config/hypr/effects/burn`](config/hypr/effects/burn/README.md) are **GPL-2.0-or-later**, not MIT. Original animation code by Erkin Bahceci; particle system and texture by Dennis Kasprzyk. Their notices and the [GPL](config/hypr/effects/burn/COPYING) are included. Binaries are built locally against the supported Hyprland version.
- **Desktop Cube & 3D Windows:** the native adaptation in [`config/hypr/effects/cube`](config/hypr/effects/cube/README.md) is **GPL-2.0-or-later**. Cube geometry: David Reveman / Novell; Compiz sky support: Mirco Müller. 3D equations: Roi Cohen and the contributors in [NOTICE](config/hypr/effects/cube/NOTICE). The original Novell permission notice and [GPL](config/hypr/effects/cube/COPYING) are included. Adapted from the supplied `XetalCompiz_old` source and built locally for the tested Hyprland ABI.

- **Waybar CFFI interface definitions:** based on the [Waybar 0.15 CFFI API](https://github.com/Alexays/Waybar/tree/0.15.0/resources/custom_modules/cffi_example). The upstream MIT notice is preserved in [`LICENSES/Waybar-MIT.txt`](LICENSES/Waybar-MIT.txt).
- **Wayland protocol definitions:** [`config/hypr/share-picker/protocols`](config/hypr/share-picker/protocols) contains upstream definitions from [hyprland-protocols](https://github.com/hyprwm/hyprland-protocols) and [wlr-protocols](https://github.com/swaywm/wlr-protocols). Their copyright/license notices are embedded in the XML files.
- **Gesture test protocols:** [`tests/native/virtual-keyboard-unstable-v1.xml`](tests/native/virtual-keyboard-unstable-v1.xml) comes from [wlroots](https://github.com/swaywm/wlroots/blob/master/protocol/virtual-keyboard-unstable-v1.xml), with its MIT-style notice preserved. The native gesture fixture also uses the existing virtual-pointer definition in `tests/minimize`.
- **Window close adapter:** [`config/hypr/effects/window_close/native`](config/hypr/effects/window_close/native/plugin.cpp) follows the existing native effect adapters and is **GPL-2.0-or-later**, as marked in its source. The [GPL text](config/hypr/effects/burn/COPYING) is included in the repository. Its Python preferences and controls use the repository's MIT license.
- **Cursor probe:** [`config/hypr/runtime/cursor_probe/plugin.cpp`](config/hypr/runtime/cursor_probe/plugin.cpp) follows the native adapters and is **GPL-2.0-or-later**, with the same included [GPL text](config/hypr/effects/burn/COPYING). Its Python drag guard and cursor-file reader use the repository's MIT license.
- **Fira Code Nerd Font:** regular and bold font files are bundled with their [SIL Open Font License](config/hypr/assets/fonts/LICENSE). Copyright © 2014, the Fira Code Project Authors; Nerd Fonts modifications copyright © 2014, Ryan L McIntyre, under the same OFL. Upstream projects: [Fira Code](https://github.com/tonsky/FiraCode) and [Nerd Fonts licensing](https://github.com/ryanoasis/nerd-fonts/blob/master/LICENSE).
- **Inter 4.1:** unmodified Regular, Medium, SemiBold and Bold OpenType fonts from the [official release](https://github.com/rsms/inter/releases/tag/v4.1), bundled under their [SIL Open Font License](config/hypr/assets/fonts/Inter-LICENSE.txt).
- **JetBrains Mono 2.304:** unmodified Regular, Bold, Italic and BoldItalic TrueType fonts from the [official repository](https://github.com/JetBrains/JetBrainsMono/tree/v2.304), bundled under their [SIL Open Font License](config/hypr/assets/fonts/JetBrainsMono-OFL.txt).
- **Wallpaper:** the exact image supplied by the repository owner for this desktop is included under `config/hypr/wallpaper/images`. The code's MIT license does not grant a separate license to the artwork. No third-party authorship or artwork rights are asserted by the installer.
- **BreakPoint wallpapers:** three variants of the owner’s existing desktop artwork, created at their request with the built-in image generator. They preserve the original characters and use new crimson workstation settings. [Prompts](config/hypr/wallpaper/breakpoint/PROMPTS.txt) are included. Original files are not replaced; the code license does not separately license artwork or depicted third-party marks.
- **Leviathan artwork:** three wallpapers generated with the built-in image generator from the owner’s supplied theme concept. [Prompts and provenance](config/hypr/wallpaper/leviathan/prompts.json) are included; icons, cursor vectors and synthesized chimes are repository artwork. Existing native-effect licenses are unchanged.
- **Xetal mascot:** the original transparent PNG supplied by the repository owner is included unchanged in `config/hypr/startup/assets/xetal-mascot.png`. As with the wallpaper, the code's MIT license does not grant a separate license to the artwork.
- **Hyprland:** the unmodified official Arch package **0.56.2-4** and its detached signature are included under [`installer/packages`](installer/packages/README.md). Hyprland is **BSD-3-Clause**, copyright © 2022–2026 vaxerski; its license is reproduced in [`LICENSES/Hyprland-BSD-3-Clause.txt`](LICENSES/Hyprland-BSD-3-Clause.txt) and remains inside the package. [Matching upstream source](https://github.com/hyprwm/Hyprland/tree/efb50993780079460b0cbed1363e2166a2de1d9f).
- **Fedora runtime:** unmodified signed RPMs from giperborey/Hyprland on Fedora COPR are included under [`installer/packages/fedora-44`](installer/packages/fedora-44/README.md). They retain their embedded license notices. Hyprland contains BSD/MIT-family and LGPL-2.1-or-later components; Hyprlang is LGPL-3.0-only. Exact corresponding source RPMs are included in the `sources/` subdirectory. The bundle manifest records hashes, package versions, publisher and source URLs. Other Hyprland ecosystem components retain their BSD-3-Clause/MIT notices; see the bundle inventory.
- **Other desktop system packages:** Qt, GTK, Kitty, Dolphin, Papirus and other desktop dependencies are obtained from the recipient's distribution. Their licenses continue to apply. Bundled KVM components are described separately below.

The owner-provided **Programmer Calculator** source and SVG artwork are integrated under `config/hypr/calculator`, adapted from the owner's `WindowsCalculatorClone` project to the desktop's PyQt6 runtime. This is an independent implementation, not Microsoft's Windows Calculator source. Its personal settings and history are not distributed.

- **7-Zip 26.06:** the full, unmodified upstream source archive, a compiled engine,
  LGPL text, BSD notices and unRAR restriction are included under
  [`config/hypr/archive_manager/vendor`](config/hypr/archive_manager/vendor/License.txt).
  Copyright © 1999–2026 Igor Pavlov and the upstream contributors identified in
  those notices. HyperFusion's optional event/password adapter and offline build
  script are LGPL-2.1-or-later; their complete source is included. Compression
  codecs and archive handlers remain upstream code. The bundled GCC runtime
  uses GPL-3.0 with the GCC Runtime Library Exception; its notices are included
  alongside the engine. See [source and build details](config/hypr/archive_manager/README.md).

The installer includes no browser profiles, account data or application credentials.

- **Ventoy 1.1.18:** the unmodified official Linux release is bundled under
  [`config/hypr/control_panel/ventoy/vendor`](config/hypr/control_panel/ventoy/README.md).
  Ventoy's own code is GPL-3.0-or-later; incorporated projects retain their
  respective GPL, LGPL, BSD, MIT and other upstream terms. The full upstream
  [`License` directory](config/hypr/control_panel/ventoy/vendor/License) is included.
  [Corresponding tagged release source and build scripts](https://github.com/ventoy/Ventoy/tree/v1.1.18)
  and its [source archive](https://github.com/ventoy/Ventoy/archive/refs/tags/v1.1.18.tar.gz)
  are available separately from upstream at no charge. The local GPL Control Panel
  integration does not alter Ventoy's engine. Version, hash and notice provenance
  are documented in the bundle guide.

## KVM components

The integrated vmstart_2 backend records its origin in `config/hypr/kvm/backend/ORIGIN.json`. The separately compressed components include their upstream license files and dependency notices. QEMU and the prepared Linux KVM sources retain their GPL notices; EDK II/OVMF, libtpms/swtpm and OpenCore retain their respective upstream notices. Looking Glass includes its GPL license and custom Linux client source. OpenCore's bundled validator carries its BSD 3-Clause license and a version/hash manifest.

Component source packages and matching version metadata are distributed through the KVM release service. Guest OS installation media, personal TPM/firmware state, and the publisher's private signing key are not included in the desktop distribution.

- **Debian runtime:** [native Debian 13 packages](installer/packages/debian-13/README.md) combine documented local Debian backports with unmodified trixie-backports packages. Embedded notices remain in every DEB. Exact corresponding original sources, Debian packaging/patches and Kitty Go dependency sources are included separately under `installer/packages/debian-13/sources`; the runtime manifest records their hashes.

# Hyper Fusion display languages

Choose the display language for your account in **Fusion Settings → Language**. The first screen of the installer for the next online and offline ISOs offers the same choices.

| Language | Name in the picker | Locale |
| --- | --- | --- |
| <img src="../config/hypr/language/flags/us.png" width="24" alt="United States flag" /> English | English (United States) | `en_US` |
| <img src="../config/hypr/language/flags/br.png" width="24" alt="Brazil flag" /> Brazilian Portuguese | Português (Brasil) | `pt_BR` |
| <img src="../config/hypr/language/flags/es.png" width="24" alt="Spain flag" /> Spanish | Español (España) | `es_ES` |
| <img src="../config/hypr/language/flags/de.png" width="24" alt="Germany flag" /> German | Deutsch (Deutschland) | `de_DE` |
| <img src="../config/hypr/language/flags/cn.png" width="24" alt="China flag" /> Mandarin (Simplified Chinese) | 普通话（简体中文） | `zh_CN` |
| <img src="../config/hypr/language/flags/tw.png" width="24" alt="Taiwan flag" /> Mandarin (Taiwan, Traditional Chinese) | 繁體中文（台灣） | `zh_TW` |
| <img src="../config/hypr/language/flags/hk.png" width="24" alt="Hong Kong flag" /> Cantonese (Hong Kong Traditional Chinese) | 廣東話（香港繁體） | `yue_HK` |
| <img src="../config/hypr/language/flags/in.png" width="24" alt="India flag" /> Hindi | हिन्दी (भारत) | `hi_IN` |
| <img src="../config/hypr/language/flags/fr.png" width="24" alt="France flag" /> French | Français (France) | `fr_FR` |
| <img src="../config/hypr/language/flags/sa.png" width="24" alt="Saudi Arabia flag" /> Modern Standard Arabic | العربية الفصحى | `ar_SA` |
| <img src="../config/hypr/language/flags/bd.png" width="24" alt="Bangladesh flag" /> Bengali | বাংলা (বাংলাদেশ) | `bn_BD` |
| <img src="../config/hypr/language/flags/id.png" width="24" alt="Indonesia flag" /> Indonesian | Bahasa Indonesia | `id_ID` |
| <img src="../config/hypr/language/flags/pk.png" width="24" alt="Pakistan flag" /> Urdu | اردو (پاکستان) | `ur_PK` |
| <img src="../config/hypr/language/flags/th.png" width="24" alt="Thailand flag" /> Thai | ไทย (ประเทศไทย) | `th_TH` |
| <img src="../config/hypr/language/flags/jp.png" width="24" alt="Japan flag" /> Japanese | 日本語（日本） | `ja_JP` |
| <img src="../config/hypr/language/flags/ru.png" width="24" alt="Russia flag" /> Russian | Русский (Россия) | `ru_RU` |
| <img src="../config/hypr/language/flags/kr.png" width="24" alt="South Korea flag" /> Korean | 한국어 (대한민국) | `ko_KR` |
| <img src="../config/hypr/language/flags/it.png" width="24" alt="Italy flag" /> Italian | Italiano (Italia) | `it_IT` |

After saving a desktop language, a dialog in the chosen language offers **Log out now** and **Log out later**. Choosing later keeps the preference for the next sign-in. A new login picks up the choice in preloaded applications and Waybar. Keyboard layouts, shortcut IDs, mounted volume names, account names and filenames have their own settings.

The installer saves the selected locale in the installed system's `locale.conf` and desktop preference, and uses it to create the new user's XDG folders. All 18 locales are generated on fresh installs. If the system lacks Bengali or Urdu translations for standard folders, Fusion supplies those names when it creates the account’s first folder map. An existing installation keeps its XDG folder map. The system sign-in screen reads the system locale before a user is authenticated.

## Adding or maintaining a language

The registry is in `config/hypr/language/languages.json`. Add the native language name, locale and a local flag image. English is the source text. Each additional language has its own UTF-8 JSON catalog named after its locale. The integrated Control Panel also loads the original Qt context translations under `control_panel/backend/translations`. Keep their original license and context information. Portuguese drafts for additional strings were produced locally with Helsinki-NLP's OPUS-MT English–Portuguese model. You can edit the shipped translations directly. [OPUS-MT model and attribution](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-pt)

The Python, Qt and GTK language selectors and the offline guide generator read the registry. Add a catalog with the same source keys, publish its offline guide editions, and extend the language tests. Spanish, German, Mandarin and Cantonese include locally generated drafts and editorial revisions. Mandarin has separate catalogs for mainland Simplified Chinese and Taiwan Traditional Chinese. Taiwan uses regional terms such as 檔案, 資料夾 and 控制台. Cantonese has its own Hong Kong vocabulary and Traditional Chinese catalog. The desktop and the offline installer select the matching regional face of the bundled Noto Sans CJK font. Both Traditional Chinese choices can use Qt’s Taiwan translations for standard dialogs. Hindi, French, and Modern Standard Arabic include locally translated drafts with editorial revisions. The installer bundles Noto Sans Devanagari and Noto Sans Arabic so both scripts appear in the initial picker. Arabic uses the Saudi Arabia locale for regional formatting. Bengali, Indonesian, Urdu, and Thai also have locally drafted and edited catalogs. The installer bundles Noto Sans Bengali, Noto Nastaliq Urdu, and Noto Sans Thai. Arabic and Urdu navigation reads right to left. Device paths and shell examples keep their left-to-right order. Japanese and Korean use the Japanese and Korean faces in the bundled Noto Sans CJK collection. Russian and Italian use the bundled desktop font. All four use Qt’s translations for standard dialogs. Native-speaker feedback on terminology and longer descriptions is welcome. Bind editable defaults with both their stable ID and original wording. The hotkey labels use pgettext so a personal rename survives a language change.

The `qtbase_*.ts` files under `config/hypr/language/` supply standard Qt buttons and file dialogs for Bengali, Hindi, Indonesian, Urdu, and Thai. Run `lrelease6` on the edited TS file and copy the resulting QM to each standalone installer. Qt uses a system translation when available.

Mark the authored caption where it is displayed. Python uses `tr` from `language.fusion_language`, native Qt uses `FusionI18n::text`, and native GTK uses `fusion_gtk_text`. Keep action IDs, translated labels, executable names and user-provided names in separate fields. Format translated templates with named Python fields or numbered Qt arguments after lookup. Keep shortcuts, environment variables, protocol tokens and commands in examples intact. Supply distinct messages for singular and plural counts. Localize `Name` and `Comment` in desktop entries using freedesktop locale keys.

Keep the frameless Waybar quick panel’s window title stable. Hyprland uses it to place the window, while the heading inside the panel carries the translation. For native Qt pages that use inherited `tr()`, declare a project translation context with `Q_DECLARE_TR_FUNCTIONS`. Render the page in the selected language and check the text again after data loads. This covers painted headings, model headers, status messages and buttons populated from metadata.

Run these commands from the desktop checkout after editing the catalog or offline guides.

```sh
python config/hypr/tour/build_content.py
python config/hypr/language/build_guides.py
python -m unittest discover -s tests -p test_display_language.py -v
```

The installer builder's `src/language` and ISO Studio's `studio/engine/src/language` carry the registry, Python runtime, flags and catalog for their standalone live environments. Keep both in sync when changing these resources. The desktop account-picture gallery reads `config/hypr/account_avatars/assets/labels.json`. Each builder carries the same labels in `src/language/account_pictures.json` so the live picker can use them with older desktop bundles. Both pickers search translated and original names. In each installer preview, select the language, review the partition confirmation, and check that the keyboard and time zone keep their own values. Boot both final images, including the offline image with its network adapter disconnected. Check the installed account after signing in. Visible text inside screenshots and screencasts comes from the original capture. Captions and written instructions have their own translations.

A working-tree export can contain files that only its owner can read. In both image builders the staged desktop sources must be readable by the account being installed. Test a complete installation as an ordinary account. Boot the installed disk and check the language on the sign-in screen and inside the session. The greetd service omits language variables when it launches the greeter, so the pre-login screen reads the installed system locale directly.

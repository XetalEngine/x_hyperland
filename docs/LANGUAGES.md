# Hyper Fusion display languages

Fusion Settings → Language stores the account's selection. The choices are English (United States), Português (Brasil), Español (España), and Deutsch (Deutschland). Each entry displays its own flag and native name. After saving, a dialog in the chosen language offers **Log out now** and **Log out later**. Choosing later keeps the preference for the next sign-in. A new login picks up the choice in preloaded applications and Waybar. Keyboard layouts, shortcut IDs, mounted volume names, account names and filenames have their own settings.

The live online and offline installers ask for the language before opening the disk wizard. The selected locale goes into the installed system's locale.conf, the new user's XDG folders and the desktop preference. All four locales are generated on fresh installs. An existing installation keeps its XDG folder map. The system sign-in screen reads the system locale before a user is authenticated.

## Adding or maintaining a language

The registry is in `config/hypr/language/languages.json`. Add the native language name, locale and a local flag image. English is the source text. The translated catalogs are `pt_BR.json`, `es_ES.json`, and `de_DE.json`. The integrated Control Panel also loads the original Qt context translations under `control_panel/backend/translations`. Keep their original license and context information. Portuguese drafts for additional strings were produced locally with Helsinki-NLP's OPUS-MT English–Portuguese model. You can edit the shipped translations directly. [OPUS-MT model and attribution](https://huggingface.co/Helsinki-NLP/opus-mt-tc-big-en-pt)

The Python, Qt and GTK language selectors and the offline guide generator read the registry. Add a catalog with the same source keys, publish its offline guide editions, and extend the language tests. Spanish and German include locally generated drafts and editorial revisions. Native-speaker feedback on terminology and longer descriptions is welcome. Bind editable defaults with both their stable ID and original wording. The hotkey labels use pgettext so a personal rename survives a language change.

Mark the authored caption where it is displayed. Python uses `tr` from `language.fusion_language`, native Qt uses `FusionI18n::text`, and native GTK uses `fusion_gtk_text`. Keep action IDs, translated labels, executable names and user-provided names in separate fields. Format translated templates with named Python fields or numbered Qt arguments after lookup. Keep shortcuts, environment variables, protocol tokens and commands in examples intact. Supply distinct messages for singular and plural counts. Localize `Name` and `Comment` in desktop entries using freedesktop locale keys.

Keep the frameless Waybar quick panel’s window title stable. Hyprland uses it to place the window, while the heading inside the panel carries the translation. For native Qt pages that use inherited `tr()`, declare a project translation context with `Q_DECLARE_TR_FUNCTIONS`. Render the page in the selected language and check the text again after data loads. This covers painted headings, model headers, status messages and buttons populated from metadata.

Run these commands from the desktop checkout after editing the catalog or offline guides.

```sh
python config/hypr/tour/build_content.py
python config/hypr/language/build_guides.py
python -m unittest discover -s tests -p test_display_language.py -v
```

The installer builder's `src/language` and ISO Studio's `studio/engine/src/language` carry the registry, Python runtime, flags and catalog for their standalone live environments. Keep both in sync when changing these resources. In each installer preview, select the language, review the partition confirmation, and check that the keyboard and time zone keep their own values. Boot both final images, including the offline image with its network adapter disconnected. Check the installed account after signing in. Visible text inside screenshots and screencasts comes from the original capture. Captions and written instructions have their own translations.

A working-tree export can contain files that only its owner can read. In both image builders the staged desktop sources must be readable by the account being installed. Test a complete installation as an ordinary account. Boot the installed disk and check the language on the sign-in screen and inside the session. The greetd service omits language variables when it launches the greeter, so the pre-login screen reads the installed system locale directly.

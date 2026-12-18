# Network sharing guide

`index.html` is a local, responsive guide shared by Fusion Files and Control
Panel. Fusion Files opens `#windows` from the Help button beside Other
Connections; Network Shares opens `#linux`. `guide.h` resolves the resource from
each application's profile root and reports missing files or launch failures.
The guide uses the default HTML browser through an asynchronous `xdg-open`
launch, with no local server or remote assets. The complete encoded URI keeps
the Windows/Linux section and handles spaces or `#` in the profile path.
Launch failures are reported, and stale cached activation/workspace tokens
are removed from the opener's environment.

Windows, Linux and troubleshooting sections use ordinary fragment links. They
also work without JavaScript (all sections remain readable). Screenshots enlarge
in an accessible native HTML dialog; Escape closes it. Copy buttons have a
selection-based fallback when the browser denies the Clipboard API. Official
reference links are optional and require internet; all instructions and pictures
are bundled offline.

The original twelve screenshots were supplied on December 4, 2026. The
December 13 screenshot shows the Everyone group and its three Allow boxes. The older Public-profile and refused-home
screenshots are labeled as reference/history so they do not contradict the
current instructions. New screenshots illustrate Windows local accounts,
share permissions, successful discovery and the sign-in prompt.

Linux instructions reflect the current Control Panel: Enable Server starts
Samba/nmb; discovery setup is a separate explicit terminal step with Avahi and
wsdd. Open Firewall handles Samba only. The guide lists the additional mDNS and
WS-Discovery ports and does not claim that the older Control Panel scanner uses
WS-Discovery. Opening Help never installs packages, changes firewall rules or
enables sharing.

Validation: the Fusion Files network test clicks the real Help control and
checks the opener's actual argument using a disposable launcher. Separate
checks cover the Linux section, encoded paths and launch failures. Chromium
checks cover all three sections at widths
1440, 760 and 390, image loading, enlargement, Escape and copying commands.
Control Panel's `network_share_paths` tests cover home/parent shares, shorthand,
invalid paths and retained system-path protection. A native panel probe checks
the Linux help destination and My home button, then cancels the share dialog.

## Google Drive setup

`google-drive.html` follows the same four steps as the native setup dialog:
Enable Drive API, set up Google Auth Platform, add a test account, then prepare
Drive access / create a Desktop app / download and import JSON. Personal mode
remains an optional alternative after the main walkthrough. The dialog links
straight to Branding, test users, Data Access, the Desktop client and download
pictures. A normal section anchor works without JavaScript; an optional
`?project=` keeps Console links in the imported client's project. Older
`#project=` links still work. Console links do not automate Google account
changes or infer that a step has been completed.

The copy button uses the exact Drive scope and falls back to selecting the text
when clipboard access is unavailable. Pictures enlarge in a native HTML dialog
with a Close button and Escape; without JavaScript the image link still works.
The native dialog opens centered in two columns (steps 1–3 on the left, a wider
step 4 on the right), sized to fit a 1080p desktop without scrolling. Its height
follows the themed content so the footer stays close to the instructions. Spare
width is used before scrolling is introduced. Narrow windows stack the steps and retain
a scroll fallback. Connect / Cancel stay visible, and quick JSON import remains
at the top. A scoped Hyprland rule centers this dialog and excludes it from old
window geometry restoration; other platforms center it in the monitor work area.

The December 18, 2026 screenshots were used as setup references. Four edited
images were made with the built-in imagegen tool; the following are the final
edit prompts (all also required preserving the rest of the UI, wording and
composition):

- `images/drive-add-user.png`: Replace only the email typed in the input with
  `mygoogleaccount@gmail.com`; remove the original email completely.
- `images/drive-data-access.png`: Replace the browser address bar's project ID
  with `my-fusion-drive-123456`; preserve Data Access and Add or remove scopes.
- `images/drive-clients.png`: Replace the browser address bar's project ID with
  `my-fusion-drive-123456`; preserve Clients and the Create client button.
- `images/drive-download-json.png`: Replace both blurred credential value areas
  with opaque panel backgrounds and the text `Your client ID (hidden)` and
  `Your client secret (hidden)`; preserve Download JSON and OK. The input was
  the already-redacted bundled screenshot, not an unredacted credential image.

No real email, project ID or credential was added to these example images.
The original unredacted attachments are not bundled. Earlier consent-screen
and Desktop client screenshots remain in use. Native regression checks cover
quick/regular JSON import, malformed credentials, project-aware buttons and
picture links, copying the exact scope, and access to every field on short
windows. Browser checks cover 390 / 760 / 1440 px widths, image loading and
Escape, project validation, clipboard fallback and no-JavaScript anchors.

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

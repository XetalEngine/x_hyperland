# System Monitor

**Fusion Settings → System → System Monitor → Configure…** selects the app used
by the dashboard and its hotkey (normally **Super+Esc**). Changing the app keeps
the user's hotkey and window rules. **Set Default** resets this action only.

**Run as sudo** opens the graphical administrator password dialog. Graphical
launches must use askpass even if they inherited a terminal: otherwise sudo can
wait for a password in a terminal the user cannot see. The launcher grants root
access to the current XWayland display for the application's lifetime and
removes only grants that it created. Bundled Qt plugin/theme variables are
cleared so AppImages use their own libraries.

For AppImages, **Extract AppImage before launching as sudo** is on by default.
It uses the AppImage runtime's extraction mode to avoid FUSE mount restrictions.
This setting is specific to the configured command. Failed application launches
show a notification and write a private log at
`~/.local/state/hyperfusion/administrator-launch.log`.

**Remember administrator authorization for this app** is separate and off by
default. Saving it authenticates through sudo and installs one user-specific
rule, validated with `visudo`, under `/etc/sudoers.d/hyperfusion-monitor-UID`.
It supports a native executable or AppImage without arguments. The rule permits
only that exact executable's SHA-256 digest, with no arguments, and uses
`fdexec=always` so sudo executes the verified file descriptor. It does not grant
passwordless access to `env`, Python, a shell wrapper, or the installer helper.
Do not replace this with a path-only rule for a user-writable AppImage.

Updating/replacing the binary invalidates its approval. Reopen Configure and
enable the checkbox again to approve the new version. Clearing the checkbox or
using Set Default removes this feature's rule after authentication. Existing
administrator rules are never edited. No password is stored. A checked **Run as
sudo** alone does not create a passwordless rule.

The app command is saved in the existing hotkey configuration; compatibility
preferences live in `control_center/state/system-monitor.json`. Both survive
desktop updates and are included in Default Settings' desktop category.
Administrator approval is deliberately machine-local and is not granted by
loading a settings archive; it must be approved again on another machine.

Checks (all policies and commands are fixtures; these tests never edit the host
sudoers configuration):

```sh
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/control_center -p 'test_monitor*.py' -v
python3 -m unittest discover -s config/hypr/scripts -p test_xsudo.py -v
```

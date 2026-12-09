# Welcome

On a fresh install, Welcome opens in the center of the primary display on its first numbered workspace. With Cube enabled, this is the workspace labeled **1** on that display. The window uses the current desktop theme.

Each topic has a **Read guide** button for its illustrated offline guide and an **Open Settings** button for the corresponding live control. Set a monitor’s refresh rate, choose the workspace’s window mode, pick a minimize style, or turn the desktop cube. The cube guide shows how to add a workspace with the Waybar **+** button. **Take the full tour** opens the searchable desktop guide. The two help buttons open the Echo and Discord download pages so you can contact **xetal**.

Welcome opens at the first sign-in after upgrading from the original dashboard, including for people who disabled that dashboard. **Show this at login** saves immediately to `control_panel/state/desktop-welcome.json` and shares its preference with **Control Panel → Startup Applications**. Later updates keep this choice. **Super+D** opens Welcome manually, brings it forward, or closes it when focused. Escape and Close dismiss it for the current session.

The original consoles and project gallery are archived in this directory. Their special-workspace rules are commented out in `window-rules.conf`. Welcome uses a single floating window.

Run the startup tests from the repository root with `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s config/hypr/startup`.

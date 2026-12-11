#!/usr/bin/env bash
# Own only the processes started here. Stop them when this Hyprland instance ends.
# Never change KDE, shared GTK/Qt settings, D-Bus activation variables or service configuration.
set -euo pipefail
umask 077

[[ -n "${HYPRLAND_INSTANCE_SIGNATURE:-}" && -n "${XDG_RUNTIME_DIR:-}" ]] || exit 1
instance_dir="$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE"
[[ -S "$instance_dir/.socket.sock" ]] || exit 1

exec 9>"$instance_dir/isolated-helpers.lock"
flock -n 9 || exit 0
config_dir="$HOME/.config/hypr"
case ":${PATH:-}:" in
    *":$config_dir/desktop/bin:"*) ;;
    *) export PATH="$config_dir/desktop/bin:${PATH:-/usr/bin:/bin}" ;;
esac
# Use an absolute interpreter so login helpers have a usable sys.executable.
session_python=/usr/bin/python3

# Freeze the file-log preference for this login, including helper restarts.
# No running applications need to be restarted when the preference is changed.
session_logs_disabled=$("$session_python" "$config_dir/scripts/runtime-log-guard.py" --begin-session) || session_logs_disabled=0
session_log() {
    if [[ "$session_logs_disabled" == 1 ]]; then
        printf '%s' /dev/null
    else
        printf '%s/%s' "$instance_dir" "$1"
    fi
}

# Prepared updates activate before any session helper or native effect is loaded.
# A replaced launcher is re-executed; applications are never logged out by updates.
if [[ "${XETAL_UPDATE_ACTIVATED:-}" != 1 ]]; then
    update_result=0
    "$session_python" "$config_dir/updates/service.py" --activate >"$(session_log update-activation.log)" 2>&1 || update_result=$?
    if [[ "$update_result" == 20 ]]; then
        hyprctl reload >>"$(session_log update-activation.log)" 2>&1 || true
        exec 9>&-
        export XETAL_UPDATE_ACTIVATED=1
        exec bash "$config_dir/scripts/session.sh"
    fi
fi
unset XETAL_UPDATE_ACTIVATED

# Apply a reviewed settings archive before any preference-writing helper starts.
# A reset never logs the user out or hot-swaps a native plugin.
settings_result=0
"$session_python" "$config_dir/settings_profiles/cli.py" activate >"$(session_log settings-activation.log)" 2>&1 || settings_result=$?
if [[ "$settings_result" == 20 ]]; then
    hyprctl reload >>"$(session_log settings-activation.log)" 2>&1 || true
elif [[ "$settings_result" != 0 ]]; then
    notify-send -a 'Fusion Settings' 'Settings could not be loaded' 'Your previous settings were restored. See Default Settings for the recovery details.' || true
fi
children=()

cleanup() {
    # logind, the compositor and a repeated power action may signal us together.
    trap '' HUP INT TERM
    trap - EXIT
    "$session_python" "$config_dir/scripts/stop_session_helpers.py" "${children[@]}"
}
trap cleanup EXIT
trap 'exit 0' INT TERM HUP

export XDG_CURRENT_DESKTOP=Hyprland
export XDG_SESSION_DESKTOP=Hyprland
export XDG_SESSION_TYPE=wayland

# Register for confirmed power actions before startup apps can open. The same
# connection closes on logout or a compositor crash, even with stale socket files.
"$session_python" "$config_dir/scripts/session_shutdown.py" "$instance_dir/.socket2.sock" 9>&- &
watcher=$!
children+=("$watcher")

# Complete an existing KDE wallet's PAM handoff after Wayland is ready and
# before desktop clients can activate a different credential store.
"$session_python" "$config_dir/login/keyring_session.py" --session \
    >"$(session_log keyring-session.log)" 2>&1 9>&- || true

"$session_python" "$config_dir/settings_profiles/cli.py" audio >"$(session_log settings-audio.log)" 2>&1 9>&- &
children+=("$!")

# Fresh accounts need their standard folders before Files and desktop helpers
# start. Existing XDG locations and opt-outs are preserved; failure is nonfatal.
"$session_python" "$config_dir/scripts/user-directories.py" \
    >"$(session_log user-directories.log)" 2>&1 || true

"$session_python" "$config_dir/desktop_services/browser_links.py" --session \
    >"$(session_log browser-links.log)" 2>&1 9>&- &
children+=("$!")

# Claim notifications before Waybar, updater notices or startup apps can cause
# D-Bus to activate an unthemed default SwayNC. Wait for both its bus names.
rm -f -- "$instance_dir/notifications-ready.json"
"$session_python" "$config_dir/scripts/notification-session.py" \
    >"$(session_log notification-session.log)" 2>&1 9>&- &
children+=("$!")
"$session_python" "$config_dir/scripts/notification-session.py" --wait-ready \
    >>"$(session_log notification-session.log)" 2>&1 || true

# Calendar reminders remain active independently of cached Settings windows.
PYTHONPATH="$config_dir" "$session_python" -m calendar_notes.service \
    >"$(session_log calendar-notes.log)" 2>&1 9>&- &
children+=("$!")

# Native effects start before slower artwork/theme helpers. Each loader waits
# for compositor readiness, serializes builds/loads and retries startup failures.
"$session_python" "$config_dir/effects/burn/controller.py" --session >"$(session_log burn.log)" 2>&1 9>&- &
children+=("$!")

# Each output has its own optional cube; this loader exits with the compositor.
"$session_python" "$config_dir/effects/cube/controller.py" --session >"$(session_log cube.log)" 2>&1 9>&- &
children+=("$!")

# Native minimize requests and fireballs belong to this compositor only.
"$session_python" "$config_dir/effects/minimize/controller.py" --session >"$(session_log minimize.log)" 2>&1 9>&- &
children+=("$!")

# Original Compiz spring deformation; lifetime belongs to this compositor.
"$session_python" "$config_dir/effects/wobbly/controller.py" --session >"$(session_log wobbly.log)" 2>&1 9>&- &
children+=("$!")

# A modifier-held close button complements applications without title bars.
"$session_python" "$config_dir/effects/window_close/controller.py" --session >"$(session_log window-close.log)" 2>&1 9>&- &
children+=("$!")

# Restore saved video wallpapers and follow monitor/battery changes.
PYTHONPATH="$config_dir" "$session_python" -m wallpaper.video >"$(session_log video-wallpapers.log)" 2>&1 9>&- &
children+=("$!")

# Persistent monitor/power preferences and optional Control Panel → RDP hosting.
PYTHONPATH="$config_dir" "$session_python" -m desktop_services.monitor_hardware >"$(session_log monitor-picture.log)" 2>&1 9>&- &
children+=("$!")
PYTHONPATH="$config_dir" "$session_python" -m desktop_services.power >"$(session_log power-settings.log)" 2>&1 9>&- &
children+=("$!")
PYTHONPATH="$config_dir" "$session_python" -m desktop_services.remote >"$(session_log remote-desktop.log)" 2>&1 9>&- &
children+=("$!")

# Original welcome melody, once per compositor. Its player stops on logout.
"$session_python" "$config_dir/sounds/play.py" --startup >"$(session_log sounds.log)" 2>&1 9>&- &
children+=("$!")

# Own standard folder/reveal requests before startup apps can activate another
# manager on the shared user bus. Closing Files windows keeps this router alive.
"$config_dir/scripts/files.sh" --service >"$(session_log file-manager.log)" 2>&1 9>&- &
children+=("$!")

# File dialogs and geometry memory belong to this login, never a user service.
"$session_python" "$config_dir/file_manager/portal.py" >"$(session_log file-picker.log)" 2>&1 9>&- &
children+=("$!")
# A portal activated from a TTY before login lacks ScreenCast. Repair that
# activation after Hyprland publishes its environment and before startup apps
# cache an X11 fallback. Service settings and other desktops are preserved.
"$session_python" "$config_dir/scripts/portal-session.py" \
    >"$(session_log portal-session.log)" 2>&1 || true
"$session_python" "$config_dir/runtime/window_memory/service.py" >"$(session_log window-memory.log)" 2>&1 9>&- &
children+=("$!")

# Keep new X11 clients working if this compositor's primary socket pathname
# disappears. The helper verifies its backup listener and stops at logout.
"$session_python" "$config_dir/scripts/xwayland-session.py" --session >"$(session_log xwayland-session.log)" 2>&1 9>&- &
children+=("$!")

# Keep compositor and our session logs from filling the user runtime tmpfs.
# This helper also follows the compositor socket when enabled during a session.
"$session_python" "$config_dir/scripts/runtime-log-guard.py" --session >/dev/null 2>&1 9>&- &
children+=("$!")

# Opt-in sign-in artwork is a public copy; private home settings stay private.
"$session_python" "$config_dir/login/profile.py" >"$(session_log sign-in-artwork.log)" 2>&1 || true

"$session_python" "$config_dir/updates/service.py" --serve >"$(session_log desktop-updates.log)" 2>&1 9>&- &
children+=("$!")

# Rebuild the profile-local palette plugins if the installed Qt version changed.
if ! "$session_python" "$config_dir/theme/build.py" >"$(session_log theme-build.log)" 2>&1; then
    printf '%s\n' 'Theme plugin rebuild failed; see theme-build.log. Session tools will still start.' >&2
fi

# User-configured startup applications belong to this Hyprland session.
"$session_python" "$config_dir/control_panel/startup.py" --session >"$(session_log panel-startup.log)" 2>&1 9>&- &
children+=("$!")

# Keep the apps selected in RAM Cache ready without mapping windows.
"$session_python" "$config_dir/session_ui/preload.py" >"$(session_log session-ui-preload.log)" 2>&1 9>&- &
children+=("$!")

# Experimental hover captures / capture indicator are paused. Focus is applied
# through the normal configuration and Window appearance; no daemon is needed.
# "$session_python" "$config_dir/visuals/service.py" >"$(session_log visuals.log)" 2>&1 9>&- &
# children+=("$!")

# A resident switcher receives ordered key events, including a very quick Super release.
"$config_dir/scripts/app-switcher.sh" >"$(session_log switcher.log)" 2>&1 9>&- &
children+=("$!")

# Clipboard history is private to this login. Ordinary entries stay in memory.
"$config_dir/scripts/clipboard-history.sh" --serve >"$(session_log clipboard-history.log)" 2>&1 9>&- &
children+=("$!")

# Plain left-drag near the top of floating windows; idle between click events.
"$session_python" "$config_dir/scripts/floating-drag.py" >"$(session_log floating-drag.log)" 2>&1 9>&- &
children+=("$!")

# File-operation progress uses the standard job interface and ends with this session.
"$config_dir/scripts/file-progress.sh" >"$(session_log file-progress.log)" 2>&1 9>&- &
children+=("$!")

# Recover a crashed bar inside this session; logout stops the owner and its bar.
"$session_python" "$config_dir/scripts/waybar-session.py" \
    >"$(session_log waybar-supervisor.log)" 2>&1 9>&- &
children+=("$!")

# Wallpaper renderer belongs to this session and reads only the Hyprland profile.
if ! pgrep -u "$UID" -x hyprpaper >/dev/null; then
    hyprpaper --config "$config_dir/wallpaper/hyprpaper.conf" \
        >"$(session_log hyprpaper.log)" 2>&1 9>&- &
    children+=("$!")
fi

# Native right-click menus receive input only on the uncovered wallpaper.
"$config_dir/scripts/desktop-menu.sh" >"$(session_log desktop-menu.log)" 2>&1 9>&- &
children+=("$!")

# A real tray network applet, owned by this Hyprland session only.
if ! pgrep -u "$UID" -x nm-applet >/dev/null; then
    XDG_CONFIG_HOME="$config_dir/apps" GSETTINGS_BACKEND=keyfile GTK_THEME="${GTK_THEME:-Adwaita:dark}" nm-applet --indicator \
        >"$(session_log network-applet.log)" 2>&1 9>&- &
    children+=("$!")
fi

# Do not replace an authentication agent that is already running.
if ! pgrep -u "$UID" -f '^/usr/(lib|libexec)/(polkit-gnome/polkit-gnome-authentication-agent-1|polkit-gnome-authentication-agent-1|policykit-1-gnome/polkit-gnome-authentication-agent-1|polkit-kde-authentication-agent-1|kf6/polkit-kde-authentication-agent-1|hyprpolkitagent)( |$)' >/dev/null; then
    for agent in /usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1 \
                 /usr/libexec/polkit-gnome-authentication-agent-1 \
                 /usr/lib/policykit-1-gnome/polkit-gnome-authentication-agent-1 \
                 /usr/libexec/hyprpolkitagent; do
        if [[ -x "$agent" ]]; then
            "$agent" >"$(session_log polkit-agent.log)" 2>&1 9>&- &
            children+=("$!")
            break
        fi
    done
fi

wait "$watcher"

"""Legacy remote-hosting shortcuts continue in the existing native RDP tool."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import app


class DesktopRoutesTests(unittest.TestCase):
    def test_theme_shortcuts_select_section_without_applying_settings(self):
        for section in ('minimize','start-menu','cube'):
            theme = Mock()
            window = SimpleNamespace(pages={'theme': theme}, switch=Mock())
            with patch.object(app.QApplication, 'platformName', return_value='offscreen'):
                app.Window.request(window, {'tab': 'hotkeys', 'theme_section': section})
            window.switch.assert_called_once_with('theme')
            theme.open_section.assert_called_once_with(section)
            theme.apply.assert_not_called()

    def test_refresh_rate_search_focuses_the_display_control_without_applying_changes(self):
        displays = Mock()
        window = SimpleNamespace(pages={'displays': displays}, switch=Mock(), refresh_timer=Mock(), refresh_current=Mock())
        with patch.object(app.QApplication, 'platformName', return_value='offscreen'):
            app.Window.request(window, {'tab': 'refresh-rate'})
        window.switch.assert_called_once_with('displays')
        displays.focus_refresh_rate.assert_called_once_with()
        displays.apply.assert_not_called()

    def test_cube_shortcut_opens_the_cube_editor_inside_window_effects(self):
        effects = Mock()
        theme = SimpleNamespace(tabs=Mock(), appearance=effects)
        app.ThemePage.open_section(theme, 'cube')
        theme.tabs.setCurrentWidget.assert_called_once_with(effects)
        effects.tabs.setCurrentWidget.assert_called_once_with(effects.cube)

    def test_legacy_remote_shortcut_opens_control_panel(self):
        with patch.object(app, 'launch') as launch:
            app.Window.switch(SimpleNamespace(), 'remote-desktop')
        launch.assert_called_once_with([str(app.keys.ROOT/'scripts/control-panel.sh'), '--section', 'rdp-host'])

    def test_remote_ipc_request_does_not_raise_settings_over_the_panel(self):
        window = SimpleNamespace(pages={}, switch=Mock())
        with patch.object(app, 'BarActivation') as activation:
            app.Window.request(window, {'tab': 'remote-desktop'})
        window.switch.assert_called_once_with('remote-desktop')
        activation.assert_not_called()


if __name__ == '__main__': unittest.main()

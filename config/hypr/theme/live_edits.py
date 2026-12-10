"""Connect a detailed editor's validated changes to its Theme window."""
from PyQt6.QtWidgets import QWidget


class LiveSettingsPage(QWidget):
    def enable_live_edits(self, notify, apply_button, discard_button, reload_button):
        self._notify_edit = notify
        self._apply_button = apply_button
        for button in (apply_button, discard_button, reload_button):
            button.hide()

    def live_edit_changed(self):
        if hasattr(self, '_notify_edit') and not self.busy:
            self._notify_edit(self, self.dirty and self._apply_button.isEnabledTo(self))

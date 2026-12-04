"""Reminder lifecycle, independent of the notification server and UI toolkit."""
from datetime import date
import textwrap


def preview(text):
    return textwrap.shorten(' '.join(text.split()), width=100, placeholder='…')


class Reminders:
    def __init__(self, store, notifications, open_day):
        self.store, self.notifications, self.open_day = store, notifications, open_day
        self.owner = ''
        self.active = {}

    def refresh(self, today=None):
        today = today or date.today()
        owner = self.notifications.owner()
        if owner != self.owner:
            self.owner = owner
            self.active.clear()
        if not owner:
            return
        notes = self.store.all()
        for day, note in notes.items():
            if not note.due(today):
                if note.notification:
                    self.active.pop(note.notification, None)
                    if note.owner == owner:
                        self.notifications.close(note.notification)
                    self.store.forget_delivery(day, note.owner, note.notification)
                continue
            if self.active.get(note.notification) == (day, note.revision):
                continue
            replacing = note.notification if note.owner == owner else 0
            ident = self.notifications.show(note, replacing)
            self.active.pop(replacing, None)
            if self.store.presented(day, note.revision, owner, ident):
                self.active[ident] = (day, note.revision)
            else:
                self.notifications.close(ident)

    def event(self, sender, signal, values):
        if sender != self.owner or not values or values[0] not in self.active:
            return
        ident = values[0]
        day, revision = self.active[ident]
        if signal == 'ActionInvoked' and values[1] in ('default', 'calendar-open'):
            self.open_day(day)
        elif ((signal == 'ActionInvoked' and values[1] == 'dismiss') or
              (signal == 'NotificationClosed' and values[1] in (2, 3, 4))):
            self.store.dismiss(day, revision)
            self.active.pop(ident, None)
            if signal == 'ActionInvoked':
                self.notifications.close(ident)
        elif signal == 'NotificationClosed':
            # An expiring/restarted server must not lose an undismissed reminder.
            self.active.pop(ident, None)
            self.store.forget_delivery(day, self.owner, ident)

from datetime import date
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from .store import Store, ConflictError, data_path
from .reminders import Reminders, preview


class Server:
    def __init__(self):
        self.name = ':1.10'; self.calls = []; self.closed = []; self.next = 40
    def owner(self): return self.name
    def show(self, note, replacing):
        self.next += 1
        ident = replacing or self.next
        self.calls.append((note, replacing, ident))
        return ident
    def close(self, ident): self.closed.append(ident)


class NoteTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Store(Path(folder)/'notes.sqlite3')
        self.enterContext(patch('calendar_notes.store.wake'))
        self.today = date(2026, 12, 3)
        self.server = Server(); self.opened = []
        self.reminders = Reminders(self.store, self.server, self.opened.append)

    def note(self, day='2026-12-03', text='Call Alex'):
        return self.store.save(day, text)

    def test_notes_survive_reopen_with_unicode_and_line_breaks(self):
        self.note(text='Call José 🎂\nBring <cake> & candles')
        reopened = Store(self.store.path).all()['2026-12-03']
        self.assertEqual(reopened.text, 'Call José 🎂\nBring <cake> & candles')
        self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)

    def test_invalid_dates_and_notes_do_not_change_saved_content(self):
        self.note()
        for day, text in [('2026-02-30','bad'), ('20261203','bad'), ('../bad','bad'), ('2026-12-03','\0'), ('2026-12-03','a'*10001)]:
            with self.assertRaises(ValueError): self.store.save(day,text)
        self.assertEqual(self.store.all()['2026-12-03'].text,'Call Alex')

    def test_concurrent_day_edits_merge_and_same_day_conflicts_keep_newer_note(self):
        original = self.note()
        other = Store(self.store.path)
        other.save('2026-12-04','Pack bags',expected='')
        other.save('2026-12-03','Newer note',expected=original)
        with self.assertRaises(ConflictError): self.store.save('2026-12-03','Stale draft',expected=original)
        self.assertEqual(other.all()['2026-12-03'].text,'Newer note')
        self.assertEqual(other.all()['2026-12-04'].text,'Pack bags')

    def test_future_database_schema_is_preserved(self):
        self.note()
        with closing(sqlite3.connect(self.store.path)) as db: db.execute('PRAGMA user_version=2')
        with self.assertRaises(ValueError): self.store.save('2026-12-03','Overwrite')
        with closing(sqlite3.connect(self.store.path)) as db:
            self.assertEqual(db.execute('SELECT text FROM notes').fetchone()[0],'Call Alex')

    def test_calendar_content_lives_outside_desktop_preferences(self):
        with patch.dict(os.environ, {'XDG_DATA_HOME':'/private/data'}):
            self.assertEqual(data_path(),Path('/private/data/hyperfusion/calendar/notes.sqlite3'))

    def test_only_today_appears_at_login_and_midnight_delivers_next_day(self):
        self.note('2026-12-02','Old journal entry')
        self.note(); self.note('2026-12-04','Tomorrow')
        self.reminders.refresh(self.today)
        self.assertEqual([c[0].text for c in self.server.calls],['Call Alex'])
        self.reminders.refresh(self.today)
        self.assertEqual(len(self.server.calls),1)
        self.reminders.refresh(date(2026,12,4))
        self.assertEqual([c[0].text for c in self.server.calls],['Call Alex','Tomorrow'])
        self.assertEqual(self.server.closed,[])  # Yesterday stays until dismissed.

    def test_login_on_scheduled_day_delivers_without_opening_settings(self):
        self.note('2026-12-04','Tomorrow')
        self.reminders.refresh(self.today); self.assertFalse(self.server.calls)
        Reminders(Store(self.store.path),self.server,self.opened.append).refresh(date(2026,12,4))
        self.assertEqual(self.server.calls[0][0].text,'Tomorrow')

    def test_open_calendar_keeps_notification_and_dismissal_survives_restart(self):
        self.note(); self.reminders.refresh(self.today)
        ident = self.server.calls[-1][2]
        self.reminders.event(self.server.name,'ActionInvoked',(ident,'default'))
        self.assertEqual(self.opened,['2026-12-03']); self.assertFalse(self.server.closed)
        self.reminders.event(self.server.name,'NotificationClosed',(ident,2))
        Reminders(Store(self.store.path),self.server,self.opened.append).refresh(self.today)
        self.assertEqual(len(self.server.calls),1)

    def test_restart_replaces_existing_notice_and_server_restart_reissues_once(self):
        self.note(); self.reminders.refresh(self.today); ident = self.server.calls[-1][2]
        self.reminders = Reminders(Store(self.store.path),self.server,self.opened.append)
        self.reminders.refresh(self.today)
        self.assertEqual(self.server.calls[-1][1],ident)
        self.server.name=':1.11'; self.reminders.refresh(date(2026,12,4))
        self.assertEqual(self.server.calls[-1][1],0)
        self.assertEqual(self.server.calls[-1][0].text,'Call Alex')
        self.reminders.refresh(date(2026,12,4)); self.assertEqual(len(self.server.calls),3)

    def test_missing_server_retries_and_failed_delivery_is_not_acknowledged(self):
        self.note(); self.server.name=''; self.reminders.refresh(self.today)
        self.assertFalse(self.store.all()['2026-12-03'].shown)
        self.server.name=':1.12'
        with patch.object(self.server,'show',side_effect=OSError('unavailable')):
            with self.assertRaises(OSError): self.reminders.refresh(self.today)
        self.assertFalse(self.store.all()['2026-12-03'].shown)
        self.reminders.refresh(self.today); self.assertEqual(len(self.server.calls),1)

    def test_changed_note_updates_one_popup_and_cleared_note_closes_it(self):
        self.note(); self.reminders.refresh(self.today); ident = self.server.calls[-1][2]
        self.note(text='Call later'); self.reminders.refresh(self.today)
        self.assertEqual(self.server.calls[-1][1],ident)
        self.note(text=''); self.reminders.refresh(self.today)
        self.assertEqual(self.server.closed,[ident]); self.assertFalse(self.store.all())

    def test_old_close_signal_cannot_dismiss_new_edit(self):
        self.note(); self.reminders.refresh(self.today); ident = self.server.calls[-1][2]
        self.note(text='New appointment')
        self.reminders.event(self.server.name,'NotificationClosed',(ident,2))
        self.reminders.refresh(self.today)
        note = self.store.all()['2026-12-03']; self.assertNotEqual(note.dismissed,note.revision)
        self.assertEqual(self.server.calls[-1][0].text,'New appointment')

    def test_foreign_server_signals_do_not_dismiss_notes(self):
        self.note(); self.reminders.refresh(self.today)
        self.reminders.event(':1.99','NotificationClosed',(self.server.calls[-1][2],2))
        self.assertFalse(self.store.all()['2026-12-03'].dismissed)

    def test_expiration_is_not_a_manual_dismissal(self):
        self.note(); self.reminders.refresh(self.today)
        self.reminders.event(self.server.name,'NotificationClosed',(self.server.calls[-1][2],1))
        self.reminders.refresh(self.today); self.assertEqual(len(self.server.calls),2)

    def test_explicit_close_action_is_persistent(self):
        self.note(); self.reminders.refresh(self.today); ident = self.server.calls[-1][2]
        self.reminders.event(self.server.name,'ActionInvoked',(ident,'dismiss'))
        self.reminders.refresh(self.today)
        self.assertEqual(self.server.closed,[ident]); self.assertEqual(len(self.server.calls),1)

    def test_notification_uses_existing_server_with_no_timeout_and_plain_text(self):
        from gi.repository import GLib
        from .service import Notifications
        self.note(text='<b>Call</b> & celebrate\n'+'More details '*40)
        bus=Mock(); bus.call_sync.return_value=GLib.Variant('(u)',(42,))
        self.assertEqual(Notifications(bus).show(self.store.all()['2026-12-03']),42)
        args=bus.call_sync.call_args.args[4].unpack()
        self.assertEqual(args[0],'Fusion Calendar'); self.assertEqual(args[-1],0)
        self.assertTrue(args[6]['resident']); self.assertEqual(args[6]['urgency'],2)
        self.assertIn('default',args[5]); self.assertIn('dismiss',args[5])
        self.assertIn('&lt;b&gt;',args[4]); self.assertNotIn('<b>',args[4])
        self.assertLessEqual(len(preview(self.store.all()['2026-12-03'].text)),100)


if __name__ == '__main__': unittest.main()

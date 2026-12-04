"""Calendar content is personal data, independent of desktop preference resets."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
import os
from pathlib import Path
import socket
import sqlite3
import uuid


class ConflictError(ValueError):
    pass


def day_key(value):
    key = value.isoformat() if isinstance(value, date) else value
    if not isinstance(key, str) or date.fromisoformat(key).isoformat() != key:
        raise ValueError('Choose a valid calendar date.')
    return key


def data_path():
    return Path(os.environ.get('XDG_DATA_HOME', str(Path.home()/'.local/share')))/'hyperfusion/calendar/notes.sqlite3'


def wake():
    runtime, instance = os.environ.get('XDG_RUNTIME_DIR'), os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    if not runtime or not instance:
        return
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.sendto(b'changed', str(Path(runtime)/'hypr'/instance/'calendar-notes.sock'))
    except OSError:
        pass  # The login service also checks after reconnecting or resuming.


@dataclass(frozen=True)
class Note:
    day: str
    text: str
    revision: str
    dismissed: str
    shown: str
    owner: str
    notification: int

    def due(self, today):
        return bool(self.text and self.dismissed != self.revision and
                    (self.day == day_key(today) or self.shown == self.revision))


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else data_path()

    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(descriptor)
        connection = sqlite3.connect(self.path, timeout=2)
        try:
            version = connection.execute('PRAGMA user_version').fetchone()[0]
            if version not in (0, 1):
                raise ValueError('These calendar notes need a newer version of Fusion Settings.')
            connection.execute('''CREATE TABLE IF NOT EXISTS notes (
                day TEXT PRIMARY KEY, text TEXT NOT NULL, revision TEXT NOT NULL,
                dismissed TEXT NOT NULL DEFAULT '', shown TEXT NOT NULL DEFAULT '',
                owner TEXT NOT NULL DEFAULT '', notification INTEGER NOT NULL DEFAULT 0)''')
            if version == 0:
                connection.execute('PRAGMA user_version=1')
            yield connection
            connection.commit()
        finally:
            connection.close()

    def all(self):
        with self.connect() as db:
            return {row[0]: Note(*row) for row in db.execute('SELECT * FROM notes ORDER BY day')}

    def save(self, day, text, expected=None):
        day = day_key(day)
        if not isinstance(text, str) or '\0' in text or len(text) > 10000:
            raise ValueError('Keep a day’s note under 10,000 characters, without null characters.')
        text = text.replace('\r\n', '\n').replace('\r', '\n').strip()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM notes WHERE day=?', (day,)).fetchone()
            if expected is not None and expected != (old[2] if old else ''):
                raise ConflictError('This day changed in another window. Your draft is still here; copy it before reopening the day.')
            if old and old[1] == text:
                return old[2]
            if not old and not text:
                return ''
            revision = uuid.uuid4().hex
            # Keep delivery identity until the service closes a deleted note.
            db.execute('''INSERT INTO notes(day,text,revision) VALUES(?,?,?)
                ON CONFLICT(day) DO UPDATE SET text=excluded.text, revision=excluded.revision,
                dismissed='', shown='' ''', (day, text, revision))
        wake()
        return revision

    def presented(self, day, revision, owner, ident):
        with self.connect() as db:
            return bool(db.execute('UPDATE notes SET shown=revision,owner=?,notification=? WHERE day=? AND revision=? AND dismissed<>revision',
                                   (owner, ident, day, revision)).rowcount)

    def dismiss(self, day, revision):
        with self.connect() as db:
            return bool(db.execute("UPDATE notes SET dismissed=revision,owner='',notification=0 WHERE day=? AND revision=?",
                                   (day, revision)).rowcount)

    def forget_delivery(self, day, owner, ident):
        with self.connect() as db:
            db.execute("UPDATE notes SET owner='',notification=0 WHERE day=? AND owner=? AND notification=?", (day, owner, ident))
            db.execute("DELETE FROM notes WHERE day=? AND text='' AND notification=0", (day,))

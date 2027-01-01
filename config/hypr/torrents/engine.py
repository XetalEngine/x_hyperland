"""BitTorrent sessions and the user's persistent transfer list."""
from dataclasses import dataclass
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import unquote, urlsplit


def data_home():
    return Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')


# A per-user engine can be installed on an existing desktop. Distribution
# packages take precedence, and each private binding is tied to its Python ABI.
sys.path.append(str(data_home()/'hyperfusion/torrents/runtime'/sys.implementation.cache_tag))
import libtorrent as lt


def state_home():
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'hyperfusion/torrents'


def location(value):
    """Resolve paths at the launcher, before handing them to the running app."""
    if value.lower().startswith('magnet:'):
        return value
    if value.lower().startswith('file:'):
        url = urlsplit(value)
        if url.netloc.lower() not in ('', 'localhost'):
            raise ValueError('Choose a local torrent or magnet file.')
        value = unquote(url.path)
    elif '://' in value:
        raise ValueError('Open a .torrent file, a .magnet file, or a magnet link.')
    return str(Path(value).expanduser().absolute())


def sources(value):
    value = location(value)
    if value.lower().startswith('magnet:'):
        yield 'magnet', value.encode('utf-8')
        return
    path = Path(value)
    suffix = path.suffix.lower()
    if suffix not in ('.torrent', '.magnet') or not path.is_file():
        raise ValueError('Choose an existing .torrent or .magnet file.')
    limit = 64 * 1024 * 1024 if suffix == '.torrent' else 1024 * 1024
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('This transfer description is too large to open.')
    if suffix == '.torrent':
        yield 'torrent', data
        return
    lines = [line.strip() for line in data.decode('utf-8-sig').splitlines() if line.strip()]
    if not lines or any(not line.lower().startswith('magnet:?') for line in lines):
        raise ValueError('A .magnet file should contain one magnet link per line.')
    for line in lines:
        yield 'magnet', line.encode('utf-8')


def parameters(kind, source):
    if kind == 'magnet':
        return lt.parse_magnet_uri(source.decode('utf-8'))
    if hasattr(lt, 'load_torrent_buffer'):
        return lt.load_torrent_buffer(source)
    params = lt.add_torrent_params()
    params.ti = lt.torrent_info(source)
    return params


def identities(hashes):
    keys = []
    if hashes.has_v1():
        keys.append(str(hashes.v1))
    if hashes.has_v2():
        keys.append(str(hashes.v2))
    return keys


@dataclass
class Transfer:
    key: str
    name: str
    folder: Path
    paused: bool
    handle: object = None
    error: str = ''
    saves: int = 0


class Engine:
    def __init__(self, state, settings=None):
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(state/'transfers.sqlite3')
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS transfers (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, folder TEXT NOT NULL,
                paused INTEGER NOT NULL, kind TEXT NOT NULL, source BLOB NOT NULL, resume BLOB
            );
            CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        self.session = None
        category = lt.alert.category_t
        self.settings = {'alert_mask': category.status_notification | category.error_notification |
                         category.storage_notification, **(settings or {})}
        self.items = {}
        self.last_save = time.monotonic()
        self.storage_error = ''
        for key, name, folder, paused, kind, source, resume in self.db.execute(
                'SELECT id, name, folder, paused, kind, source, resume FROM transfers ORDER BY rowid'):
            item = Transfer(key, name, Path(folder), bool(paused))
            self.items[key] = item
            try:
                try:
                    params = lt.read_resume_data(resume) if resume else parameters(kind, source)
                except (ValueError, RuntimeError):
                    params = parameters(kind, source)
                self.start(item, params)
            except (OSError, ValueError, RuntimeError) as error:
                item.error = str(error)

    def destination(self, default):
        row = self.db.execute("SELECT value FROM preferences WHERE key='folder'").fetchone()
        return Path(row[0]) if row else Path(default)

    def remember_destination(self, folder):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preferences VALUES ('folder', ?)", (str(folder),))

    def start(self, item, params):
        if not item.folder.is_dir():
            raise ValueError('The download folder is unavailable.')
        if self.session is None:
            self.session = lt.session(self.settings)
        params.save_path = str(item.folder)
        params.flags &= ~lt.torrent_flags.auto_managed
        if item.paused:
            params.flags |= lt.torrent_flags.paused
        else:
            params.flags &= ~lt.torrent_flags.paused
        item.handle = self.session.add_torrent(params)

    def add(self, kind, source, folder):
        params = parameters(kind, source)
        hashes = params.ti.info_hashes() if params.ti else params.info_hashes
        keys = identities(hashes)
        if not keys:
            raise ValueError('This link has no BitTorrent info hash.')
        for item in self.items.values():
            known = identities(item.handle.info_hashes()) if item.handle else [item.key]
            if any(key in known for key in keys):
                return item, False
        name = (params.ti.name() if params.ti else params.name) or keys[0]
        folder = Path(folder).expanduser().resolve()
        folder.mkdir(parents=True, exist_ok=True)
        if not os.access(folder, os.W_OK | os.X_OK):
            raise ValueError('Choose a writable download folder.')
        item = Transfer(keys[0], name, folder, False)
        try:
            with self.db:
                self.db.execute('INSERT INTO transfers VALUES (?,?,?,?,?,?,NULL)',
                                (item.key, name, str(folder), False, kind, source))
                self.start(item, params)
        except Exception:
            if item.handle:
                self.session.remove_torrent(item.handle)
            raise
        self.items[item.key] = item
        return item, True

    def set_paused(self, item, paused):
        with self.db:
            self.db.execute('UPDATE transfers SET paused=? WHERE id=?', (paused, item.key))
        item.paused = paused
        if item.handle:
            if paused:
                item.handle.pause()
            else:
                if item.handle.status().errc.value():
                    item.handle.clear_error()
                item.handle.resume()
            self.save(item)
        elif not paused:
            kind, source = self.db.execute('SELECT kind, source FROM transfers WHERE id=?',
                                           (item.key,)).fetchone()
            self.start(item, parameters(kind, source))
            item.error = ''

    def remove(self, item):
        with self.db:
            self.db.execute('DELETE FROM transfers WHERE id=?', (item.key,))
        del self.items[item.key]
        if item.handle:
            self.session.remove_torrent(item.handle)  # Keep the downloaded files.

    def save(self, item, final=False):
        if item.handle and (final or not item.saves):
            flags = lt.torrent_handle.save_info_dict
            flags |= lt.torrent_handle.flush_disk_cache if final else lt.torrent_handle.only_if_modified
            item.handle.save_resume_data(flags)
            item.saves += 1

    def poll(self):
        if self.session is None:
            return
        for alert in self.session.pop_alerts():
            if not isinstance(alert, (lt.save_resume_data_alert, lt.save_resume_data_failed_alert,
                                      lt.metadata_received_alert, lt.torrent_finished_alert)):
                continue
            item = next((entry for entry in self.items.values() if entry.handle == alert.handle), None)
            if item is None:
                continue
            if isinstance(alert, (lt.metadata_received_alert, lt.torrent_finished_alert)):
                self.save(item)
                continue
            item.saves = max(0, item.saves - 1)
            if isinstance(alert, lt.save_resume_data_alert):
                try:
                    name = item.handle.status().name or item.name
                    with self.db:
                        self.db.execute('UPDATE transfers SET resume=?, name=? WHERE id=?',
                                        (bytes(lt.write_resume_data_buf(alert.params)), name, item.key))
                    item.name = name
                except (sqlite3.Error, RuntimeError) as error:
                    self.storage_error = str(error)
        now = time.monotonic()
        if now - self.last_save >= 30:
            self.last_save = now
            for item in self.items.values():
                self.save(item)

    def close(self):
        if self.session is not None:
            self.session.pause()
            for item in self.items.values():
                self.save(item, final=True)
            deadline = time.monotonic() + 4
            while any(item.saves for item in self.items.values()) and time.monotonic() < deadline:
                self.session.wait_for_alert(75)
                self.poll()
            self.items.clear()
            self.session = None
        self.db.close()

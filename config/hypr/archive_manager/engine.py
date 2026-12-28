"""Pinned 7-Zip engine, structured events, and archive format capabilities."""
from dataclasses import dataclass
from collections import OrderedDict
from pathlib import Path, PurePosixPath
import errno
import hashlib
import json
import os
import re
import selectors
import signal
import sqlite3
import stat
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parent
FORMATS = {
    '7z': ('7z', ('LZMA2', 'LZMA', 'PPMd', 'BZip2', 'Deflate', 'Deflate64', 'Copy')),
    'zip': ('zip', ('Deflate', 'Deflate64', 'BZip2', 'LZMA', 'PPMd', 'Copy')),
    'tar': ('tar', ('Copy',)),
    'tar.gz': ('gzip', ('Deflate',)),
    'tar.xz': ('xz', ('LZMA2',)),
    'tar.bz2': ('bzip2', ('BZip2',)),
    'gz': ('gzip', ('Deflate',)),
    'xz': ('xz', ('LZMA2',)),
    'bz2': ('bzip2', ('BZip2',)),
    'wim': ('wim', ('Copy',)),
}
LEVELS = {'Store': 0, 'Fastest': 1, 'Fast': 3, 'Normal': 5, 'Maximum': 7, 'Ultra': 9}


class Cancelled(Exception): pass
class PasswordRequired(Exception): pass
class ArchiveError(Exception): pass


def binary():
    manifest = json.loads((ROOT/'vendor/manifest.json').read_text())
    path = ROOT/'vendor'/manifest['engine']['file']
    if os.uname().machine != manifest['engine']['architecture']:
        raise ArchiveError('This bundled 7-Zip engine requires x86-64 Linux.')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while chunk := stream.read(1024*1024): digest.update(chunk)
    if digest.hexdigest() != manifest['engine']['sha256']:
        raise ArchiveError('The bundled 7-Zip engine failed its integrity check. Repair HyperFusion before retrying.')
    return path


def format_arguments(options):
    kind = options.get('format', '7z')
    if kind not in FORMATS: raise ArchiveError('Choose a supported archive format.')
    native, methods = FORMATS[kind]
    method = options.get('method') or methods[0]
    if method not in methods: raise ArchiveError(f'{method} is not supported when creating {kind} archives.')
    level = int(options.get('level', 5))
    if level not in LEVELS.values(): raise ArchiveError('Choose a supported compression level.')
    args = ['-t'+native, '-sae']
    if native not in ('tar', 'wim'):
        args += [f'-mx={level}', f'-mmt={max(1, int(options.get("threads", os.cpu_count() or 1)))}']
    if native == '7z':
        args += ['-m0='+method, '-ms='+('on' if options.get('solid', True) else 'off')]
    elif native == 'zip': args += ['-mm='+method]
    dictionary = options.get('dictionary', '')
    if dictionary:
        if not re.fullmatch(r'[1-9][0-9]*[bkmgt]?', str(dictionary), re.I):
            raise ArchiveError('Dictionary size must be a number with an optional B, K, M or G suffix.')
        if method in ('LZMA', 'LZMA2', 'PPMd'):
            if native == '7z':
                args[args.index('-m0='+method)] += (':mem=' if method == 'PPMd' else ':d=')+str(dictionary)
            else: args += [('-mmem=' if method == 'PPMd' else '-md=')+str(dictionary)]
    if options.get('password') is not None:
        if native not in ('7z', 'zip'): raise ArchiveError('Password encryption is available for 7z and ZIP.')
        if native == 'zip' and any(ord(c) < 32 or ord(c) > 126 for c in options['password']):
            raise ArchiveError('7-Zip requires printable ASCII passwords for ZIP. Choose 7z to use a Unicode password.')
        if native == 'zip' and options.get('encryption') != 'ZipCrypto' and len(options['password']) > 99:
            raise ArchiveError('The pinned 7-Zip engine supports at most 99 characters for ZIP AES passwords. Choose 7z for a longer password.')
        args += ['-p']  # Secret supplied over an inherited anonymous descriptor, never argv.
        if native == '7z': args += ['-mhe='+('on' if options.get('encrypt_names', True) else 'off')]
        else: args += ['-mem='+('ZipCrypto' if options.get('encryption') == 'ZipCrypto' else 'AES256')]
    volume = str(options.get('volume', '')).strip()
    if volume:
        if not re.fullmatch(r'[1-9][0-9]*[bkmgt]?', volume, re.I):
            raise ArchiveError('Volume size must be a number with an optional B, K, M or G suffix.')
        args += ['-v'+volume]
    if native in ('gzip', 'xz', 'bzip2'):
        # A raw stream represents file contents and has no symbolic-link type.
        args += ['-snl-']
    elif options.get('symlinks', True):
        args += ['-snl']
    return args


class Control:
    def __init__(self):
        self.cancelled = False
        self.paused = False
        self.process = None
        self.lock = threading.RLock()
        self.condition = threading.Condition(self.lock)

    def check(self):
        with self.condition:
            while self.paused and not self.cancelled: self.condition.wait(.1)
            if self.cancelled: raise Cancelled()

    def request(self, action):
        with self.condition:
            if action == 'cancel': self.cancelled = True; self.paused = False
            elif action == 'suspend': self.paused = True
            elif action == 'resume': self.paused = False
            process = self.process
            if process and process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGCONT if action in ('cancel', 'resume') else signal.SIGSTOP)
                    if action == 'cancel': os.killpg(process.pid, signal.SIGINT)
                except ProcessLookupError: pass
            self.condition.notify_all()


@dataclass
class Result:
    code: int
    output: str
    errors: list


class Runner:
    def __init__(self, control=None, emit=lambda event: None):
        self.control = control or Control()
        self.emit = emit
        self.executable = binary()

    def run(self, arguments, cwd=None, password=None, entry=None, staging=None, *, source_roots=None, defer_links=False):
        self.control.check()
        incoming, outgoing = os.pipe2(os.O_CLOEXEC)
        secret = None
        process = None
        env = dict(os.environ, LC_ALL='C.UTF-8', FUSION_7ZIP_EVENT_FD=str(outgoing))
        env.pop('FUSION_7ZIP_PASSWORD_FD', None)
        env.pop('FUSION_7ZIP_STAGING_FD', None)
        env.pop('FUSION_7ZIP_DEFER_LINKS', None)
        env.pop('FUSION_7ZIP_SOURCE_ROOTS', None)
        if source_roots is not None:
            env['FUSION_7ZIP_SOURCE_ROOTS'] = os.fspath(source_roots)
        inherited = [outgoing]
        if password is not None:
            if '\x00' in password: raise ArchiveError('A password cannot contain a NUL character.')
            secret = os.memfd_create('fusion-archive-secret', os.MFD_CLOEXEC)
            os.write(secret, password.encode('utf-8')); os.lseek(secret, 0, os.SEEK_SET)
            inherited.append(secret); env['FUSION_7ZIP_PASSWORD_FD'] = str(secret)
        errors, needs_password = [], False
        pending = b''
        staging_fd = None
        try:
            if staging is not None:
                staging_fd = os.open(staging, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
                inherited.append(staging_fd)
                env['FUSION_7ZIP_STAGING_FD'] = str(staging_fd)
                if defer_links:
                    env['FUSION_7ZIP_DEFER_LINKS'] = '1'
                arguments = [arguments[0], '-o'+os.fspath(staging), *arguments[1:]]
            with tempfile.TemporaryFile() as log, selectors.DefaultSelector() as selector:
                # File-manager selections are literal paths, including Unix
                # names containing * or ?. Apply this once for every command.
                process = subprocess.Popen([str(self.executable), '-spd', '-bsp1', '-bso0', '-bse2', '-sccUTF-8', '-scsUTF-8', *arguments],
                    cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    pass_fds=tuple(inherited), start_new_session=True)
                os.close(outgoing); outgoing = None
                if secret is not None: os.close(secret); secret = None
                with self.control.lock: self.control.process = process
                if self.control.paused: self.control.request('suspend')
                os.set_blocking(incoming, False); selector.register(incoming, selectors.EVENT_READ)
                cancelling = None
                while selector.get_map() or process.poll() is None:
                    if self.control.cancelled:
                        if cancelling is None: cancelling = time.monotonic(); self.control.request('cancel')
                        if time.monotonic()-cancelling > 3 and process.poll() is None: process.kill()
                    for key, _ in selector.select(.1):
                        chunk = os.read(key.fd, 262144)
                        if not chunk: selector.unregister(key.fd); continue
                        pending += chunk
                        while b'\n' in pending:
                            line, pending = pending.split(b'\n', 1)
                            event = json.loads(line)
                            if event['event'] == 'entry':
                                if entry: entry(event)
                            elif event['event'] == 'password': needs_password = True
                            elif event['event'] == 'error': errors.append(event); self.emit(event)
                            else: self.emit(event)
                code = process.wait()
                log.seek(0, os.SEEK_END); end = log.tell(); log.seek(max(0, end-65536))
                output = log.read().decode('utf-8', errors='replace')
            self.control.check()
            if needs_password: raise PasswordRequired('Enter the archive password.')
            return Result(code, output, errors)
        finally:
            if process and process.poll() is None:
                process.kill(); process.wait()
            with self.control.lock: self.control.process = None
            os.close(incoming)
            if outgoing is not None: os.close(outgoing)
            if secret is not None: os.close(secret)
            if staging_fd is not None: os.close(staging_fd)


def safe_member(value):
    if not isinstance(value, str) or not value or '\x00' in value:
        raise ArchiveError('The archive contains an invalid member name.')
    normalized = value.replace('\\', '/')
    if normalized.startswith('/') or re.match(r'^[a-zA-Z]:', normalized):
        raise ArchiveError('The archive contains an absolute path: '+value)
    parts = PurePosixPath(normalized).parts
    if '..' in parts: raise ArchiveError('The archive contains a path outside its destination: '+value)
    # Check both separator spellings for unsafe paths. The decoder already
    # translated native separators, so a remaining POSIX backslash is literal.
    return str(PurePosixPath(value))


def validate_link_target(member, target, *, symbolic):
    message = f'Archive link points outside the destination: {member} → {target}'
    if '\x00' in target or target.startswith(('/', '\\')) or re.match(r'^[a-zA-Z]:', target):
        raise ArchiveError(message)
    parent = PurePosixPath(member).parent if symbolic else PurePosixPath('.')
    try:
        safe_member(os.path.normpath(str(parent/target)))
        if '\\' in target:
            safe_member(os.path.normpath(str(parent/target.replace('\\', '/'))))
    except ArchiveError as error:
        raise ArchiveError(message) from error


def _link_at(path):
    """Return the link text, an empty string for an ordinary entry, or None if absent."""
    try:
        return os.readlink(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as error:
        if error.errno == errno.EINVAL: return ''
        raise


def _validate_published_link(staged, destination, member, target):
    validate_link_target(member, target, symbolic=True)
    # A target can cross from an archived directory into an existing directory
    # during a merge. Walk the layout that the transfer worker will publish.
    remaining = list(reversed((member.parent/target).parts))
    position = Path()
    hops = 0
    outside = f'Archive link points outside the destination: {member} → {target}'
    while remaining:
        part = remaining.pop()
        if part == '..':
            if not position.parts: raise ArchiveError(outside)
            position = position.parent
            continue
        position /= part
        incoming = _link_at(staged/position)
        existing = _link_at(destination/position)
        if not incoming and not existing: continue
        if remaining and incoming is not None and existing is not None and incoming != existing:
            # Skip and Replace would traverse different directories.
            raise ArchiveError(f'Cannot verify the link {member} because the destination differs at {position}.')
        # At the final component an incoming symlink also gets its own check.
        redirect = Path(existing or incoming)
        hops += 1
        if hops > 40:  # Linux pathname resolution limit
            raise ArchiveError(f'Too many symbolic links while resolving {member}.')
        if redirect.is_absolute():
            if not existing or not redirect.is_relative_to(destination): raise ArchiveError(outside)
            redirect = redirect.relative_to(destination)
            position = Path()
        else:
            position = position.parent
        remaining.extend(reversed(redirect.parts))


def validate_extracted_links(staged, destination, control):
    # Some formats store link text as file data, unavailable when listing members.
    # A drag can also strip parents that made the link safe in the full archive.
    staged = staged.resolve(strict=True)
    destination = destination.resolve()
    directories = [staged]
    while directories:
        with os.scandir(directories.pop()) as entries:
            for entry in entries:
                control.check()
                if entry.is_dir(follow_symlinks=False):
                    directories.append(entry.path)
                elif entry.is_symlink():
                    member = Path(entry.path).relative_to(staged)
                    _validate_published_link(staged, destination, member, os.readlink(entry.path))


class Index:
    """Disk-backed member index; archives with many entries don't fill RAM."""
    def __init__(self, path):
        self.path = str(path)
        self.db = sqlite3.connect(self.path)
        self.db.execute('CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, path TEXT, directory INTEGER, size INTEGER, packed INTEGER, data TEXT)')
        self.db.execute('CREATE INDEX IF NOT EXISTS member_path ON members(path)')

    def add(self, event):
        self.db.execute('INSERT INTO members(path,directory,size,packed,data) VALUES(?,?,?,?,?)',
            (event['path'], bool(event['directory']), event['size'], event['packed'], json.dumps(event)))

    def build_tree(self, control=None):
        """Materialize parents on disk, including directories omitted by ZIP writers."""
        self.db.execute('DROP TABLE IF EXISTS tree')
        self.db.execute('CREATE TABLE tree (id INTEGER PRIMARY KEY, path TEXT UNIQUE, parent INTEGER NOT NULL, name TEXT NOT NULL, directory INTEGER NOT NULL, member INTEGER, size INTEGER NOT NULL)')
        self.db.execute('CREATE INDEX tree_parent ON tree(parent,directory,name COLLATE NOCASE)')
        parents = OrderedDict()
        for number, (member, path, directory, size) in enumerate(self.db.execute('SELECT id,path,directory,size FROM members')):
            if control and number % 256 == 0: control.check()
            path = safe_member(path)
            if path == '.': continue
            parts = PurePosixPath(path).parts
            parent = 0
            for depth, name in enumerate(parts):
                prefix = '/'.join(parts[:depth+1])
                folder = depth < len(parts)-1 or bool(directory)
                if prefix in parents and depth < len(parts)-1:
                    parent = parents[prefix]; parents.move_to_end(prefix); continue
                found = self.db.execute('SELECT id,directory FROM tree WHERE path=?', (prefix,)).fetchone()
                if found:
                    if bool(found[1]) != folder:
                        raise ArchiveError('An archive path is both a file and a folder: '+prefix)
                    ident = found[0]
                    if depth == len(parts)-1:
                        self.db.execute('UPDATE tree SET member=COALESCE(member,?) WHERE id=?', (member,ident))
                else:
                    ident = self.db.execute('INSERT INTO tree(path,parent,name,directory,member,size) VALUES(?,?,?,?,?,?)',
                        (prefix,parent,name,folder,member if depth == len(parts)-1 else None,0 if folder else size)).lastrowid
                if folder:
                    parents[prefix] = ident
                    if len(parents)>4096: parents.popitem(last=False)
                parent = ident
        # Parents are inserted before children. Sum each directory's immediate
        # children once, after its subdirectories have their final totals.
        folders = self.db.execute('SELECT id FROM tree WHERE directory=1 ORDER BY id DESC')
        for number, (folder,) in enumerate(folders):
            if control and number % 256 == 0: control.check()
            self.db.execute('UPDATE tree SET size=(SELECT COALESCE(SUM(size),0) FROM tree WHERE parent=?) WHERE id=?',
                            (folder,folder))
        self.db.commit()

    def validate(self, *, staged_symlinks=False):
        self.db.commit()
        links = set()
        for (data,) in self.db.execute('SELECT data FROM members'):
            item = json.loads(data); path = safe_member(item['path'])
            for key in ('symlink', 'hardlink'):
                target = item.get(key)
                if target:
                    links.add(path)
                    # The staged decoder resolves POSIX absolute aliases against
                    # archive members, including formats that store links as data.
                    if staged_symlinks and key == 'symlink' and '\\' not in target and '\x00' not in target:
                        relative = os.path.normpath(os.path.join(os.path.dirname(path), target))
                        if ((target.startswith('/') and not target.startswith('//'))
                                or (relative == '..' or relative.startswith('../')) and os.path.normpath(target) == target):
                            continue
                    validate_link_target(path, target, symbolic=key == 'symlink')
            mode = item.get('mode') or 0
            if stat.S_ISLNK(mode):
                links.add(path)
            if mode and stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR, stat.S_IFLNK):
                raise ArchiveError('This archive contains a device or runtime endpoint: '+item['path'])
        for (path,) in self.db.execute('SELECT path FROM members'):
            if any(str(parent) in links for parent in PurePosixPath(safe_member(path)).parents):
                raise ArchiveError('Archive entries descend through a link: '+path)

    def close(self): self.db.close()


def list_archive(runner, archive, database, password=None):
    index = Index(database)
    try:
        result = runner.run(['l', '-slt', '--', str(archive)], password=password, entry=index.add)
        index.db.commit()
        if result.code: raise ArchiveError(result.output.strip() or 'The archive could not be opened.')
        return index
    except BaseException:
        index.close(); raise

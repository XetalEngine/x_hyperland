"""Profile-only update merging and recoverable file transactions. No network/UI."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile

from file_policy import KEEP, policy
import release_version

REPOSITORY = 'https://github.com/XetalEngine/x_hyperland.git'
BRANCH = 'main'
META = '.xetal-update.json'
IGNORE = {'__pycache__', 'cache', 'state', 'font-cache', 'qt-settings', 'mozilla', '.git', '.build', 'build'}
BUILD_LOCKFILES = frozenset({'desktop_services/third_party/hypr-rdp/Cargo.lock'})


def now(): return datetime.now(timezone.utc).isoformat()


def sha(data): return hashlib.sha256(data).hexdigest() if data is not None else None


def revision(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{40}', value):
        raise ValueError('The update does not identify a complete Git commit.')
    return value


def location(root, relative):
    path = PurePosixPath(relative)
    if not relative or path.is_absolute() or '..' in path.parts or str(path) != relative:
        raise ValueError('Invalid update path: '+relative)
    result = root / relative
    # Never write through a user symlink into another desktop or filesystem.
    if root.is_symlink() or any(p.is_symlink() for p in [result, *list(result.parents)[:len(path.parts)-1]]):
        raise ValueError('Update path is a symbolic link: '+relative)
    return result


def read(path): return path.read_bytes() if path.is_file() else None


def atomic(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.'+path.name+'-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.chmod(name, mode); os.replace(name, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally: Path(name).unlink(missing_ok=True)


def write_json(path, value): atomic(path, (json.dumps(value, indent=2)+'\n').encode())


def json_file(path, default=None):
    try: return json.loads(path.read_text())
    except FileNotFoundError: return default


@contextmanager
def locked(state):
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state.parent/'install.lock').open('a') as installer, (state/'operation.lock').open('a') as lock:
        try:
            fcntl.flock(installer, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: raise RuntimeError('An update operation is already running.') from None
        yield


def transient_lock(relative):
    # Cargo.lock pins source dependencies; it is not a process/runtime lock.
    return relative.suffix == '.lock' and relative.as_posix() not in BUILD_LOCKFILES


def source_files(root):
    return [p for p in sorted(root.rglob('*')) if p.is_file() and not p.is_symlink()
            and not IGNORE.intersection(p.relative_to(root).parts)
            and p.suffix not in ('.pyc', '.so', '.o') and not transient_lock(p.relative_to(root))
            and p.name not in (META, '.xetal-install.json', 'window-preview', 'version.txt')]


def metadata(root, commit):
    files = {}
    for path in source_files(root):
        data = path.read_bytes(); entry = {'sha256': sha(data), 'mode': path.stat().st_mode & 0o777,
                                         'policy': policy(str(path.relative_to(root)))}
        if len(data) <= 2_000_000 and b'\0' not in data:
            try: entry['text'] = data.decode('utf-8')
            except UnicodeDecodeError: pass
        files[str(path.relative_to(root))] = entry
    result = {'version': 1, 'repository': REPOSITORY, 'branch': BRANCH,
              'revision': revision(commit), 'release_version': release_version.read(root),
              'installed': now(), 'files': files}
    if (root/'runtime/manifest.json').is_file():
        result['runtime'] = json_file(root/'runtime/manifest.json')
        fedora = result['runtime'].get('fedora_manifest')
        if fedora:
            data = json_file(location(root, 'runtime/'+fedora))
            result['runtime']['fedora_packages'] = {p['name']:p['evr']+'.'+p['architecture'] for p in data['packages']}
        debian = result['runtime'].get('debian_manifest')
        if debian:
            data = json_file(location(root, 'runtime/'+debian))
            result['runtime']['debian_packages'] = {p['name']+':'+p['architecture']:p['version'] for p in data['packages']}
    return result


def installed(root):
    value = json_file(root/META)
    if not isinstance(value, dict) or value.get('version') != 1 or value.get('repository') != REPOSITORY:
        raise RuntimeError('This profile needs update registration. Run the current x_hyperinstall.sh first.')
    revision(value.get('revision'))
    if not isinstance(value.get('files'), dict): raise ValueError('Invalid installed file inventory.')
    for name in value['files']: location(root, name)
    return value


@lru_cache(maxsize=8)
def _installed_identity(root, signature):
    value = installed(Path(root))
    # Cache only display metadata, never the file inventory used by an update.
    return value['revision'], value.get('release_version', '')


def installed_identity(root):
    """Cheap status polling; transactions must still call installed() directly."""
    root = Path(root).absolute()
    info = (root/META).stat()
    signature = (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    commit, version = _installed_identity(str(root), signature)
    return {'revision': commit, 'release_version': version}


def register_deployment(live, reference, state):
    """Register a completed local deployment against rendered release defaults.

    This deliberately installs no code, binaries or preferences. The maintainer
    must finish deploying/building first; a checkout's HEAD alone is insufficient.
    Normal users use the installer/update transaction instead.
    """
    with locked(state):
        recover(live, state)
        target = installed(reference)
        mismatches = []
        verified = 0
        for name, entry in target['files'].items():
            if policy(name) != 'release': continue
            source = location(reference, name); destination = location(live, name)
            data = read(source)
            if sha(data) != entry['sha256']:
                raise RuntimeError('Release reference changed: '+name)
            if (read(destination) != data or
                    bool(destination.stat().st_mode & 0o100) != bool(entry['mode'] & 0o100)):
                mismatches.append(name)
            verified += 1
        if mismatches:
            raise RuntimeError('Local deployment is incomplete; the installed revision was kept.\n'+'\n'.join(mismatches[:30]))
        backup = state/'registrations'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        backup.mkdir(parents=True, mode=0o700)
        paths = [live/META, state/'pending.json', state/'status.json']
        previous = {path: read(path) for path in paths}
        for path, data in previous.items():
            if data is not None: atomic(backup/path.name, data)
        value = {**target, 'installed': now(), 'registration': 'verified-local'}
        pending = json_file(state/'pending.json')
        obsolete = bool(pending and pending.get('revision') == value['revision'] and
                        not pending.get('rollback') and not pending.get('runtime_setup'))
        cached = json_file(state/'status.json', {})
        if not pending or obsolete:
            identical = cached.get('latest') == value['revision']
            cached.update(phase='current', current=value['revision'], current_version=value.get('release_version',''),
                          prepared='', failed_revision='', retry_prepare=False,
                          restart_revision='', restart_session='',
                          message='Your desktop is up to date.' if identical else 'Local deployment registered. Checking will refresh its status.')
            cached['github'] = {**cached.get('github', {}), 'base': value['revision'],
                                'relation': 'identical' if identical else 'unknown'}
        try:
            write_json(live/META, value)
            if obsolete: (state/'pending.json').unlink()
            if not pending or obsolete: write_json(state/'status.json', cached)
        except BaseException:
            for path, data in previous.items():
                if data is None: path.unlink(missing_ok=True)
                else: atomic(path, data)
            raise
        write_json(backup/'receipt.json', {'revision':value['revision'], 'reference':str(reference),
                   'profile':str(live), 'verified_release_files':verified, 'cleared_pending':obsolete})
        return {'revision':value['revision'], 'backup':str(backup), 'verified_release_files':verified}


_MISSING = object()


def merge_json(base, local, remote):
    """New defaults arrive; overlapping preference edits keep the user's value."""
    if local == base: return remote
    if remote == base or local == remote: return local
    if all(isinstance(v, dict) for v in (base, local, remote)):
        out = {}
        for key in dict.fromkeys([*local, *remote]):
            value = merge_json(base.get(key, _MISSING), local.get(key, _MISSING), remote.get(key, _MISSING))
            if value is not _MISSING: out[key] = value
        return out
    if all(isinstance(v, list) and all(isinstance(x, str) for x in v) for v in (base, local, remote)):
        out = [x for x in local if x not in base or x in remote]
        for index, item in enumerate(remote):
            if item in base or item in out: continue
            previous = next((x for x in reversed(remote[:index]) if x in out), None)
            out.insert(out.index(previous)+1 if previous is not None else 0, item)
        return out
    return local


def merge_bar_schedule(local, merged, remote, name, legacy, stream):
    """Keep a custom command's schedule, or migrate the bundled probe to streaming."""
    template = remote.get(name, {}) if isinstance(remote, dict) else {}
    if not isinstance(template, dict) or template.get('exec') != stream: return
    originals = local if isinstance(local, list) else [local]
    bars = merged if isinstance(merged, list) else [merged]
    for original, bar in zip(originals, bars):
        if not isinstance(original, dict) or not isinstance(bar, dict): continue
        old, module = original.get(name), bar.get(name)
        if not isinstance(old, dict) or not isinstance(module, dict): continue
        if old.get('exec') in (legacy, stream):
            module['exec'] = stream
            module.pop('interval', None)
            for key in ('restart-interval', 'exec-on-event'):
                if key in old: module[key] = old[key]
                elif key in template: module[key] = template[key]
        elif old.get('exec') and module.get('exec') == old['exec']:
            for key in ('interval', 'restart-interval', 'exec-on-event'):
                if key in old: module[key] = old[key]
                else: module.pop(key, None)


def migrate_calendar_clock(local, merged, remote):
    # A profile without a merge baseline can still carry the old stock alternate.
    template = remote.get('clock') if isinstance(remote, dict) else None
    if not isinstance(template, dict) or 'format-alt' in template:
        return
    calendar = '$HOME/.config/hypr/scripts/quick-panel.sh clock'
    if template.get('on-click') != calendar:
        return
    originals = local if isinstance(local, list) else [local]
    bars = merged if isinstance(merged, list) else [merged]
    for original, bar in zip(originals, bars):
        old = original.get('clock') if isinstance(original, dict) else None
        clock = bar.get('clock') if isinstance(bar, dict) else None
        if not isinstance(old, dict) or not isinstance(clock, dict) or old.get('format-alt') != '{:%Y-%m-%d  %H:%M:%S}':
            continue
        if clock.get('on-click') == calendar and old.get('format-alt-click', 'click-left') == 'click-left':
            clock.pop('format-alt', None)
        else:
            clock.setdefault('format-alt', old['format-alt'])


def merge_file(name, base, local, remote):
    ownership = policy(name)
    # Always deliver a complete release, including when the local copy is
    # unregistered, modified, deleted, or unchanged in the incoming commit.
    if ownership == 'release': return remote
    if local is None:
        # Older profiles had no file until their first workspace edit. Absence
        # means Individual, not consent to adopt the new fresh-install KDE mode.
        if name == 'workspaces/rules.json' and remote is not None:
            return b'{"version":1,"workspaces":{}}\n'
        return remote
    if ownership == 'keep' or remote is None: return local
    if name == 'theme/state.json':
        # Menu backgrounds are fresh-install defaults. Keep saved choices even
        # when they happen to equal an older release's default.
        try:
            saved, incoming = json.loads(local), json.loads(remote)
            if isinstance(saved, dict) and isinstance(incoming, dict):
                choices = {key: saved[key] for key in ('launcher_wallpaper', 'launcher_background')
                           if key in saved}
                if any(incoming.get(key, _MISSING) != value for key, value in choices.items()):
                    incoming.update(choices)
                    remote = (json.dumps(incoming, indent=2)+'\n').encode()
        except (UnicodeDecodeError, ValueError): pass
    old_hash = base.get('sha256') if base else None
    if sha(local) == old_hash or local == remote: return remote
    if sha(remote) == old_hash: return local
    ancestor = base.get('text') if base else None
    try:
        a, b = local.decode('utf-8'), remote.decode('utf-8')
        if name.endswith('.json'):
            # An older/copied profile can have preferences before registration.
            # Retain its choices while filling new defaults, without Git history.
            local_json, remote_json = json.loads(a), json.loads(b)
            original = json.loads(ancestor) if ancestor is not None else (
                {} if isinstance(remote_json, dict) else [] if isinstance(remote_json, list) else None)
            merged = merge_json(original, local_json, remote_json)
            if name == 'waybar/config.json':
                migrate_calendar_clock(local_json, merged, remote_json)
                merge_bar_schedule(local_json, merged, remote_json, 'custom/recording',
                                   'python3 ~/.config/hypr/recording/service.py --bar',
                                   'python3 ~/.config/hypr/recording/service.py --watch-bar')
                merge_bar_schedule(local_json, merged, remote_json, 'custom/updates',
                                   'python3 $HOME/.config/hypr/updates/service.py --status',
                                   'python3 "$HOME/.config/hypr/updates/service.py" --watch-bar')
            return (json.dumps(merged, indent=2)+'\n').encode()
        if ancestor is not None:
            with tempfile.TemporaryDirectory(prefix='xetal-merge-') as temp:
                paths = [Path(temp)/s for s in ('local', 'base', 'update')]
                for path, text in zip(paths, (a, ancestor, b)): path.write_text(text)
                result = subprocess.run(['git', 'merge-file', '-p', *map(str, paths)], capture_output=True)
                if result.returncode == 0: return result.stdout
    except (UnicodeDecodeError, ValueError): pass
    # User configuration wins a genuine preference conflict. The complete
    # staged configuration must still validate before anything is activated.
    print('Keeping personal configuration: '+name+' (overlapping changes or no merge baseline).', flush=True)
    return local


def merge_profile(live, upstream, stage, commit):
    old = installed(live); new = metadata(upstream, commit)
    stage.mkdir(parents=True)
    # Build a review tree of managed files and custom Hyprland includes only.
    # Browser profiles, Dolphin caches, recordings, etc. are never copied or changed.
    names = set(old['files']) | set(new['files'])
    extras = [p for p in live.rglob('*.conf') if not IGNORE.intersection(p.relative_to(live).parts)
              and not str(p.relative_to(live)).startswith('dolphin/')]
    for path in extras:
        relative = str(path.relative_to(live)); destination = location(stage, relative)
        if not path.is_symlink(): destination.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(path, destination)
    expected = {}
    for name in sorted(names):
        current = location(live, name); local = read(current); incoming = read(location(upstream, name))
        expected[name] = sha(local)
        base = old['files'].get(name)
        merged = merge_file(name, base, local, incoming)
        if (policy(name) == 'release' and local is not None and local != incoming
                and (base is None or sha(local) != base['sha256'])):
            print('Replacing local application file: '+name+' (original saved at activation).', flush=True)
        destination = location(stage, name)
        if merged is None: destination.unlink(missing_ok=True); continue
        mode = (new['files'][name]['mode'] if policy(name) == 'release' or local is None
                else current.stat().st_mode & 0o777)
        atomic(destination, merged, mode)
    write_json(stage/META, new)
    expected[META] = sha(read(live/META))
    # Icon choices refer to copied artwork. Include those private dependencies
    # in the build tree so an update can prepare the same selected icon set.
    for relative in ('icon_themes/custom','icon_themes/imported'):
        source=live/relative
        if source.is_dir() and not source.is_symlink():
            shutil.copytree(source,stage/relative,dirs_exist_ok=True)
    # Reuse compiler caches only inside the review tree. Builders check source
    # and installed-library fingerprints before accepting these binaries.
    for relative in ('theme/qt5', 'theme/qt6', 'theme/gtk3', 'effects/burn/.build', 'effects/cube/.build', 'effects/minimize/.build',
                     'effects/window_close/.build', 'effects/wobbly/.build', 'runtime/notices/.build', 'runtime/cursor_probe/.build', 'runtime/window_memory/.build', 'clipboard/.build'):
        source = live/relative
        if source.is_dir() and not source.is_symlink():
            shutil.copytree(source, stage/relative, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns('*.lock', 'build.log'), symlinks=True)
    return expected


def prepare_plan(live, stage, expected, commit, automatic=True):
    """Include freshly built libraries, but do not touch any live file yet."""
    changes = {}
    for path in sorted(stage.rglob('*')):
        if not path.is_file() or path.is_symlink(): continue
        name = str(path.relative_to(stage))
        if (IGNORE - {'.build', 'build'}).intersection(Path(name).parts): continue
        if name.startswith('control_panel/.build/') and name != 'control_panel/.build/xetal-control-panel': continue
        if name.startswith('file_manager/.build/') and name != 'file_manager/.build/xetal-files': continue
        if '__pycache__' in path.parts or path.suffix in ('.pyc', '.o') or transient_lock(Path(name)) or path.name == 'build.log': continue
        current = location(live, name); old = read(current); data = path.read_bytes()
        if data != old or (current.exists() and path.stat().st_mode & 0o777 != current.stat().st_mode & 0o777):
            expected.setdefault(name, sha(old))
            changes[name] = {'sha256': sha(data), 'mode': path.stat().st_mode & 0o777}
    new = installed(stage)
    for name, entry in installed(live)['files'].items():
        if (name not in new['files'] and not (stage/name).exists()
                and (policy(name) == 'release' or sha(read(location(live, name))) == entry['sha256'])):
            changes[name] = None
    return {'version': 1, 'revision': revision(commit), 'created': now(), 'automatic': automatic,
            'expected': expected, 'changes': changes}


def check_plan(live, stage, plan):
    if plan.get('version') != 1: raise ValueError('Unsupported update transaction.')
    revision(plan['revision'])
    for name, digest in plan['expected'].items():
        if sha(read(location(live, name))) != digest:
            raise RuntimeError('Your settings changed after preparation: '+name+'. The update will be prepared again.')
    for name, entry in plan['changes'].items():
        location(live, name)
        if entry is not None and sha(read(location(stage, name))) != entry['sha256']:
            raise RuntimeError('Prepared update failed its integrity check: '+name)


def apply_plan(live, stage, plan, state):
    check_plan(live, stage, plan)
    backup = state/'backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    backup.mkdir(parents=True, mode=0o700)
    before = {}
    for name in plan['changes']:
        path = location(live, name); data = read(path)
        before[name] = None if data is None else {'sha256': sha(data), 'mode': path.stat().st_mode & 0o777}
        if data is not None: atomic(location(backup/'files', name), data, before[name]['mode'])
    journal = {'version': 1, 'target': str(live), 'stage': str(stage), 'revision': plan['revision'],
               'before': before, 'after': plan['changes'], 'completed': False}
    write_json(backup/'transaction.json', journal)
    write_json(state/'transaction.json', {'backup': str(backup)})
    try:
        for name, entry in plan['changes'].items():
            path = location(live, name)
            if entry is None: path.unlink(missing_ok=True)
            else: atomic(path, (stage/name).read_bytes(), entry['mode'])
        journal['completed'] = True; write_json(backup/'transaction.json', journal)
        write_json(state/'last-backup.json', {'backup': str(backup)})
        (state/'transaction.json').unlink(missing_ok=True)
        return backup
    except BaseException:
        recover(live, state)
        raise


def recover(live, state):
    active = json_file(state/'transaction.json')
    if not active: return
    backup = Path(active['backup']); record = json_file(backup/'transaction.json')
    if record['target'] != str(live): raise ValueError('Update recovery belongs to a different profile.')
    if not record['completed']:
        for name, before in record['before'].items():
            path = location(live, name); current = sha(read(path)); after = record['after'][name]
            if current not in (before['sha256'] if before else None, after['sha256'] if after else None):
                raise RuntimeError('Recovery kept an independently changed file: '+name)
            if before is None: path.unlink(missing_ok=True)
            else:
                data = location(backup/'files', name).read_bytes()
                if sha(data) != before['sha256']: raise ValueError('Damaged rollback copy: '+name)
                atomic(path, data, before['mode'])
    else:
        # A process can stop after committing files but before recording the
        # rollback pointer. Complete that bookkeeping on the next login.
        write_json(state/'last-backup.json', {'backup': str(backup)})
    (state/'transaction.json').unlink(missing_ok=True)


def rollback_plan(live, backup):
    record = json_file(backup/'transaction.json')
    if not record or record['target'] != str(live) or not record['completed']:
        raise ValueError('This backup is not a completed update for this profile.')
    expected = {name: (entry['sha256'] if entry else None) for name, entry in record['after'].items()}
    previous = json_file(backup/'files'/META)
    return {'version': 1, 'revision': revision(previous['revision']), 'created': now(),
            'release_version': previous.get('release_version',''),
            'automatic': False, 'expected': expected, 'changes': record['before'], 'runtime': previous.get('runtime')}

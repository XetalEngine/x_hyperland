#!/usr/bin/env python3
"""Install/revoke one explicitly authenticated, digest-pinned monitor rule.

This installer itself is NEVER passwordless. The resulting rule permits only
the selected ELF executable, without arguments, via sudo's checked file
descriptor. Replacing/updating that executable invalidates its authorization.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

POLICIES = Path('/etc/sudoers.d')
RECORDS = Path('/var/lib/hyperfusion/monitor-authorization')
HEADER = '# Hyper Fusion System Monitor authorization v1\n'


def fingerprint(path):
    path = Path(path).resolve(strict=True)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not info.st_mode & 0o111 or stream.read(4) != b'\x7fELF':
            raise ValueError('Choose a native executable or AppImage without command-line arguments to remember authorization.')
        stream.seek(0);digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return str(path), digest


def policy(uid, path, digest):
    if not isinstance(uid,int) or uid <= 0:raise ValueError('A regular user account is required.')
    if not path.startswith('/') or any(c in path for c in '\n\r\0*?[]'):raise ValueError('Executable paths containing wildcards are not supported for remembered authorization.')
    if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):raise ValueError('Invalid executable digest.')
    escaped=''.join('\\'+c if c in '\\,:= #!\t*?[]' else c for c in path)
    alias=f'HF_MONITOR_{uid}'
    return (HEADER+f'Cmnd_Alias {alias} = sha256:{digest} {escaped} ""\n'
            f'Defaults!{alias} fdexec=always\n'
            f'Defaults!{alias} env_keep += "DISPLAY XAUTHORITY QT_QPA_PLATFORM=xcb APPIMAGE_EXTRACT_AND_RUN=1"\n'
            f'#{uid} ALL=(root) NOPASSWD: NOSETENV: {alias}\n')


def private_root_directory(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o755)
    for parent in (path,*path.parents):
        info=parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=0 or info.st_mode&0o022:
            raise ValueError('Administrator policy directory is not owned securely by root.')


def install(request, uid):
    private_root_directory(POLICIES);private_root_directory(RECORDS)
    target=POLICIES/f'hyperfusion-monitor-{uid}'
    record=RECORDS/f'{uid}.json'
    if target.is_symlink() or target.exists() and not target.read_text().startswith(HEADER):
        raise ValueError('An unrelated administrator rule already uses this name.')
    if request.get('action')=='remove':
        target.unlink(missing_ok=True);record.unlink(missing_ok=True);return
    if request.get('action')!='install':raise ValueError('Unknown authorization operation.')
    path,digest=fingerprint(request['path'])
    if digest!=request['sha256']:raise ValueError('The application changed. Reopen its configuration and try again.')
    content=policy(uid,path,digest)
    with tempfile.NamedTemporaryFile(mode='w',prefix='.hyperfusion-monitor-',dir=POLICIES,delete=False) as out:
        temporary=Path(out.name);out.write(content);out.flush();os.fsync(out.fileno());os.fchmod(out.fileno(),0o440)
    try:
        validator=next((p for p in ('/usr/sbin/visudo','/usr/bin/visudo') if Path(p).is_file()),None)
        if not validator:raise ValueError('Install sudo and visudo before remembering authorization.')
        checked=subprocess.run([validator,'-cf',str(temporary)],capture_output=True,text=True)
        if checked.returncode:raise ValueError('Administrator rule validation failed: '+checked.stderr.strip())
        temporary.replace(target)
    finally:temporary.unlink(missing_ok=True)
    # Readable metadata contains no password; the root-owned rule is authority.
    with tempfile.NamedTemporaryFile(mode='w',prefix='.monitor-',dir=RECORDS,delete=False) as out:
        temporary=Path(out.name);json.dump({'path':path,'sha256':digest},out);out.flush();os.fsync(out.fileno());os.fchmod(out.fileno(),0o644)
    temporary.replace(record)


def main():
    try:
        uid=int(os.environ.get('SUDO_UID','0'))
        if os.geteuid()!=0 or uid<=0:raise ValueError('Authenticate as your own user to change this authorization.')
        raw=sys.stdin.read(16385)
        if len(raw)>16384:raise ValueError('Authorization request is too large.')
        install(json.loads(raw),uid)
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as error:
        print(str(error),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())

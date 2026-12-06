"""Per-command monitor compatibility and explicitly approved sudo access."""
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'control_center/state/system-monitor.json'
HELPER=ROOT/'scripts/monitor-authorize.py'
RECORD=Path('/var/lib/hyperfusion/monitor-authorization')/f'{os.getuid()}.json'
POLICY=Path('/etc/sudoers.d')/f'hyperfusion-monitor-{os.getuid()}'


def arguments(command):
    args=shlex.split(command)
    if not args:raise ValueError('Choose an application first.')
    args[0]=os.path.expanduser(os.path.expandvars(args[0]))
    args[0]=shutil.which(args[0]) or args[0]
    return args


def is_appimage(command):
    try:return arguments(command)[0].lower().endswith('.appimage')
    except ValueError:return False


def options(command):
    result={'extract':is_appimage(command)}
    try:
        data=json.loads(STATE.read_text())
        if data.get('command')==arguments(command):result['extract']=data.get('extract',result['extract']) is True
    except (OSError,ValueError,TypeError):pass
    return result


def save(command,extract):
    STATE.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=STATE.parent,prefix='.monitor-',delete=False) as out:
        path=Path(out.name);json.dump({'version':1,'command':arguments(command),'extract':bool(extract)},out)
        out.flush();os.fsync(out.fileno())
    path.replace(STATE)


def specification(command):
    args=arguments(command)
    if len(args)!=1:raise ValueError('Remembering authorization requires a single executable without arguments.')
    spec=importlib.util.spec_from_file_location('monitor_authorize',HELPER)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    path,digest=module.fingerprint(args[0])
    return {'path':path,'sha256':digest}


def remembered(command):
    try:return POLICY.exists() and json.loads(RECORD.read_text())==specification(command)
    except (OSError,ValueError):return False


def authorize(command,enabled):
    if enabled:
        spec=specification(command)
        try:
            if remembered(command):return
        except (OSError,ValueError):pass
        request={'action':'install',**spec}
    else:
        if not RECORD.exists() and not POLICY.exists():return
        request={'action':'remove'}
    env={**os.environ,'SUDO_ASKPASS':str(ROOT/'scripts/sudo-askpass.sh')}
    result=subprocess.run(['/usr/bin/sudo','--askpass','--','/usr/bin/python3',str(HELPER)],
                          input=json.dumps(request),capture_output=True,text=True,env=env,timeout=180)
    if result.returncode:raise ValueError(result.stderr.strip() or 'Administrator authorization was canceled.')

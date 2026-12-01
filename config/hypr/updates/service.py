#!/usr/bin/env python3
"""One session-owned update checker; Waybar only reads its cached status."""
from __future__ import annotations
from contextlib import contextmanager
import argparse
import fcntl
import html
import json
import os
from pathlib import Path
import random
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

import badge_stream
import github
import update_engine as engine
import release_version
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'runtime'))
import runtime_policy

ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home()/'.local/state/xetal-hyprland/updates'
CACHE = Path.home()/'.cache/xetal-hyprland/updates'
READY_MESSAGE = 'Update ready. Restart to finish updating.'


def pending_update(state, current):
    """A cached ready label is not evidence that there is an installable update."""
    try:
        pending = engine.json_file(state/'pending.json')
        if not isinstance(pending, dict): return None
        engine.revision(pending.get('revision'))
        if pending['revision'] == current and not (pending.get('rollback') or pending.get('runtime_setup')):
            return None
        stage = Path(pending['stage']); plan_path = Path(pending.get('plan', str(stage/'plan.json')))
        if not stage.resolve().is_relative_to(state.resolve()) or not plan_path.resolve().is_relative_to(state.resolve()):
            return None
        plan = engine.json_file(plan_path, {})
        if not stage.is_dir() or not isinstance(plan, dict) or plan.get('revision') != pending['revision']:
            return None
        return pending
    except (OSError, ValueError, KeyError, TypeError): return None


def restart_ready(value, pending=None):
    """A completed update can restart; a download or failed build cannot."""
    phase = value.get('phase', 'current')
    if phase in ('ready', 'rollback'):
        return bool(pending and pending.get('revision') and
                    (pending.get('rollback') if phase == 'rollback' else
                     pending['revision'] == (value.get('prepared') or value.get('latest')) and
                     (pending['revision'] != value.get('current') or pending.get('runtime_setup'))))
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    return bool(phase == 'current' and signature and value.get('restart_session') == signature
                and value.get('restart_revision') == value.get('current'))


def prepare_restart(root=None, state=None):
    """An explicit Restart can approve an update prepared by an older updater."""
    root, state = root or ROOT, state or STATE
    with engine.locked(state):
        pending = engine.json_file(state/'pending.json')
        if not restart_ready(status(state, root), pending):
            raise RuntimeError('The update is not ready to restart. Check its progress and try again.')
        if pending:
            stage = Path(pending['stage'])
            plan_path = Path(pending.get('plan', str(stage/'plan.json')))
            if not stage.resolve().is_relative_to(state.resolve()) or not plan_path.resolve().is_relative_to(state.resolve()):
                raise ValueError('The prepared update is outside its private state directory.')
            plan = engine.json_file(plan_path, {})
            if not stage.is_dir() or plan.get('revision') != pending['revision']:
                raise RuntimeError('The prepared update is missing. Run Update! again before restarting.')
            # Full integrity/configuration validation still runs at activation.
            pending['automatic'] = False
            engine.write_json(state/'pending.json', pending)


def preferences(state=None):
    state = state or STATE
    value = engine.json_file(state/'settings.json', {})
    # Older automatic-update preferences no longer authorize downloads.
    return {'interval': max(300, min(86400, int(value.get('interval', 900))))}


def checked_since(value, started):
    """Only a successful network check begun after this request is fresh."""
    return (value.get('check_ok') is True and value.get('check_started', 0) >= started
            and value.get('checked', 0) >= value.get('check_started', 0)
            and not value.get('retry_at'))


def status(state=None, root=None):
    state = state or STATE
    value = engine.json_file(state/'status.json', {})
    # Direct development installs update the inventory while the session checker
    # stays alive. The installed revision wins over its cached failure/status.
    if root is None and state != STATE: return value
    try:
        installed = engine.installed_identity(root or ROOT)
        current = installed['revision']
        value['current_version'] = installed.get('release_version', '')
    except (OSError, ValueError, RuntimeError): current = value.get('current')
    value.setdefault('current_version', '')
    if not current: return value
    pending = pending_update(state, current)
    value['prepared_version'] = pending.get('release_version', '') if pending else ''
    if value.get('latest') == current:
        value['latest_version'] = value.get('current_version', '')
    if value.get('phase') == 'rollback': return value
    if value.get('phase') == 'runtime-required' and current == value.get('current'): return value
    runtime_ready = value.get('phase') == 'ready' and pending and pending.get('runtime_setup')
    if current == value.get('latest') and value.get('phase') not in ('checking', 'preparing') and not runtime_ready:
        message = (value.get('message', 'Could not confirm the latest version.')
                   if value.get('check_ok') is False and value.get('retry_at') else
                   READY_MESSAGE if restart_ready(value) else 'Your desktop is up to date.')
        value.update(phase='current', current=current, failed_revision='', retry_prepare=False,
                     prepared='', message=message)
        value['github'] = {**value.get('github', {}), 'base':current, 'relation':'identical'}
    elif current != value.get('current'):
        value.update(phase='current', current=current, failed_revision='', retry_prepare=False,
                     prepared='',
                     message='Local desktop revision changed. Checking GitHub will refresh its status.')
        value['github'] = {**value.get('github', {}), 'relation':'unknown'}
    elif (value.get('phase') in ('available','attention') and value.get('github', {}).get('base')
          and value['github']['base'] != current):
        value.update(phase='current', failed_revision='', retry_prepare=False,
                     message='The local desktop changed. Checking GitHub will compare this revision.')
        value['github'] = {**value['github'], 'relation':'unknown'}
    superseded = (value.get('github', {}).get('base') == current and
                  value['github'].get('relation') in ('behind', 'diverged', 'identical') and not runtime_ready)
    if value.get('phase') == 'ready' and (superseded or not restart_ready(value, pending)):
        ahead = (value.get('github', {}).get('relation') == 'ahead' and
                 value['github'].get('base') == current and value.get('latest') != current)
        value.update(phase='available' if ahead else 'current', prepared='',
                     message='A new desktop update is available. Prepare it before restarting.' if ahead else
                             'No prepared desktop update is waiting to be installed.')
    return value


def publish(state=None, **changes):
    state = state or STATE
    value = status(state); value.update(changes); engine.write_json(state/'status.json', value)
    return value


@contextmanager
def request_lock(state):
    # This short queue lock is separate from the long install/build lock.
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state/'request.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def request(action, state=None):
    state = state or STATE
    if action not in ('check', 'prepare', 'setup', 'rollback'): raise ValueError('Unknown update action.')
    with request_lock(state):
        queued = engine.json_file(state/'request.json', {})
        if (time.time()-queued.get('time', 0) < 300 and queued.get('action') in ('prepare', 'setup', 'rollback')
                and (action == 'check' or action == queued['action'])):
            return queued
        value = {'action': action, 'time': time.time(), 'id': uuid.uuid4().hex}
        engine.write_json(state/'request.json', value)
        return value


def badge(value, root=None):
    phase = value.get('phase', 'current')
    labels = {'available': '↻ UPDATE', 'preparing': '↻ UPDATING', 'ready': '✓ UPDATE READY',
              'attention': '↻ UPDATE !', 'runtime-required': '↻ SETUP REQUIRED', 'rollback': '↶ ROLLBACK'}
    text = labels.get(phase, '')
    if restart_ready(value): text = '↻ RESTART'
    if phase == 'ready' or restart_ready(value):
        try:
            options = engine.json_file((root or ROOT)/'waybar/options.json', {})
        except (OSError, ValueError):
            options = {}
        if (isinstance(options, dict) and options.get('version') == 1
                and isinstance(options.get('hidden'), list) and 'custom/updates#ready' in options['hidden']):
            text = ''
    # No idle/checking icon, and no update notice for a connection error alone.
    if phase == 'attention' and not (value.get('github', {}).get('relation') == 'ahead'
                                    and value.get('latest') != value.get('current')):
        text = ''
    message = value.get('message', 'Xetal desktop updates · Click to check and manage updates')
    if phase == 'available': message += '\nOpen Desktop Updates to check for the latest version before downloading.'
    if value.get('prepared'): message += '\nPrepared desktop · '+release_version.label(value.get('prepared_version'), value['prepared'])
    if value.get('latest'): message += '\nGitHub main · '+release_version.label(value.get('latest_version'), value['latest'])
    return {'text': text, 'class': phase, 'tooltip': html.escape(message)}


def check(root=None, state=None):
    root, state = root or ROOT, state or STATE
    installed = engine.installed(root)
    current = installed['revision']; value = status(state, root)
    started = time.time()
    try:
        if started < value.get('retry_at', 0):
            raise github.RetryLater('Checks are temporarily paused. Try Check now again shortly.', value['retry_at'])
        latest = github.latest(current, value.get('github'))
        pending = pending_update(state, current)
        prepared = pending and pending['revision'] == latest['sha'] and (
            latest['relation'] == 'ahead' or (pending.get('runtime_setup') and current == latest['sha']))
        phase = 'ready' if prepared else 'available' if latest['relation'] == 'ahead' else 'current'
        message = (READY_MESSAGE if prepared else
                   'A new Xetal desktop update is available. Choose Update! to download the latest version.' if phase == 'available' else
                   'Your desktop is up to date.' if latest['relation'] == 'identical' else
                   'This build is ahead of main or has a different history. Automatic downgrades are disabled.')
        if pending and pending.get('rollback'): phase = 'rollback'; message = 'Rollback is queued for your next Hyprland login.'
        elif not pending and latest['relation'] == 'ahead' and value.get('failed_revision') == latest['sha']:
            phase = 'attention'; message = value.get('message', 'Update preparation needs attention.')
        required = engine.json_file(state/'runtime-required.json', {})
        if latest['sha'] == current and (root/'runtime/manifest.json').exists():
            local_problem = runtime_policy.problem(root)
            if local_problem:
                required = {'revision': current, 'required': runtime_policy.contract(runtime_policy.manifest(root))['hyprland'], 'message': local_problem}
                engine.write_json(state/'runtime-required.json', required)
            else:
                (state/'runtime-required.json').unlink(missing_ok=True); required = {}
        if required.get('revision') == latest['sha']:
            phase = 'runtime-required'
            message = (value.get('message', required['message']) if value.get('phase') == 'runtime-required'
                       and value.get('failed_revision') == latest['sha'] else required['message'])
        if phase == 'current' and restart_ready({**value, 'phase': phase, 'current': current}):
            message = READY_MESSAGE
        return publish(state, phase=phase, current=current, current_version=installed.get('release_version',''),
                       latest=latest['sha'], latest_version=(installed.get('release_version','') if latest['sha'] == current
                                                          else latest.get('release_version','')),
                       title=latest['message'],
                       github=latest, message=message, checked=time.time(), retry_at=0,
                       check_started=started, check_ok=True,
                       prepared=pending.get('revision','') if pending else '',
                       prepared_version=pending.get('release_version','') if pending else '',
                       failed_revision=value.get('failed_revision','') if phase in ('attention','runtime-required') else '')
    except Exception as error:
        retry_at = getattr(error, 'retry_at', time.time()+900)
        phase = value.get('phase', 'current')
        if phase == 'checking':
            verified_ahead = value.get('github', {}).get('relation') == 'ahead' and value['github'].get('base') == current
            phase = 'available' if verified_ahead else 'current'
        return publish(state, message='Could not check GitHub: '+str(error), checked=time.time(), retry_at=retry_at,
                       check_started=started, check_ok=False,
                       phase=phase)


def worker(commit, manual=False, setup=False):
    os.nice(10)
    with tempfile.TemporaryDirectory(prefix='download-', dir=STATE) as temporary:
        print('Downloading GitHub main commit '+commit[:8]+'…', flush=True)
        source = github.source(commit, CACHE, Path(temporary)/'source')
        if setup:
            args = [sys.executable, str(source/'installer/launcher.py'), '--gui', '--update']
        else:
            args = [sys.executable, str(source/'installer/update.py'), '--revision', commit]
            if manual: args.append('--manual')
        # The installer has already printed the useful failure reason. Preserve
        # it as the log's last line instead of adding a raw command traceback.
        return subprocess.run(args).returncode


def queue_rollback(root=None, state=None):
    root, state = root or ROOT, state or STATE
    with engine.locked(state):
        record = engine.json_file(state/'last-backup.json')
        if not record: raise RuntimeError('There is no completed update to roll back yet.')
        backup = Path(record['backup']); plan = engine.rollback_plan(root, backup)
        required = plan.get('runtime')
        if required and not runtime_policy.matches_requirement(required):
            raise RuntimeError('This backup requires Hyprland '+required['hyprland']+'. Use Setup for that desktop release to restore the compositor and profile together.')
        engine.check_plan(root, backup/'files', plan)
        engine.write_json(state/'rollback-plan.json', plan)
        engine.write_json(state/'pending.json', {'stage': str(backup/'files'), 'plan': str(state/'rollback-plan.json'),
                                               'revision': plan['revision'], 'release_version': plan.get('release_version',''),
                                               'automatic': False, 'rollback': True})
        publish(state, phase='rollback', message='Rollback is queued for your next Hyprland login.')


def activate(root=None, state=None):
    root, state = root or ROOT, state or STATE
    with engine.locked(state):
        engine.recover(root, state)
        pending = engine.json_file(state/'pending.json')
        # Legacy background downloads need an explicit Restart before activation.
        if not pending or pending.get('automatic'): return False
        stage = Path(pending['stage'])
        if not stage.resolve().is_relative_to(state.resolve()): raise ValueError('Prepared update is outside its private state directory.')
        if (engine.installed(root)['revision'] == pending['revision'] and
                not pending.get('rollback') and not pending.get('runtime_setup')):
            (state/'pending.json').unlink(); return False
        plan = engine.json_file(Path(pending.get('plan', str(stage/'plan.json'))))
        try:
            if pending.get('rollback'):
                required = plan.get('runtime')
                if required and not runtime_policy.matches_requirement(required):
                    raise RuntimeError('The queued backup requires a different compositor. Use Setup to restore its matching version.')
            elif (stage/'runtime/manifest.json').exists():
                message = runtime_policy.problem(stage)
                if message:
                    engine.write_json(state/'runtime-required.json', {'revision':pending['revision'],
                        'required':runtime_policy.contract(runtime_policy.manifest(stage))['hyprland'], 'message':message})
                    publish(state, phase='runtime-required', current=engine.installed(root)['revision'],
                            latest=pending['revision'], message=message, failed_revision=pending['revision'])
                    return False
            elif (root/'runtime/manifest.json').exists():
                raise RuntimeError('This prepared update predates compositor version management. Prepare the latest desktop release again.')
            engine.check_plan(root, stage, plan)
            if not pending.get('rollback'):
                with tempfile.TemporaryDirectory(prefix='verify-', dir=state) as directory:
                    sys.path.insert(0, str(stage/'compat'))
                    import hypr_compat
                    candidate = hypr_compat.candidate(stage, directory)
                    checked = subprocess.run(['Hyprland', '--verify-config', '--config', str(candidate)], capture_output=True, text=True, timeout=30)
                    if checked.returncode or 'config ok' not in checked.stdout:
                        raise RuntimeError('This update needs preparation for the current Hyprland version. Your desktop was kept.')
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            (state/'pending.json').unlink()
            publish(state, phase='attention', message=str(error), retry_prepare=True)
            return False
        backup = engine.apply_plan(root, stage, plan, state)
        (state/'pending.json').unlink(missing_ok=True)
        (state/'runtime-required.json').unlink(missing_ok=True)
        publish(state, phase='current', current=plan['revision'],
                current_version=engine.installed(root).get('release_version',''), installed=engine.now(),
                message='Desktop update installed.' if not pending.get('rollback') else 'Previous desktop version restored.',
                backup=str(backup), retry_prepare=False, failed_revision='',
                github={**status(state).get('github',{}),'base':'','relation':'unknown'})
        return True


def take_request(state=None, *, details=False):
    state = state or STATE
    path = state/'request-handled.json'
    with request_lock(state):
        try: os.replace(state/'request.json', path)
        except FileNotFoundError: return None
        command = engine.json_file(path, {})
    if time.time()-command.get('time', 0) >= 300: return None
    # Requests from an older, still-open update window have no identifier.
    command.setdefault('id', uuid.uuid4().hex)
    return command if details else command.get('action')


def stop_worker(process):
    """Stop only this worker and its compiler descendants, even separate groups."""
    if process is None or process.poll() is not None: return
    handles = []
    def freeze(pid):
        try:
            handle = os.pidfd_open(pid); signal.pidfd_send_signal(handle, signal.SIGSTOP)
            handles.append(handle)
            for child in (Path('/proc')/str(pid)/'task'/str(pid)/'children').read_text().split(): freeze(int(child))
        except (OSError, ValueError): pass
    freeze(process.pid)
    for handle in reversed(handles):
        try: signal.pidfd_send_signal(handle, signal.SIGKILL)
        except OSError: pass
        finally: os.close(handle)
    try: process.wait(timeout=3)
    except subprocess.TimeoutExpired: pass


def serve():
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    if not signature: return
    runtime = badge_stream.instance_dir()
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with badge_stream.listen(runtime) as bar, (STATE/'daemon.lock').open('a') as lock, socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as session:
        if bar is None: return
        try: session.connect(str(runtime/'.socket2.sock'))
        except (FileNotFoundError, ConnectionRefusedError): return
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                # Another login or an older updater owns the user's update worker.
                bar.publish(badge(status()))
                if not bar.wait(session): return
        process = None; log = None; running_revision = ''; role = ''; running_request = None
        next_check = time.time()+random.uniform(35, 70)
        after_check = None; check_started = 0
        def finish_request(**changes):
            nonlocal running_request
            publish(active_request=None, completed_request=(running_request or {}).get('id', ''), **changes)
            running_request = None
        if status().get('active_request'):
            # The previous daemon exited without completing its request.
            publish(active_request=None, phase='attention', message='The previous update was interrupted. Choose Update! to try again.')
        def stop(*_): raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
        try:
            bar.publish(badge(status()))
            while bar.wait(session):
                settings = preferences(); verified_action = None
                if process and process.poll() is not None:
                    code = process.returncode; process = None
                    if log: log.close(); log = None
                    if role == 'check':
                        next_check = max(time.time()+settings['interval'], status().get('retry_at', 0))
                        if code == 0 and checked_since(status(), check_started):
                            verified_action = after_check
                        after_check = None
                        if not verified_action: finish_request()
                    elif code == 0:
                        if engine.installed(ROOT)['revision'] == running_revision:
                            finish_request(phase='current', current=running_revision, message=READY_MESSAGE, failed_revision='', prepared='',
                                           restart_revision=running_revision, restart_session=signature)
                        else:
                            pending = pending_update(STATE, engine.installed(ROOT)['revision'])
                            if pending and pending['revision'] == running_revision:
                                finish_request(phase='ready', message=READY_MESSAGE, failed_revision='', prepared=running_revision)
                            else:
                                finish_request(phase='attention', failed_revision=running_revision,
                                               message='Update stopped without a complete prepared desktop. See the update log.')
                    else:
                        lines = (STATE/'update.log').read_text(errors='replace').strip().splitlines()
                        detail = next((x for x in reversed(lines) if not x.startswith(('Traceback', '  File', 'subprocess.'))), 'See the update log.')
                        required = engine.json_file(STATE/'runtime-required.json', {})
                        if required.get('revision') == running_revision:
                            finish_request(phase='runtime-required', message='Update stopped. '+detail[-800:]+' Choose Update! to retry Setup.',
                                           failed_revision=running_revision)
                        else:
                            finish_request(phase='attention', message='Update preparation stopped. '+detail[-800:], failed_revision=running_revision)
                value = status()
                bar.publish(badge(value))
                if process: continue
                # Keep requests made while checking/building until the worker is idle.
                request = verified_action or take_request(details=True)
                action = request.get('action') if request else None
                if action == 'rollback':
                    running_request = request
                    try: queue_rollback(); finish_request()
                    except Exception as error: finish_request(phase='attention', message=str(error))
                    continue
                if not verified_action and (action in ('check', 'prepare', 'setup') or time.time() >= next_check):
                    # Every explicit download gets a new head check, even if the
                    # window has been open since an earlier successful check.
                    after_check = request if action in ('prepare', 'setup') else None
                    check_started = time.time()
                    running_request = request or {'id': uuid.uuid4().hex, 'action': 'check', 'time': check_started}
                    role = 'check'; log = (STATE/'check.log').open('w')
                    publish(phase='checking', message='Checking GitHub…', check_ok=False, active_request=running_request)
                    process = subprocess.Popen([sys.executable, str(Path(__file__)), '--check'],
                                               stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                    continue
                if not verified_action: continue
                pending = pending_update(STATE, value.get('current'))
                if pending and (pending.get('rollback') or pending.get('revision') == value.get('latest')) and action != 'setup':
                    finish_request(); continue
                eligible = value.get('latest') and (value.get('github', {}).get('relation') == 'ahead' or
                                                   (action == 'setup' and value.get('phase') == 'runtime-required'))
                if eligible:
                    role = 'prepare'
                    running_revision = engine.revision(value['latest'])
                    setup = action == 'setup' or value.get('phase') == 'runtime-required'
                    publish(phase='preparing', message='Opening Setup to finish the update…' if setup else
                            'Downloading, merging and validating the new desktop…', retry_prepare=False)
                    log = (STATE/'update.log').open('w')
                    args = [sys.executable, str(Path(__file__)), '--worker', running_revision]
                    args.append('--manual')
                    if setup: args.append('--setup')
                    process = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                else:
                    finish_request()
        except (KeyboardInterrupt, ConnectionError): pass
        finally:
            if process and process.poll() is None:
                stop_worker(process)
                finish_request(phase='available' if role == 'prepare' else 'current',
                               message='Update work paused at logout. Open Desktop Updates to check and try again.')
            elif running_request:
                finish_request()
            if log: log.close()


def main():
    parser = argparse.ArgumentParser(); mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--serve', action='store_true'); mode.add_argument('--status', action='store_true')
    mode.add_argument('--watch-bar', action='store_true')
    mode.add_argument('--activate', action='store_true'); mode.add_argument('--worker')
    mode.add_argument('--check', action='store_true'); parser.add_argument('--manual', action='store_true')
    parser.add_argument('--setup', action='store_true')
    args = parser.parse_args()
    try:
        if args.status:
            cached = badge_stream.snapshot()
            print(json.dumps(cached if cached is not None else badge(status())))
            return 0
        if args.watch_bar: badge_stream.watch(Path(__file__)); return 0
        if args.serve: serve()
        elif args.activate: return 20 if activate() else 0
        elif args.worker: return worker(engine.revision(args.worker), args.manual, args.setup)
        elif args.check: print(json.dumps(check(), indent=2))
        return 0
    except Exception as error:
        print(str(error), file=sys.stderr)
        if args.watch_bar: print(json.dumps({'text': ''}))
        elif not args.status: publish(phase='attention', message=str(error))
        return 1


if __name__ == '__main__': sys.exit(main())

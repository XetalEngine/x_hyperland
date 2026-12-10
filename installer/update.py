#!/usr/bin/env python3
"""Prepare an update; foreground Setup coordinates compositor and activation."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

import install
import dependencies
import login_setup
sys.path.insert(0, str(install.PAYLOAD/'updates'))
import update_engine as engine


class SetupRequired(RuntimeError):
    """Preparation needs the foreground package/installation workflow."""


def repair_user_directories(home):
    """Repair old accounts during download/preparation, without a logout.

    Run the incoming release's helper: the installed updater may predate this
    repair. Folder initialization is independent of the desktop transaction;
    errors are logged and the session fallback retries at a future login.
    """
    print('Checking standard user folders…', flush=True)
    try:
        subprocess.run([sys.executable, str(install.PAYLOAD/'scripts/user-directories.py')],
                       env={**os.environ, 'HOME': str(home)}, check=True,
                       capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as error:
        detail = (error.stderr or str(error)) if isinstance(error, subprocess.CalledProcessError) else str(error)
        print('Standard folder setup will retry at login: '+detail.strip()[-800:], flush=True)
        return False
    return True


def require_setup(state, commit, message, **details):
    # Keep the existing handoff format: older installed updaters must be able
    # to open this release's Setup before they can install their own update.
    with engine.locked(state):
        engine.write_json(state/'runtime-required.json', {
            'revision': commit, 'message': message, **details})
        (state/'pending.json').unlink(missing_ok=True)


def prepare(home, commit, automatic=True, allow_runtime=False, checkpoint=lambda:None):
    if os.geteuid() == 0: raise RuntimeError('Updates run as your desktop user, without sudo.')
    install.safe_home(home); engine.revision(commit)
    actual = install.source_revision()
    if actual != commit: raise RuntimeError('Downloaded source does not match the announced commit.')
    live = home/'.config/hypr'; state = home/'.local/state/xetal-hyprland/updates'
    message = install.runtime_install.policy.problem()
    if message and not allow_runtime:
        require_setup(state, commit, message,
                      required=install.runtime_install.policy.contract(install.runtime_install.policy.manifest())['hyprland'])
        raise SetupRequired(message)
    if allow_runtime:
        dependencies.prepare_repositories()
        dependencies.preflight()
        install.runtime_install.ensure(yes=True)
        install.runtime_install.restart_after_python_upgrade()
        checkpoint()
    errors = dependencies.check()
    if errors and allow_runtime:
        dependencies.install(yes=True)
        install.runtime_install.restart_after_python_upgrade()
        dependencies.repair_toolchain(yes=True)
        checkpoint(); errors = dependencies.check()
    if errors:
        message = 'Dependencies need attention; no desktop files changed.'
        if not allow_runtime:
            message = ('Setup is required to install this update’s desktop/build packages. '
                       'Keep existing preferences selected; administrator authentication may be required.')
            require_setup(state, commit, message, reason='dependencies', problems=errors)
            raise SetupRequired(message+'\n'+'\n'.join(errors))
        raise RuntimeError(message+'\n'+'\n'.join(errors))
    if allow_runtime:
        dependencies.prepare_account()
        checkpoint()
    with engine.locked(state):
        engine.recover(live, state)
        checkpoint()
        repair_user_directories(home)
        with tempfile.TemporaryDirectory(prefix='prepare-', dir=state) as temporary:
            root = Path(temporary); upstream = root/'upstream'; stage = root/'profile'
            print('Preparing release files and preserving personal settings…', flush=True)
            install.render(upstream, home, install.connected_monitors(), preserve_theme=True)
            expected = engine.merge_profile(live, upstream, stage, commit)
            # A retained .conf is read directly by the 0.56 compositor.
            main_config = stage/'hyprland.conf'
            if main_config.is_file():
                original = main_config.read_text()
                with_default = install.hypr_compat.with_donation_default(original)
                if with_default != original:
                    main_config.write_text(with_default)
            # These paths are not source-controlled and are created by the initial installer.
            for directory in ('dolphin/cache', 'dolphin/state', 'apps', 'assets/font-cache'):
                (stage/directory).mkdir(parents=True, exist_ok=True)
            print('Building desktop components for this computer…', flush=True)
            install.validate_config(stage)
            install.build(stage, checkpoint)
            subprocess.run([sys.executable, str(stage/'theme/update_widget.py')], check=True)
            print('Validating the complete prepared configuration…', flush=True)
            install.validate(stage)
            checkpoint()
            plan = engine.prepare_plan(live, stage, expected, commit, automatic)
            engine.check_plan(live, stage, plan)
            destination = state/('prepared-'+commit)
            if destination.exists(): shutil.rmtree(destination)
            os.replace(stage, destination)
            engine.write_json(destination/'plan.json', plan)
            engine.write_json(state/'pending.json', {'stage': str(destination), 'revision': commit,
                                                     'release_version': engine.installed(destination).get('release_version',''),
                                                     'automatic': automatic, 'runtime_setup': allow_runtime})
            (state/'runtime-required.json').unlink(missing_ok=True)
            print('Ready. '+('Installing the matching desktop now.' if allow_runtime else
                            'This update will activate at your next Hyprland login.'), flush=True)


def activate(home, login_choice=None):
    """Finish the desktop and its existing greeter before committing recovery."""
    import service
    root = home/'.config/hypr'
    state = home/'.local/state/xetal-hyprland/updates'
    install.commands.install()
    if not service.activate(root, state):
        raise RuntimeError('Update was prepared but could not be activated. Open Desktop Updates for details.')
    backup = Path(engine.json_file(state/'last-backup.json')['backup'])
    try:
        login_setup.apply(login_choice, root)
    except BaseException:
        # The greeter helper restores its own files on failure. Put the desktop
        # back only when the caller can also restore the matching packages.
        with engine.locked(state):
            if install.runtime_install.rollback_available():
                plan = engine.rollback_plan(root, backup)
                engine.apply_plan(root, backup/'files', plan, state)
                message = 'Sign-in setup failed. The previous desktop was restored.'
            else:
                message = ('Sign-in setup failed. Package rollback was disabled, so the matching new desktop was kept. '
                           'The previous settings backup is still available. Manual repair may be needed.')
                print(message, flush=True)
            service.publish(state, phase='attention', current=engine.installed(root)['revision'],
                            current_version=engine.installed(root).get('release_version',''),
                            message=message, retry_prepare=True)
        raise
    install.runtime_install.complete()


def main(argv=None):
    parser = argparse.ArgumentParser(); parser.add_argument('--revision', required=True)
    parser.add_argument('--manual', action='store_true')
    parser.add_argument('--runtime', action='store_true', help='Open administrator authentication for the matching compositor.')
    parser.add_argument('--activate', action='store_true', help='Activate a reviewed coordinated update before the next login.')
    parser.add_argument('--package-rollback', action='store_true',
                        help='Arch: download historical packages for automatic rollback (off by default).')
    login = parser.add_mutually_exclusive_group()
    login.add_argument('--fusion-login', dest='fusion_login', action='store_true', default=None)
    login.add_argument('--no-fusion-login', dest='fusion_login', action='store_false')
    parser.add_argument('--cancel-file', type=Path); args = parser.parse_args(argv)
    install.runtime_install.PACKAGE_ROLLBACK_ENABLED = args.package_rollback
    def checkpoint():
        if args.cancel_file and args.cancel_file.exists(): raise RuntimeError('Update cancelled after completing the current step.')
    try:
        if (args.runtime or args.activate) and not args.manual: raise ValueError('Compositor changes require a foreground Setup request.')
        if args.runtime and not args.activate: raise ValueError('A compositor change must activate its matching desktop in the same Setup run.')
        if args.fusion_login is not None and not (args.manual and args.activate):
            raise ValueError('Changing the login screen requires foreground Setup with activation.')
        prepare(Path.home(), args.revision, not args.manual, args.runtime, checkpoint)
        if args.activate:
            checkpoint()
            activate(Path.home(), args.fusion_login)
            print('Installed. Reboot to use Fusion sign-in and choose your desktop.' if args.fusion_login else
                  'Installed. Reboot when ready to start the upgraded system and matching desktop.' if args.runtime else
                  'Installed. Log out and sign in again to start the matching compositor and desktop.', flush=True)
    except SetupRequired as error:
        print(str(error), flush=True)
        if not args.manual: return 1
        try:
            checkpoint()
            print('Opening Setup to continue this update. Review the installation there; existing preferences are kept by default.', flush=True)
            result = subprocess.run([sys.executable, str(install.REPO/'installer/launcher.py'), '--gui', '--update'])
            if result.returncode:
                print('Update stopped: Setup was cancelled or failed. Details: '+
                      str(Path.home()/'.local/state/xetal-hyprland/setup.log'), file=sys.stderr)
            return result.returncode
        except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as setup_error:
            print('Could not finish Setup: '+str(setup_error), file=sys.stderr)
            return 1
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        install.runtime_install.rollback()
        print(str(error), file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Test deletion against a disposable, loopback-only SMB2 share.

Run with a Python environment containing impacket and a built files-tests:
    python test_smb_removal.py /path/to/files-tests
No root, host Samba configuration, existing shares or credentials are used.
"""
import multiprocessing
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def serve(share, ready):
    from impacket.smbserver import SimpleSMBServer
    server = SimpleSMBServer(listenAddress='127.0.0.1', listenPort=0)
    server.setSMB2Support(True)
    server.addShare('fixture', share, readOnly='no')
    ready.send(server.getServer().server_address[1])
    ready.close()
    server.start()


def main():
    binary = Path(sys.argv[1]).resolve()
    cache = Path.home()/'.cache'
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fusion-smb-removal-', dir=cache) as directory:
        base = Path(directory)
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen', QT_QPA_PLATFORMTHEME='',
                   XDG_DATA_DIRS='/usr/local/share:/usr/share', FUSION_FILES_ISOLATED='1',
                   DBUS_SYSTEM_BUS_ADDRESS='unix:path='+str(base/'no-system-bus'))
        env.pop('HYPRLAND_INSTANCE_SIGNATURE', None)
        for key, name in [('HOME', 'home'), ('TMPDIR', 'tmp'),
                          ('XDG_CONFIG_HOME', 'config'), ('XDG_DATA_HOME', 'data'),
                          ('XDG_CACHE_HOME', 'cache'), ('XDG_STATE_HOME', 'state'),
                          ('XDG_RUNTIME_DIR', 'runtime')]:
            path = base/name
            path.mkdir(mode=0o700)
            env[key] = str(path)
        profile = base/'profile'
        profile.mkdir()
        for source in ROOT.parent.iterdir():
            if source.name in ('theme', 'icon_themes'):
                shutil.copytree(source, profile/source.name,
                                ignore=shutil.ignore_patterns('__pycache__', '.build', 'generated', 'backups'))
            elif source.name != 'file_manager':
                (profile/source.name).symlink_to(source)
        (profile/'file_manager').mkdir()
        for source in ROOT.iterdir():
            if source.is_file() and source.suffix in ('.py', '.svg'):
                shutil.copy2(source, profile/'file_manager'/source.name)
        env['XETAL_FILES_ROOT'] = str(profile)
        share = base/'tmp'/'share'
        nested = share/'remove # café'/'subfolder'
        nested.mkdir(parents=True)
        (nested/'content.txt').write_text('disposable nested fixture\n')
        (share/'keep.txt').write_text('keep this sibling\n')
        parent, child = multiprocessing.Pipe(duplex=False)
        server = multiprocessing.Process(target=serve, args=(str(share), child))
        server.start()
        child.close()
        try:
            if not parent.poll(15):
                raise RuntimeError('The isolated SMB server did not start.')
            port = parent.recv()
            env['FUSION_TEST_SMB_ROOT'] = str(share)
            env['FUSION_TEST_SMB_URL'] = f'smb://127.0.0.1:{port}/fixture/'
            subprocess.run(['dbus-run-session', '--', str(binary),
                            'remoteRemovalCancellation',
                            'permanentRemovalRequiresConfirmationAndRemovesContents',
                            'newFolderAndPermanentDeleteCancellation',
                            'thumbnailsConfigurationAndTrashAnimation',
                            'permissionFailureRequestsAuthenticationAndCancellationKeepsFile',
                            'protectedRestoreUsesTrashMetadataAndKeepsCancelledItem',
                            'smbFolderDeletion'], env=env, check=True, timeout=180)
            assert not (share/'remove # café').exists()
            assert (share/'keep.txt').read_text() == 'keep this sibling\n'
        finally:
            parent.close()
            server.terminate()
            server.join(timeout=5)
            if server.is_alive():
                server.kill()
                server.join(timeout=5)


if __name__ == '__main__':
    main()

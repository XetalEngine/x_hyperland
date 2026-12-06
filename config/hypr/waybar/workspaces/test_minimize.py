"""Run with xvfb-run -a env GDK_BACKEND=x11 python3 test_minimize.py."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix='waybar-minimize-') as directory:
    binary = Path(directory)/'check'
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gtk+-3.0', 'gtk-layer-shell-0', 'json-glib-1.0'], text=True))
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter', str(root/'test-minimize.c'), '-o', str(binary), *flags, '-lm'], check=True)
    subprocess.run([str(binary), directory], check=True, env=dict(os.environ, NO_AT_BRIDGE='1', G_DEBUG='fatal-warnings', XDG_RUNTIME_DIR=directory, HYPRLAND_INSTANCE_SIGNATURE='test'))
    from PIL import Image
    with Image.open(Path(directory)/'waybar-fireball.png').convert('RGB') as image:
        orange=sum(r>150 and r>g*1.3 and r>b*1.7 for r,g,b in image.getdata())
    assert orange>30, 'The fireball did not paint behind the native app icon'
    if os.environ.get('FUSION_TEST_ARTIFACTS'):
        import shutil
        shutil.copy2(Path(directory)/'waybar-fireball.png', Path(os.environ['FUSION_TEST_ARTIFACTS'])/'waybar-fireball.png')

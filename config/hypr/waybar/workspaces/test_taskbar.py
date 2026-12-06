"""GTK lifecycle tests; run under xvfb-run with GDK_BACKEND=x11."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix='waybar-apps-') as directory:
    binary = Path(directory)/'check'
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'gtk+-3.0', 'gtk-layer-shell-0', 'gio-unix-2.0', 'json-glib-1.0'], text=True))
    subprocess.run(['cc', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter', str(root/'test-taskbar.c'), '-o', str(binary), *flags, '-lm'], check=True)
    subprocess.run([str(binary), directory], check=True, env=dict(os.environ, NO_AT_BRIDGE='1', G_DEBUG='fatal-warnings'))

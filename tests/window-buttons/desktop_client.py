"""A desktop input layer, with the same on-demand keyboard mode as Fusion."""
import json
from pathlib import Path
import sys
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GtkLayerShell', '0.1')
from gi.repository import Gtk, GtkLayerShell

report = Path(sys.argv[1])
window = Gtk.Window(); window.set_title('Focus test desktop')
GtkLayerShell.init_for_window(window)
GtkLayerShell.set_namespace(window, 'xetal-desktop-menu')
GtkLayerShell.set_layer(window, GtkLayerShell.Layer.BOTTOM)
GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.ON_DEMAND)
GtkLayerShell.set_exclusive_zone(window, -1)
for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
    GtkLayerShell.set_anchor(window, edge, True)
keys = 0
def publish():
    temporary=report.with_suffix('.tmp')
    temporary.write_text(json.dumps(dict(keys=keys)));temporary.replace(report)
def pressed(*_):
    global keys
    keys += 1; publish()
window.connect('key-press-event', pressed)
window.show_all(); publish()
Gtk.main()

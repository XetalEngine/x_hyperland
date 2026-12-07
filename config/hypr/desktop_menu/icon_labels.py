"""Display Fusion Files' icon-label preferences on the GTK desktop."""
from dataclasses import dataclass
from functools import lru_cache
import gi
gi.require_version('Pango', '1.0')
from gi.repository import GLib, Pango


@lru_cache(maxsize=16)
def prefix_pattern(count):
    return GLib.Regex.new(r'\A(?:\X){0,' + str(count) + '}', 0, 0)


@dataclass(frozen=True)
class IconLabels:
    shorten_after: int = 36
    max_lines: int = 2
    wrap_width: int = 22
    always_full: bool = False

    @classmethod
    def read(cls, path):
        prefs = GLib.KeyFile()
        try:
            prefs.load_from_file(str(path), GLib.KeyFileFlags.NONE)
        except GLib.Error:
            return cls()
        def number(key, default, low, high):
            try: return max(low, min(high, prefs.get_integer('iconLabels', key)))
            except GLib.Error: return default
        try: full = prefs.get_boolean('iconLabels', 'alwaysFull')
        except GLib.Error: full = False
        return cls(number('shortenAfter', cls.shorten_after, 1, 255),
                   number('maxLines', cls.max_lines, 1, 8),
                   number('wrapWidth', cls.wrap_width, 8, 48), full)

    def text(self, name, layout, width, selected):
        full = selected or self.always_full
        encoded = name.encode('utf-8')
        if not full and len(name) > self.shorten_after:
            _, match = prefix_pattern(self.shorten_after).match(name, 0)
            encoded = encoded[:match.fetch_pos(0).end_pos]
            name = encoded.decode('utf-8')
        layout.set_text(name, -1)
        layout.set_width(max(1, width) * Pango.SCALE)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        lines = layout.get_lines_readonly()
        if not full: lines = lines[:self.max_lines]
        return '\n'.join(encoded[line.start_index:line.start_index+line.length].decode('utf-8')
                         for line in lines)

"""Locate per-user shortcut metadata using the directory entry's own identity."""
from gi.repository import Gio, GLib


def metadata_file(path, directory, suffix='.png'):
    # Keep this identity in sync with shortcutIdentity in Fusion Files.
    attributes = 'unix::device,unix::inode,time::created,time::created-nsec,time::modified,time::modified-nsec'
    try:
        info = Gio.File.new_for_path(str(path)).query_info(attributes, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, None)
    except GLib.Error:
        return None
    stamp = 'time::created' if info.has_attribute('time::created') else 'time::modified'
    device = info.get_attribute_uint32('unix::device')
    inode = info.get_attribute_uint64('unix::inode')
    seconds = info.get_attribute_uint64(stamp)
    nanos = info.get_attribute_uint32(stamp+'-nsec')
    return directory/f'{device}-{inode}-{seconds}-{nanos}{suffix}'

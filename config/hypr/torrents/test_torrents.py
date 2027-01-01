"""Transfer interoperability and UI checks using only generated, local content."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt6.QtWidgets import QApplication, QMessageBox
from engine import Engine, location, lt, sources
from window import TorrentWindow


LOCAL = dict(listen_interfaces='127.0.0.1:0', outgoing_interfaces='127.0.0.1',
             enable_dht=False, enable_lsd=False, enable_upnp=False, enable_natpmp=False)


class TorrentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.data = b'A local transfer from Fusion Torrents.\n' * 6000
        pieces = b''.join(hashlib.sha1(self.data[i:i+16384]).digest() for i in range(0, len(self.data), 16384))
        self.metadata = bytes(lt.bencode({b'info': {b'name': b'Hello Fusion.txt', b'length': len(self.data),
                                                    b'piece length': 16384, b'pieces': pieces}}))
        self.magnet = lt.make_magnet_uri(lt.torrent_info(self.metadata))
        self.file = self.base/'a file #1.torrent'
        self.file.write_bytes(self.metadata)
        self.engines = []
        self.addCleanup(self.close_engines)

    def engine(self, folder):
        engine = Engine(self.base/folder, LOCAL)
        self.engines.append(engine)
        return engine

    def close_engines(self):
        for engine in self.engines:
            engine.close()

    def wait(self, condition, task=lambda: None):
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            for engine in self.engines:
                engine.poll()
            if condition():
                return
            task()
            time.sleep(.09)
        self.fail('The local transfer did not reach its expected state')

    def test_files_urls_and_links(self):
        self.assertEqual(location(self.file.as_uri()), str(self.file))
        self.assertEqual(list(sources(self.file.as_uri())), [('torrent', self.metadata)])
        links = self.base/'test.MAGNET'
        links.write_text('\ufeff'+self.magnet+'\r\n\n'+self.magnet+'\n', encoding='utf-8')
        self.assertEqual(list(sources(str(links))), [('magnet', self.magnet.encode())]*2)
        links.write_text('not a magnet')
        with self.assertRaises(ValueError):
            list(sources(str(links)))

    def test_magnet_metadata_transfer_and_resume_without_source(self):
        seed = self.engine('seed-state')
        origin = self.base/'origin'
        origin.mkdir()
        (origin/'Hello Fusion.txt').write_bytes(self.data)
        seed_item, _ = seed.add(*next(sources(str(self.file))), origin)
        self.wait(lambda: seed_item.handle.status().is_seeding and seed.session.listen_port())
        receiver = self.engine('receive-state')
        target = self.base/'download'
        item, added = receiver.add(*next(sources(self.magnet)), target)
        self.assertTrue(added)
        peer = ('127.0.0.1', seed.session.listen_port())
        self.wait(lambda: item.handle.status().is_seeding, lambda: item.handle.connect_peer(peer))
        self.assertEqual((target/'Hello Fusion.txt').read_bytes(), self.data)
        duplicate, added = receiver.add(*next(sources(str(self.file))), target)
        self.assertIs(duplicate, item)
        self.assertFalse(added)
        receiver.set_paused(item, True)
        self.file.unlink()
        receiver.close()
        self.engines.remove(receiver)
        resumed = self.engine('receive-state')
        restored = resumed.items[item.key]
        self.assertTrue(restored.paused)
        self.assertTrue(restored.handle.status().has_metadata)
        resumed.set_paused(restored, False)
        self.wait(lambda: restored.handle.status().is_seeding)
        resumed.remove(restored)
        self.assertEqual((target/'Hello Fusion.txt').read_bytes(), self.data)
        self.assertFalse(resumed.items)

    def test_incomplete_torrent_reopens_with_its_verified_piece(self):
        receiver = self.engine('partial-state')
        target = self.base/'partial'
        item, _ = receiver.add(*next(sources(str(self.file))), target)
        self.wait(lambda: str(item.handle.status().state) == 'downloading')
        item.handle.add_piece(0, self.data[:16384], 0)
        self.wait(lambda: item.handle.have_piece(0))
        self.file.unlink()
        receiver.close()
        self.engines.remove(receiver)
        resumed = self.engine('partial-state')
        restored = resumed.items[item.key]
        self.wait(lambda: restored.handle.have_piece(0))
        self.assertEqual(restored.folder, target)
        self.assertFalse(restored.paused)
        self.assertFalse(restored.handle.status().is_seeding)

    def test_window_handles_external_batches_duplicates_and_invalid_input(self):
        engine = self.engine('ui-state')
        window = TorrentWindow(engine)
        window.show()
        self.addCleanup(window.close)
        window.offer([str(self.file)])
        window.offer([self.magnet])
        window.dialog.folder.setText(str(self.base/'Downloads'))
        window.dialog.accept()
        self.app.processEvents()
        self.assertIsNotNone(window.dialog)
        window.dialog.accept()
        self.app.processEvents()
        self.assertEqual(window.tree.topLevelItemCount(), 1)
        self.assertIn('Already', window.notice.text())
        window.toggle()
        window.set_filter('Paused')
        self.assertEqual(window.pages.currentWidget(), window.tree)
        window.add(['magnet:?dn=missing-hash'], self.base/'Downloads')
        self.assertTrue(window.notice.isVisible())
        self.assertEqual(len(engine.items), 1)
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Yes):
            window.remove()
        self.assertFalse(engine.items)


if __name__ == '__main__':
    unittest.main()

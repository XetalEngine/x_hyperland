"""Sound previews and UI drafts never overwrite newer choices."""
import copy
import json
import tempfile
import time
import os
from pathlib import Path
import sys
import unittest
import wave
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QEvent
from sounds import custom, model
from sounds.page import SoundsPage

QT=QApplication.instance() or QApplication([])


class SoundPageTests(unittest.TestCase):
    def setUp(self):
        self.data=tempfile.TemporaryDirectory();self.addCleanup(self.data.cleanup)
        self.storage=patch.dict(os.environ,{'XDG_DATA_HOME':self.data.name});self.storage.start();self.addCleanup(self.storage.stop)
        self.load=patch.object(model,'load',return_value=(copy.deepcopy(model.DEFAULTS),'baseline'));self.load.start()
        self.window=SoundsPage();self.window.resize(1080,680);self.window.show();QT.processEvents()
    def tearDown(self):
        self.window.close();self.window.deleteLater();QT.sendPostedEvents(None,QEvent.Type.DeferredDelete);self.load.stop()
    def test_pack_choice_is_a_draft_and_mute_does_not_disable_previews(self):
        self.window.cards['gildedhollow'].click()
        self.assertEqual(self.window.draft['pack'],'gildedhollow');self.assertFalse(self.window.follow.isChecked())
        self.window.enabled.setChecked(False);self.assertTrue(self.window.dirty)
        self.assertTrue(all(button.isEnabled() for button in self.window.preview_buttons.values()))
        self.window.refresh();self.assertFalse(self.window.draft['enabled'])
        self.window.discard.click();self.assertEqual(self.window.draft,model.DEFAULTS);self.assertFalse(self.window.dirty)
    def test_failed_save_keeps_the_draft_and_baseline(self):
        self.window.volume.setValue(19)
        with patch.object(model,'save',side_effect=ValueError('changed in another window')):
            self.window.save()
        self.assertTrue(self.window.dirty);self.assertEqual(self.window.draft['volume'],19)
        self.assertIn('another window',self.window.status.text())
    def test_preview_uses_selected_pack_and_unsaved_volume(self):
        self.window.cards['porcelainink'].click();self.window.volume.setValue(24)
        with patch('sounds.page.QProcess.start') as start:
            self.window.preview('question')
            self.assertEqual(start.call_args.args[1][1:],['question','--preview','--pack','porcelainink','--volume','24'])
            self.assertTrue(self.window.timer.isActive())
            self.window.hide();self.assertFalse(self.window.timer.isActive());self.assertIsNone(self.window.player)

    def test_import_preview_preset_gallery_and_applied_mix(self):
        path=Path(self.data.name)/'my chime.wav'
        with wave.open(str(path),'wb') as wav:
            wav.setparams((1,2,8000,0,'NONE',''))
            wav.writeframes(b'\x00\x30\x00\xd0'*1000)
        with patch('sounds.page.QFileDialog.getOpenFileName',return_value=(str(path),'')):
            self.window.browse_buttons['success'].click()
        ref=self.window.draft['overrides']['success']
        self.assertIn(path.name,self.window.browse_buttons['success'].toolTip())
        self.assertAlmostEqual(self.window.art.seconds('success'),.25,places=3)
        self.assertEqual(len(self.window.art.entry('success')['waveform']),96)
        self.assertFalse(custom.clip(ref['asset']).exists())
        path.unlink()
        with patch('sounds.page.QProcess.start') as start:
            self.window.preview_buttons['success'].click()
            args=start.call_args.args[1]
            self.assertEqual(args[args.index('--clip')+1],ref['asset'])
            self.assertTrue(custom.clip(ref['asset'],args[args.index('--staging')+1]).is_file())
            self.window.stop_preview()
        self.window.volume.setValue(46)
        self.window.events['error'].setChecked(False)
        with patch('sounds.page.QInputDialog.getText',return_value=('My chimes', True)):
            self.window.preset_button.click()
        key=self.window.draft['preset']
        self.assertEqual(self.window.gallery_layout.itemAt(0).widget(),self.window.cards[key])
        self.assertEqual(self.window.gallery_layout.itemAt(1).widget().key,next(iter(model.PACKS)))
        self.assertTrue(custom.clip(ref['asset']).is_file())
        self.window.discard.click()
        self.assertEqual(self.window.draft,model.DEFAULTS)
        self.window.enabled.setChecked(False)
        self.window.dnd.setChecked(False)
        self.window.cards[key].click()
        self.assertFalse(self.window.enabled.isChecked() or self.window.dnd.isChecked())
        self.assertEqual(self.window.volume.value(),46)
        self.assertFalse(self.window.events['error'].isChecked())
        self.assertEqual(self.window.draft['overrides']['success'],ref)
        with patch.object(model,'save',side_effect=lambda value,_:(copy.deepcopy(value),'applied')) as save:
            self.window.apply.click()
            self.assertEqual(save.call_args.args[0]['preset'],key)
        self.assertIsNone(self.window.staging)
        self.assertFalse(self.window.dirty)
        self.window.reset_cues['success'].trigger()
        self.assertNotIn('success',self.window.draft['overrides'])
        self.assertIn('success',self.window.presets[key]['mix']['overrides'])
        with patch.object(model,'load',return_value=(self.window.baseline,'applied')):
            reopened=SoundsPage();self.addCleanup(reopened.deleteLater)
        self.assertTrue(reopened.cards[key].isChecked())
        self.assertEqual(reopened.art.entry('success')['seconds'],.25)

    def test_cancel_or_invalid_file_keeps_the_existing_mix(self):
        before=copy.deepcopy(self.window.draft)
        with patch('sounds.page.QFileDialog.getOpenFileName',return_value=('','')):
            self.window.browse('error')
        self.assertIsNone(self.window.staging)
        with patch('sounds.page.QFileDialog.getOpenFileName',return_value=(self.data.name,'')):
            self.window.browse('error')
        self.assertEqual(self.window.draft,before)
        self.assertFalse(self.window.dirty or self.window.busy)
        self.assertTrue(self.window.isEnabled())
        self.assertIn('file',self.window.status.text())


class SoundMetadataTests(unittest.TestCase):
    def test_pack_selection_uses_catalog_durations_and_waveforms(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'sounds/packs').mkdir(parents=True)
            packs={name:{'events':{event:{'seconds':seconds,'waveform':[.2]*96}
                                  for event,seconds in durations.items()}}
                   for name,durations in {'hp4':{'startup':3.6,'shutdown':1.1},
                                          'raw':{'startup':2.4,'shutdown':.9}}.items()}
            (root/'sounds/packs/catalog.json').write_text(json.dumps({'packs':packs}))
            with patch.object(model,'ROOT',root),patch.object(model,'load',return_value=(dict(copy.deepcopy(model.DEFAULTS),pack='hp4'),None)):
                page=SoundsPage()
                try:
                    page.resize(1000,720);page.show();QT.processEvents()
                    self.assertIn('Startup · 3.6 s',page.now.text())
                    self.assertIn('Shutdown · 1.1 s',page.now.text())
                    self.assertEqual(page.art.seconds(),3.6)
                    self.assertFalse(page.art.grab().isNull())
                    page.pick('raw')
                    self.assertIn('Startup · 2.4 s',page.now.text())
                    self.assertIn('Shutdown · 0.9 s',page.now.text())
                    self.assertTrue(page.dirty);self.assertIsNone(page.player)
                    page.art.catalog={};page.started=time.monotonic();page.tick()
                    self.assertEqual(page.pack_summary(),'Eight sounds per pack')
                finally:
                    page.close();page.deleteLater();QT.sendPostedEvents(None,QEvent.Type.DeferredDelete)


if __name__=='__main__':unittest.main()

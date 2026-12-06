"""Check the single network shortcut in every theme; no host network changes."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from PIL import Image

REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'config/hypr'),str(REPO/'config/hypr/theme')]
import runtime,bar_styles
from quick_panel.network_status import LAN


def luminance(pixel):
    values=[v/255 for v in pixel[:3]]
    values=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values]
    return .2126*values[0]+.7152*values[1]+.0722*values[2]


class NetworkIconTests(unittest.TestCase):
    def test_network_shortcut_is_readable_in_every_theme_at_both_scales(self):
        if not os.environ.get('DISPLAY'):self.skipTest('Run with xvfb-run to render GTK widgets.')
        with tempfile.TemporaryDirectory(prefix='fusion-network-') as temporary:
            work=Path(temporary);report=Path(os.environ.get('HYPERFUSION_NETWORK_REPORT',work/'renders'));report.mkdir(parents=True,exist_ok=True)
            binary=work/'render'
            flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','gtk+-3.0'],text=True))
            subprocess.run(['cc','-Wall','-Wextra','-Werror',str(REPO/'tests/tray-network.c'),'-o',str(binary),*flags],check=True)
            source=(runtime.ROOT/'waybar-dark.css').read_text();records=[]
            for design in runtime.DESIGNS:
                for mode in runtime.MODES:
                    colors=runtime.colors(mode,design)
                    css=runtime.stylesheet(source,mode,design,qt=False)
                    if design!='raw':css+=runtime.designs.waybar_style(colors,design)
                    css+=bar_styles.stylesheet(colors,design)
                    path=work/'style.css';path.write_text(css)
                    for scale in (1,2):
                        with self.subTest(design=design,mode=mode,scale=scale):
                            name=f'{design}-{mode}-{scale}x';out=report/(name+'.png');bg=work/'background.png'
                            result=subprocess.run([str(binary),str(path),LAN,str(out),str(bg)],env={**os.environ,'GDK_SCALE':str(scale)},capture_output=True,text=True,timeout=10)
                            self.assertEqual(result.returncode,0,result.stderr)
                            rendered=Image.open(out).convert('RGBA');background=Image.open(bg).convert('RGBA')
                            base=Image.new('RGBA',rendered.size,colors['Window'])
                            rendered=Image.alpha_composite(base,rendered);background=Image.alpha_composite(base,background)
                            ratios=[]
                            for a,b in zip(rendered.get_flattened_data(),background.get_flattened_data()):
                                one,two=luminance(a),luminance(b);ratios.append((max(one,two)+.05)/(min(one,two)+.05))
                            visible=sum(r>=3 for r in ratios)
                            # GTK's offscreen capture exports logical pixels.
                            self.assertGreaterEqual(visible,18,'Network glyph has too little readable ink')
                            records.append((name,max(ratios),visible))
            (report/'measurements.json').write_text(__import__('json').dumps(records,indent=2)+'\n')


if __name__=='__main__':unittest.main()

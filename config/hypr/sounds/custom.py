"""Local, per-user audio clips and named System Audio presets."""
from array import array
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import wave


def library():
    data = os.environ.get('XDG_DATA_HOME')
    root = Path(data) if data and Path(data).is_absolute() else Path.home()/'.local/share'
    return root/'hyper-fusion/sounds'


def check_id(value, length):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{'+str(length)+'}', value):
        raise ValueError('Invalid custom sound identifier.')
    return value


def references(values, events):
    if not isinstance(values, dict) or set(values)-set(events):
        raise ValueError('Unknown custom sound event.')
    result = {}
    for event, entry in values.items():
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str):
            raise ValueError('Invalid custom sound file.')
        name = entry['name']
        if not name or len(name)>255 or '\x00' in name:
            raise ValueError('Invalid custom sound filename.')
        result[event] = {'asset': check_id(entry.get('asset'),64), 'name': name}
    return result


def clip(digest, stage=None):
    name = check_id(digest,64)+'.wav'
    if stage is not None and (Path(stage)/name).is_file():
        return Path(stage)/name
    return library()/'clips'/name


def describe(digest, stage=None):
    try:
        return json.loads(clip(digest,stage).with_suffix('.json').read_bytes())
    except (OSError, ValueError):
        return {}


def analyze(path):
    with wave.open(str(path),'rb') as wav:
        frames, rate = wav.getnframes(), wav.getframerate()
        if not frames or not rate:
            raise ValueError('The selected file contains no playable audio.')
        peaks = []
        for i in range(96):
            remaining = (i+1)*frames//96 - i*frames//96
            peak = 0
            while remaining:
                size = min(remaining,32768)
                samples = array('h',wav.readframes(size))
                if sys.byteorder == 'big':
                    samples.byteswap()
                if samples:
                    peak = max(peak, max(samples), -min(samples))
                remaining -= size
            peaks.append(round(peak/32768,4))
        return {'seconds': round(frames/rate,4), 'waveform': peaks}


def stage_clip(source, stage):
    source = Path(source).expanduser().absolute()
    if not source.is_file():
        raise ValueError('Choose a local audio file.')
    stage = Path(stage)
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        output = Path(tmp)/'clip.wav'
        args = ['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe',
                '-format_whitelist','wav,mp3,ogg,flac,mov,matroska,webm,aac,aiff,asf,au,caf',
                '-i',str(source),'-map','0:a:0','-vn','-sn','-dn','-map_metadata','-1',
                '-c:a','pcm_s16le','-ar','44100','-ac','2','-f','wav',str(output)]
        proc = subprocess.run(args,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        if proc.returncode:
            raise ValueError('This file could not be decoded as audio.')
        with output.open('rb') as stream:
            digest = hashlib.file_digest(stream,'sha256').hexdigest()
        metadata = analyze(output)
        meta = Path(tmp)/'clip.json'
        meta.write_text(json.dumps(metadata))
        os.replace(meta,stage/(digest+'.json'))
        os.replace(output,stage/(digest+'.wav'))
    return {'asset':digest, 'name':source.name}


def publish(overrides, stage):
    for ref in overrides.values():
        path = clip(ref['asset'],stage)
        dest = clip(ref['asset'])
        if not path.is_file():
            raise ValueError('A custom sound is missing. Browse for the file again.')
        if path == dest:
            continue
        dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        for ext in ('.json','.wav'):
            source, final = path.with_suffix(ext), dest.with_suffix(ext)
            if final.is_file():
                continue
            with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as out:
                tmp = Path(out.name)
                try:
                    with source.open('rb') as src:
                        shutil.copyfileobj(src,out)
                    out.flush()
                    os.fsync(out.fileno())
                    os.replace(tmp,final)
                finally:
                    tmp.unlink(missing_ok=True)


def preset_identity(name):
    name = unicodedata.normalize('NFC',name.strip())
    if not 1<=len(name)<=80 or any(unicodedata.category(c) in ('Cc','Cf') for c in name):
        raise ValueError('Enter a preset name of 1 to 80 characters.')
    return name, hashlib.sha256(name.casefold().encode()).hexdigest()[:32]


def catalog():
    from sounds import model
    result = {}
    for path in sorted((library()/'presets').glob('*.json')):
        try:
            raw = path.read_bytes()
            record = json.loads(raw)
            name, key = preset_identity(record['name'])
            if path.stem!=key or record.get('version')!=1:
                continue
            mix = model.validate(record['mix'])
            result[key] = {'name':name,'mix':mix,'token':hashlib.sha256(raw).hexdigest()}
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            continue
    return dict(sorted(result.items(), key=lambda item: item[1]['name'].casefold()))


@contextmanager
def locked_presets():
    store = library()/'presets'
    store.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (store/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield store


def save_preset(name, mix, expected=None):
    from sounds import model
    name, key = preset_identity(name)
    mix = model.validate(mix)
    fields = {k:mix[k] for k in ('pack','overrides','volume','events')}
    fields['pack'] = model.resolve(fields['pack'])
    with locked_presets() as store:
        path = store/(key+'.json')
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if actual!=expected:
            raise ValueError('This preset changed in another window. Reload the list before saving.')
        record = {'version':1,'name':name,'mix':fields}
        fd, tmp = tempfile.mkstemp(dir=store)
        try:
            with os.fdopen(fd,'w') as out:
                json.dump(record,out,ensure_ascii=False,indent=2)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp,path)
        finally:
            Path(tmp).unlink(missing_ok=True)
    return key

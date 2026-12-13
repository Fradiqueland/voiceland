"""Private reference packs. Read from the user's library, never extract files."""
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import zipfile

import miniaudio
import numpy as np
from . import cloning


CHILD_KEYS=range(60,65)

def category(key):
    if key in CHILD_KEYS:return 'child'
    return 'female' if key%2==0 else 'male'


@dataclass(frozen=True)
class Reference:
    path:Path
    name:str
    file:str
    base:int
    pitch:float
    pace:float
    sha256:str
    fast:bool=False

    def raw(self):
        with zipfile.ZipFile(self.path) as archive:
            part=archive.getinfo(self.file)
            if part.file_size>8*1024**2:raise cloning.SampleError()
            raw=archive.read(part)
        if hashlib.sha256(raw).hexdigest()!=self.sha256:raise cloning.SampleError()
        return raw

    def original(self):
        sound=miniaudio.mp3_read_f32(self.raw())
        if sound.nchannels not in (1,2):raise cloning.SampleError()
        return np.frombuffer(sound.samples,dtype=np.float32).reshape(-1,sound.nchannels),sound.sample_rate

    @lru_cache(maxsize=55)
    def profile(self,root):
        from .engine import decode
        return cloning.profile(root,decode(self.raw()),self.name)


def load(folder):
    result={}
    for parity,code in enumerate(('F','M')):
        extra_count=0
        for suffix in ('','-Extra','-Extra2'):
            path=folder/('Voiceland-'+code+suffix+'.zip')
            start=30+parity+2*extra_count if suffix else 10+parity
            voices=_read(path,start,15-extra_count if suffix else 10,not suffix)
            if suffix:extra_count+=len(voices)
            result.update(voices)
    result.update(_read(folder/'Voiceland-Child.zip',CHILD_KEYS.start,len(CHILD_KEYS),False,step=1))
    return result


def _read(path,start,capacity,base,*,step=2):
    try:
        if not path.is_file() or path.is_symlink():return {}
        with zipfile.ZipFile(path) as archive:
            if archive.getinfo('voices.json').file_size>32768:return {}
            entries=json.loads(archive.read('voices.json'))
            if not isinstance(entries,list) or not 1<=len(entries)<=capacity:return {}
            if base and len(entries)!=10:return {}
            voices={}
            for i,row in enumerate(entries):
                ref=Reference(path,**row)
                if not (isinstance(ref.name,str) and 1<=len(ref.name)<=24 and
                        isinstance(ref.base,int) and 10<=ref.base<30 and
                        isinstance(ref.file,str) and ref.file.lower().endswith('.mp3') and
                        isinstance(ref.sha256,str) and len(ref.sha256)==64 and
                        .65<=ref.pitch<=1.55 and .7<=ref.pace<=1.35 and
                        archive.getinfo(ref.file).file_size<=8*1024**2):
                    raise ValueError()
                voices[start+step*i]=ref
            return voices
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,zipfile.BadZipFile):
        return {}

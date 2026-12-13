"""Local OpenVoice v2 tone conversion. No audio leaves the application."""
import base64
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import tempfile
from uuid import uuid4

import av
import numpy as np
import onnxruntime as ort

RATE=22050
FILES={
    'LICENSE':'bb3541f421e6273d3a3e3dd5bdba2bd3b79a3c2eadca65cde9c62c2467903ac0',
    'tone_extract.onnx':'e91c2cb696e199d2519ed8b62ca6e3c8e42cb99ca13955dd6e188051486e681c',
    'tone_color.onnx':'896195b84b0cb87a828bb8cab06577e9c024356bc9727b1a8f4174154bc0affa'
}
URL='https://huggingface.co/Hinotsuba/OpenVoice-ONNX-v2/resolve/74104c72661cc678d7ef1b743f05321d1756a5b4/'

class SampleError(ValueError):
    pass

def verified(path):
    if not path.is_file():return False
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()==FILES[path.name]

def install(root):
    import subprocess
    folder=root/'openvoice'
    folder.mkdir(parents=True,exist_ok=True)
    for name in FILES:
        dest=folder/name
        if verified(dest):continue
        path=folder/(name+'.'+uuid4().hex+'.partial')
        try:
            subprocess.run(['curl','-fsSL','--retry','2','--max-time','1200',URL+name,'-o',str(path)],
                check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with path.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=FILES[name]:
                    raise OSError('OpenVoice checksum')
            path.replace(dest)
        finally:
            path.unlink(missing_ok=True)

@lru_cache(maxsize=2)
def session(path):
    if not verified(path):raise OSError('OpenVoice model missing or corrupt')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    opts.enable_cpu_mem_arena=False
    return ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider'])

def spectrogram(samples,rate):
    if rate!=RATE:
        resampler=av.AudioResampler(format='flt',layout='mono',rate=RATE)
        frame=av.AudioFrame.from_ndarray(np.ascontiguousarray(samples[None,:],dtype='float32'),format='flt',layout='mono')
        frame.sample_rate=rate
        samples=np.concatenate([f.to_ndarray().ravel() for f in resampler.resample(frame)+resampler.resample(None)])
    padded=np.pad(samples,(384,384),mode='reflect')
    frames=np.lib.stride_tricks.sliding_window_view(padded,1024)[::256]
    fft=np.fft.rfft(frames*np.hanning(1025)[:-1].astype('float32'))
    return np.sqrt(fft.real**2+fft.imag**2+1e-6).astype('float32')[None,:,:]

def embedding(root,spec):
    encoder=session(root/'openvoice'/'tone_extract.onnx')
    vector=encoder.run(None,{'input':spec})[0].reshape(256)
    if not np.isfinite(vector).all():raise SampleError()
    return vector

@dataclass(eq=False)
class Profile:
    name:str
    tone:np.ndarray
    base:int
    key:str
    prompt:bytes|None=None
    fast:bool=False

def profile(root,samples,name,*,keep_prompt=False):
    from faster_whisper.vad import get_speech_timestamps
    if len(samples)<3*16000 or not np.isfinite(samples).all() or np.max(abs(samples))<.005:
        raise SampleError()
    # Discard long pauses. Never mix audio from different input files.
    speech=get_speech_timestamps(samples,min_speech_duration_ms=250,min_silence_duration_ms=400,speech_pad_ms=80)
    if not speech:raise SampleError()
    clean=np.concatenate([samples[s['start']:s['end']] for s in speech])[:30*16000]
    if len(clean)<3*16000:raise SampleError()
    clean=clean*(.9/np.max(abs(clean)))
    # Estimate a compatible source register using voiced frames.
    frames=np.lib.stride_tricks.sliding_window_view(clean,800)[::800]
    frames=frames[np.mean(frames**2,axis=1)>.0005]
    if not len(frames):raise SampleError()
    frames=frames-frames.mean(axis=1,keepdims=True)
    corr=np.fft.irfft(abs(np.fft.rfft(frames,n=1600))**2)
    lag=corr[:,48:240].argmax(axis=1)+48
    voiced=corr[np.arange(len(frames)),lag]>.38*corr[:,0]
    base=int(bool(voiced.any()) and np.median(lag[voiced])>98)
    install(root)
    vectors=[embedding(root,spectrogram(chunk,16000)) for chunk in np.array_split(clean,max(1,len(clean)//(5*16000)))]
    prompt=None
    if keep_prompt:
        # Keep a continuous passage only with the explicit local retention option.
        start=speech[0]['start']
        clip=samples[start:start+160000]
        if len(clip)>=48000:prompt=np.rint(np.clip(clip,-1,1)*32767).astype('<i2').tobytes()
    return Profile(name.strip(),np.mean(vectors,axis=0),base,uuid4().hex,prompt)

def save(folder,voice):
    folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    doc={'name':voice.name,'base':voice.base,'tone':voice.tone.tolist()}
    if voice.prompt:doc['prompt16']=base64.b64encode(voice.prompt).decode('ascii')
    path=folder/(voice.key+'.json')
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=folder,delete=False) as f:
            json.dump(doc,f,allow_nan=False)
        os.replace(f.name,path)
    finally:
        if 'f' in locals():Path(f.name).unlink(missing_ok=True)

def load(folder):
    profiles={}
    for path in sorted(folder.glob('*.json')):
        try:
            if len(path.stem)!=32 or path.stat().st_size>460800 or path.is_symlink():continue
            data=json.loads(path.read_text(encoding='utf-8'))
            tone=np.asarray(data['tone'],dtype='float32')
            if tone.shape!=(256,) or not np.isfinite(tone).all() or abs(tone).max()>100:continue
            if data['base'] not in (0,1) or not isinstance(data['name'],str) or not 1<=len(data['name'])<=32:continue
            prompt=None
            if 'prompt16' in data:
                prompt=base64.b64decode(data['prompt16'],validate=True)
                if not 96000<=len(prompt)<=320000 or len(prompt)%2:continue
            profiles[path.stem]=Profile(data['name'],tone,data['base'],path.stem,prompt)
        except (OSError,ValueError,TypeError,KeyError,OverflowError):
            continue
    return profiles

def convert(root,samples,rate,voice):
    converter=session(root/'openvoice'/'tone_color.onnx')
    source=spectrogram(samples,rate)
    src=embedding(root,source)
    inputs={'audio':source.transpose(0,2,1).copy(),
            'audio_length':np.array([source.shape[1]],dtype='int64'),
            'src_tone':src.reshape(1,256,1),'dest_tone':voice.tone.reshape(1,256,1),
            'tau':np.array([.3],dtype='float32')}
    out=converter.run(None,inputs)[0].reshape(-1)
    if not len(out) or not np.isfinite(out).all() or abs(out).max()<.001:raise SampleError()
    return out*(.9/abs(out).max()),RATE

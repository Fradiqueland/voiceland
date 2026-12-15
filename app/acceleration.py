"""Local high-fidelity inference with independent preference and device checks."""
import atexit
from dataclasses import asdict
import io
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from threading import RLock, Timer
from time import perf_counter
import uuid

import numpy as np
from . import devices, reference_models
from .progress import report

_ROOT=Path(__file__).resolve().parents[1]
_WHEELS={
    'cuda13':('cuda-1.32.0','onnxruntime-gpu[cuda,cudnn]==1.32.0'),
    'cuda12':('cuda-1.26.0','onnxruntime-gpu[cuda,cudnn]==1.26.0'),
    'dml':('directml-1.24.4','onnxruntime-directml==1.24.4'),
}
_LABELS={'cuda13':'CUDA','cuda12':'CUDA','dml':'DirectML','coreml':'Core ML'}
_PYTHON=str(Path(sys.executable).with_name('python.exe')) if os.name=='nt' else sys.executable
_NO_CONSOLE=getattr(subprocess,'CREATE_NO_WINDOW',0)
_lock=RLock()
_data=_device=_worker=None
_state='cpu'
_preference='auto'
_fallback=False
_timings=None
_MODES=('auto','cpu','gpu')


def _runtime():
    if _device.kind=='coreml':
        # macOS binaries already include the Core ML provider.
        import onnxruntime
        return Path(onnxruntime.__file__).resolve().parents[1]
    return _data/'accelerators'/_WHEELS[_device.kind][0]


def _available():
    return (_runtime()/'onnxruntime'/'__init__.py').is_file()


def _install():
    if _device.kind not in _WHEELS:raise OSError('Unsupported runtime')
    # Never overlay onnxruntime-gpu or DirectML onto the CPU environment.
    target=_runtime()
    target.parent.mkdir(parents=True,exist_ok=True)
    uv=Path(os.environ.get('VOICELAND_BOOT_DIR',_ROOT))/('uv.exe' if os.name=='nt' else 'uv')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage=Path(tmp)/'packages'
        subprocess.run([str(uv),'--no-config','--no-cache','pip','install','--only-binary=:all:',
                        '--python',_PYTHON,'--target',str(stage),_WHEELS[_device.kind][1]],
                       creationflags=_NO_CONSOLE,check=True,timeout=2400,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if not (stage/'onnxruntime'/'__init__.py').is_file():raise OSError('Incomplete runtime')
        if not _available():stage.rename(target)


def _identity():
    import onnxruntime
    return dict(device=asdict(_device),runtime=_WHEELS.get(_device.kind,('coreml',))[0],
                cpu=onnxruntime.__version__,cores=os.cpu_count(),schema=1,
                weights=reference_models.FILES['onnx/conditional_decoder.onnx_data'][1])


def _remember(cpu=None,gpu=None):
    if not _device:return
    try:
        path=_data/('gpu-'+uuid.uuid4().hex+'.tmp')
        info=dict(identity=_identity(),state=_state,cpu_seconds=cpu,gpu_seconds=gpu)
        try:
            path.write_text(json.dumps(info,allow_nan=False),encoding='utf-8')
            path.replace(_data/'acceleration.json')
        finally:path.unlink(missing_ok=True)
    except (OSError,ValueError):
        # A read-only installation can still accelerate the current session.
        pass


def configure(data):
    global _data,_device,_state,_preference,_fallback,_timings
    with _lock:
        shutdown()
        _data=Path(data).resolve()
        _state='cpu'
        _device=None
        _fallback=False
        _timings=None
        _preference='auto'
        try:
            saved=(_data/'processing.txt').read_text(encoding='ascii').strip()
            if saved in _MODES:_preference=saved
        except (OSError,UnicodeError):
            pass
        try:
            _device=devices.detect()
            if not _device:return
            if not _available():
                _state='missing'
                return
            _state='pending'
            cached=json.loads((_data/'acceleration.json').read_text(encoding='utf-8'))
            # A failed job disables the GPU for this session only. On the next
            # high-fidelity job after restart, benchmark again before using it.
            if cached.get('identity')==_identity() and cached.get('state') in ('cpu','gpu'):
                _state=cached['state']
        except (OSError,ValueError,TypeError,AttributeError,ImportError):
            pass


def preference():
    return _preference


def device_name():
    return _device.name if _device else ''


def gpu_selectable():
    return _device is not None and _state not in ('missing','failed')


def needs_install():
    return _state=='missing'


def timings():
    return _timings


def set_preference(mode):
    """Keep the benchmark reusable when a manual override is removed."""
    global _preference
    with _lock:
        if mode not in _MODES or (mode=='gpu' and not gpu_selectable()):
            raise ValueError('Unavailable processing mode')
        if mode==_preference:return
        temp=_data/('processing-'+uuid.uuid4().hex+'.tmp')
        try:
            temp.write_text(mode,encoding='ascii')
            temp.replace(_data/'processing.txt')
        finally:temp.unlink(missing_ok=True)
        _preference=mode
        if status()[0]!='gpu':shutdown()


def status():
    if _preference=='cpu':return 'cpu',''
    if not _device:return 'cpu',''
    state=_state
    # A validated device may still have lost the automatic speed comparison.
    if _preference=='gpu' and state=='cpu':state='gpu'
    return state,_LABELS[_device.kind]


def take_fallback():
    global _fallback
    notify=_fallback
    _fallback=False
    return notify


def shutdown():
    global _worker
    with _lock:
        if _worker is None:return
        proc,_worker=_worker,None
        # Closing the input pipe lets the worker release the driver gracefully.
        try:
            proc.stdin.close()
            proc.wait(timeout=2)
        except (OSError,subprocess.TimeoutExpired):
            if proc.poll() is None:proc.kill()
            proc.wait()
        finally:proc.stdout.close()


atexit.register(shutdown)


def _run_gpu(inputs):
    global _worker
    if _worker is None:
        model=_data/'models'/reference_models.PACK/'onnx'/'conditional_decoder.onnx'
        limit=max(768,min(4096,_device.memory*3//8))
        args=[_PYTHON,'-I','-B','-u',str(Path(__file__).with_name('gpu_worker.py')),
              str(_runtime()),str(model),_device.kind,str(_device.index),str(limit)]
        env=os.environ.copy()
        if sys.platform=='linux' and _device.kind.startswith('cuda'):
            dirs={str(f.parent) for f in (_runtime()/'nvidia').rglob('*.so*') if f.is_file()}
            env['LD_LIBRARY_PATH']=os.pathsep.join(sorted(dirs)+[env.get('LD_LIBRARY_PATH','')]).rstrip(':')
        _worker=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL,creationflags=_NO_CONSOLE,env=env)
    proc=_worker
    # Native provider errors, hangs and driver failures stay outside the GUI.
    timeout=Timer(150,proc.kill)
    timeout.daemon=True
    timeout.start()
    try:
        buf=io.BytesIO()
        np.savez(buf,**inputs)
        proc.stdin.write(struct.pack('<I',buf.tell()))
        proc.stdin.write(buf.getbuffer())
        proc.stdin.flush()
        head=proc.stdout.read(4)
        if len(head)!=4:raise RuntimeError('Stopped GPU worker')
        size,=struct.unpack('<I',head)
        if not 0<size<=8*1024**2 or size%4:raise RuntimeError('Invalid GPU response')
        raw=proc.stdout.read(size)
        if len(raw)!=size:raise RuntimeError('Truncated GPU response')
        return np.frombuffer(raw,dtype='<f4')
    finally:timeout.cancel()


def _valid(samples,inputs):
    # The model emits 960 samples per input token excluding the prompt.
    features=inputs.get('speaker_features')
    if features is not None:
        count=inputs['speech_tokens'].shape[1]-features.shape[1]//2
        if abs(samples.size-count*960)>960:return False
    return (samples.ndim==1 and samples.size and np.isfinite(samples).all()
            and .001<float(np.abs(samples).max())<4.)


def _benchmark():
    from . import engine,chatter
    folder=_data/'models'/reference_models.PACK
    reference_models.check(folder.parent)
    sample=engine.decode((_ROOT/'app'/'static'/'conversa.wav').read_bytes())
    # Only use the bundled conversation. No user files or personal prompts.
    audio=chatter._audio(sample[:64000],16000)
    encoder,_=chatter._codec(folder)
    _,prefix,speaker,features=encoder.run(None,{'audio_values':audio[None,:]})
    inputs=dict(speech_tokens=np.concatenate((prefix,prefix[:,:50]),axis=1),
                speaker_embeddings=speaker,speaker_features=features)
    report('gpu_test',1,6)
    # First GPU pass loads weights and compiles any driver-specific kernels.
    if not _valid(_run_gpu(inputs),inputs):raise RuntimeError('GPU warm-up failed')
    report('gpu_test',2,6)
    decoder=chatter._cpu_decoder(folder)
    if not _valid(decoder.run(None,inputs)[0].reshape(-1),inputs):
        raise RuntimeError('CPU warm-up failed')
    report('gpu_test',3,6)
    start=perf_counter()
    expected=decoder.run(None,inputs)[0].reshape(-1)
    cpu=perf_counter()-start
    if not _valid(expected,inputs):raise RuntimeError('CPU benchmark failed')
    report('gpu_test',4,6)
    # The vocoder samples noise. Compare duration and the speech envelope,
    # not exact PCM, across two warm passes. Include the pipe transfer time.
    def envelope(x):
        return np.sqrt(np.square(x[:x.size//480*480].reshape(-1,480)).mean(axis=1))
    base=envelope(expected)
    times=[]
    for step in (5,6):
        start=perf_counter()
        actual=_run_gpu(inputs)
        times.append(perf_counter()-start)
        if not _valid(actual,inputs) or actual.size!=expected.size:
            raise RuntimeError('Changed sample count')
        difference=np.linalg.norm(envelope(actual)-base)/max(1e-6,np.linalg.norm(base))
        if not difference<.35:raise RuntimeError('Inconsistent speech envelope')
        report('gpu_test',step,6)
    return cpu,max(times)


def calibrate(*,force=False):
    global _state,_timings
    with _lock:
        _timings=None
        if force and not _device and _data:
            configure(_data)
            if _state=='missing':return status()
        if not _device or (not force and (_state!='pending' or _preference=='cpu')):return status()
        shutdown()
        try:
            if not _available():
                if not force:return status()
                report('gpu_test')
                _install()
            report('gpu_test',0,6)
            cpu,gpu=_benchmark()
            if not all(math.isfinite(x) and x>0 for x in (cpu,gpu)):raise ValueError('Timing')
            _timings=cpu,gpu
            _state='gpu' if gpu<=.90*cpu else 'cpu'
            if status()[0]=='gpu':
                from . import chatter
                chatter._cpu_decoder.cache_clear()
            _remember(cpu,gpu)
        except Exception:
            _state='failed' if _available() else 'missing'
            _remember()
        if status()[0]!='gpu':shutdown()
        return status()


def decode(inputs,cpu):
    global _state,_fallback
    with _lock:
        if status()[0]=='pending':
            calibrate()
            if _state in ('failed','missing'):_fallback=True
        if status()[0]=='gpu':
            try:
                samples=_run_gpu(inputs)
                if _valid(samples,inputs):return samples
            except Exception:
                pass
            shutdown()
            _state='failed'
            _fallback=True
            _remember()
    # Retry only the failing decoder stage. Never regenerate the text or
    # change the user's voice, quality, timing, language or output format.
    return cpu()

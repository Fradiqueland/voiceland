"""Install the speech, text and voice models in the project directory."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import os, hashlib, subprocess, zipfile, shutil, tarfile, time
from contextlib import contextmanager

BASE = Path(os.environ.get("VOICELAND_MODELS", Path(__file__).resolve().parent / "models"))
VOICES = ["pt_PT-tugão", "en_US-lessac", "es_ES-davefx", "fr_FR-siwis", "it_IT-paola", "de_DE-thorsten","hi_IN-priyamvada","ar_JO-kareem","zh_CN-huayan","bn_BD-google","ru_RU-irina","id_ID-news_tts"]
PAIRS = "en_fr-1_9 en_de-1_3 en_it-1_0 en_pt-1_9 en_es-1_0 fr_en-1_9 de_en-1_3 it_en-1_0 pt_en-1_9 es_en-1_9 ar_en-1_0 en_ar-1_0 bn_en-1_9 en_bn-1_9 en_zh-1_9 zh_en-1_9 hi_en-1_1 en_hi-1_1 id_en-1_9 en_id-1_9 ru_en-1_9 en_ru-1_9".split()

@contextmanager
def installation_lock(folder):
    """Use a kernel-owned lock so a crash cannot leave a stale busy flag."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder/'.voiceland-install.lock').open('a+b') as handle:
        if os.name == 'nt':
            import msvcrt
            def acquire():
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            def acquire():
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for wait in range(3600):
            try:
                acquire()
                break
            except (BlockingIOError, PermissionError):
                if not wait:
                    print("Another installation is running. Waiting / A aguardar outra instalação…", flush=True)
                time.sleep(1)
        else:
            raise TimeoutError('Another Voiceland installation is still running.')
        yield

def fetch(url, dest):
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.{os.getpid()}.partial")
    try:
        subprocess.run(["curl","-fsSL","--retry","2","--max-time","1800",url,"-o",str(tmp)],check=True)
        for attempt in range(11):
            try:
                tmp.replace(dest)
                break
            except PermissionError:
                if attempt==10:
                    raise
                time.sleep(.5)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except PermissionError:
                pass
    print("OK",dest.name,flush=True)
    return dest

def pair(name):
    folder = BASE / name.split("-")[0]
    if (folder/"model/model.bin").exists() and any((folder/"model").glob("shared_vocabulary.*")) and any((folder/f).exists() for f in ("sentencepiece.model","bpe.model")) and not (BASE/(name+".zip")).exists():
        return
    archive = fetch(f"https://argos-net.com/v1/translate-{name}.argosmodel", BASE / (name+".zip"))
    with zipfile.ZipFile(archive) as z:
        for entry in z.namelist():
            parts = entry.split("/",1)
            if len(parts)<2 or entry.endswith("/"):
                continue
            path = parts[1]
            if path in ("sentencepiece.model","bpe.model","metadata.json","README.md","LICENSE") or path.startswith("model/"):
                target = folder / path
                if folder not in target.resolve().parents:
                    raise ValueError(path)
                target.parent.mkdir(parents=True,exist_ok=True)
                tmp = target.with_name(target.name+f".{os.getpid()}.partial")
                with z.open(entry) as src, tmp.open("wb") as out:
                    shutil.copyfileobj(src,out)
                tmp.replace(target)
    archive.unlink()

MORE = {"pt2":"Phoonnx/pipertts_pt-PT_dii/resolve/main/dii_pt-PT",
        "en2":"en_US-ryan-medium", "it2":"it_IT-riccardo-x_low",
        "de2":"de_DE-kerstin-medium", "fr2":"fr_FR-tom-medium", "es2":"es_ES-sharvard-medium",
        "hi2":"hi_IN-rohan-medium","ar2":"ar_JO-clartts-medium","ru2":"ru_RU-dmitri-medium"}

def extra(code):
    path = MORE[code]
    if "/" not in path:
        locale, name, quality = path.split("-")
        path = f"rhasspy/piper-voices/resolve/main/{code[:2]}/{locale}/{name}/{quality}/{path}"
    for ext in (".onnx",".onnx.json"):
        fetch("https://huggingface.co/"+path+ext, BASE/"voices"/(code+ext))

def diarization(_):
    base = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
    archive = fetch(base+"speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2", BASE/"segment.tar.bz2")
    dest = BASE/"segment.onnx"
    expected = "220ad67ca923bef2fa91f2390c786097bf305bceb5e261d4af67b38e938e1079"
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest() != expected:
        # Never truncate a model that a running copy could be loading.
        tmp = BASE/f"segment.{os.getpid()}.partial"
        with tarfile.open(archive) as tar:
            with tar.extractfile("sherpa-onnx-pyannote-segmentation-3-0/model.onnx") as src, tmp.open("wb") as out:
                shutil.copyfileobj(src,out)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Modelo de segmentação inválido")
        tmp.replace(dest)
    fetch(base+"speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx", BASE/"embedding.onnx")

def voice(id):
    locale, person = id.split("-")
    code = id[:2]
    base = f"https://huggingface.co/rhasspy/piper-voices/resolve/main/{code}/{locale}/{quote(person)}/medium/"
    for ext in (".onnx",".onnx.json"):
        fetch(base+quote(id)+"-medium"+ext, BASE/"voices"/(code+ext))

def whisper(file):
    fetch("https://huggingface.co/Systran/faster-whisper-small/resolve/main/"+file, BASE/"whisper"/file)

def install_natural():
    import tempfile
    pack='kokoro-int8-multi-lang-v1_0'
    files=['model.int8.onnx','voices.bin','tokens.txt','LICENSE','README.md']
    folder=BASE/pack
    if all((folder/name).is_file() for name in files):return
    archive=fetch('https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/'+pack+'.tar.bz2',BASE/(pack+'.tar.bz2'))
    expected='72c347230107ef8a31098ec4d468a605244beef5f1ed00db97efa13518800653'
    with archive.open('rb') as f:
        valid=hashlib.file_digest(f,'sha256').hexdigest()==expected
    if not valid:
        archive.unlink()
        raise ValueError('Kokoro SHA-256')
    with tempfile.TemporaryDirectory(dir=BASE) as td:
        with tarfile.open(archive,mode='r|bz2') as ar:
            for item in ar:
                if item.name in [pack+'/'+s for s in files] and item.isfile():
                    with ar.extractfile(item) as src,(Path(td)/Path(item.name).name).open('xb') as f:
                        shutil.copyfileobj(src,f)
        folder.mkdir(exist_ok=True)
        for name in files:(Path(td)/name).replace(folder/name)
    archive.unlink()

def install():
    with installation_lock(BASE), ThreadPoolExecutor(5) as pool:
        jobs = [pool.submit(fn,i) for fn, items in [(whisper,["model.bin","config.json","vocabulary.txt","tokenizer.json"]),(pair,PAIRS),(voice,VOICES),(extra,MORE),(diarization,[0])] for i in items]
        try:install_natural()
        except (OSError,ValueError,tarfile.TarError,subprocess.CalledProcessError) as err:
            print('Kokoro unavailable. Piper is available. Retry with Update.',type(err).__name__,flush=True)
        for j in jobs:
            j.result()

if __name__ == "__main__":
    install()

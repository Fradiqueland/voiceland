"""Pinned local speech model for synthesis from audio prompts."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import hashlib
from pathlib import Path
import subprocess
from uuid import uuid4

PACK = 'chatterbox-multilingual-q4'
URL = 'https://huggingface.co/onnx-community/chatterbox-multilingual-ONNX/resolve/452d3f434aa592098f1eedac9099f33642ab2da5/'
FILES = {
    'Cangjie5_TC.json': (1920163, '7073fd9de919443ae88e0bd2449917a65fe54898a4413ed1edcc4b67f28bce8c'),
    'onnx/conditional_decoder.onnx': (6350448, '1656d0d31332bae1854839959a3139300ebb67c178651dfa3f8c5fbfa5351351'),
    'onnx/conditional_decoder.onnx_data': (533970816, '51d58345a272747665ec9d5bb61e01835258a940e321a288582ac4c18cf01b5a'),
    'onnx/embed_tokens.onnx': (13286, 'f785819ca4f6271262d5bb8971d62796c3a909e3b031982c113dbe83a4c3b854'),
    'onnx/embed_tokens.onnx_data': (68390912, '2a15f7dd73b2ee47f6edf87740324011594b5a528ed6471ae55e327ed6cad68c'),
    'onnx/language_model_q4.onnx': (227911, '7f8cdca83b2493536cbf3acf421199808a3d68736f55f4eabd20ef8a99da4313'),
    'onnx/language_model_q4.onnx_data': (353621248, 'e79ab8784122a501718868b9631ff46e151c552d9b24e50f25d721f375e3526c'),
    'onnx/speech_encoder.onnx': (1184608, '8f1c8a0f89b77bf9cd5dd8f2e034eb2c79dc00fe70d41196b28c257643b00ccb'),
    'onnx/speech_encoder.onnx_data': (591274880, '92f8f290fc9720e169bc2412c507209e20b03f6564bc3243739e25c56f7dfb8f'),
    'tokenizer.json': (71798, '29d48c4a178f6af3ad5130097c34744639e9294847b38a7b912c8c68027cb819'),
}

@lru_cache(maxsize=64)
def _digest(path,mtime_ns,size,inode):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def verified(folder,relative):
    size,checksum=FILES[relative]
    path=folder/relative
    try:
        info=path.stat()
        return info.st_size==size and _digest(path,info.st_mtime_ns,size,info.st_ino)==checksum
    except OSError:
        return False

def present(root):
    folder=root/PACK
    try:
        return all((folder/name).stat().st_size==size for name,(size,_) in FILES.items())
    except OSError:
        return False

def check(root):
    if not all(verified(root/PACK,k) for k in FILES):
        raise OSError('Incomplete or damaged Chatterbox model')

def install(root):
    folder=root/PACK
    def fetch(relative):
        if verified(folder,relative):return
        dest=folder/relative
        dest.parent.mkdir(parents=True,exist_ok=True)
        tmp=dest.with_name(dest.name+'.'+uuid4().hex+'.part')
        try:
            subprocess.run(['curl','-q','-fsSL','--proto','=https','--retry','2',
                            '--connect-timeout','20','--max-time','1800',
                            URL+relative,'-o',str(tmp)],check=True,
                           creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            with tmp.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=FILES[relative][1]:
                    raise OSError('Chatterbox checksum failed for '+relative)
            tmp.replace(dest)
            print('Chatterbox',relative,flush=True)
        finally:
            tmp.unlink(missing_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(fetch,FILES))
    check(root)

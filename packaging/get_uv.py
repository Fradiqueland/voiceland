from pathlib import Path
import zipfile, hashlib, subprocess, json, concurrent.futures
ROOT = Path('/tmp/voibuild')
def download(url):
    return subprocess.check_output(['curl','-fsSL','--retry','3',url])
data=json.loads(download('https://pypi.org/pypi/uv/0.13.9/json'))
def fetch(key):
    item=next(it for it in data['urls'] if key in it['filename'])
    path=ROOT/item['filename']
    if not path.exists():
        path.write_bytes(download(item['url']))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==item['digests']['sha256']
    with zipfile.ZipFile(path) as z:
        print(path,[n for n in z.namelist() if 'LICENSE' in n or 'scripts/' in n],flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    list(pool.map(fetch,['macosx_10_12_x86_64','macosx_11_0_arm64','win_amd64','manylinux_2_17_x86_64']))

"""Install the common desktop application alongside its running version."""
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import ssl
import stat
import tempfile
from urllib.request import build_opener, HTTPRedirectHandler, HTTPSHandler
import zipfile

from .progress import report

ORIGIN = 'https://raw.githubusercontent.com/Fradiqueland/voiceland/'
FEED = ORIGIN + 'refs/heads/latest/Voiceland-Update.json'
MAX_BYTES = 32 * 1024**2
RESERVED = ({'com'+str(i) for i in range(10)} | {'lpt'+str(i) for i in range(10)}
            | {'con','prn','aux','nul'})
REQUIRED = {'start.py', 'setup_models.py', 'requirements.txt', 'app/desktop.py',
            'app/engine.py', 'app/releases.py', 'app/static/logo.svg'}

class _Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def _get(url, timeout):
    context = ssl.create_default_context()
    try:
        import certifi
        context.load_verify_locations(certifi.where())
    except ImportError:
        pass
    return build_opener(_Direct(), HTTPSHandler(context=context)).open(url, timeout=timeout)

def number(version):
    if not isinstance(version, str) or not re.fullmatch(r'[0-9]{1,6}(?:\.[0-9]{1,6}){2}', version):
        raise ValueError('Invalid stable version')
    return tuple(map(int, version.split('.')))

@dataclass(frozen=True)
class Release:
    version: str
    commit: str
    sha256: str
    size: int

    def __post_init__(self):
        number(self.version)
        if not re.fullmatch('[a-f0-9]{40}', self.commit) or not re.fullmatch('[a-f0-9]{64}', self.sha256):
            raise ValueError('Invalid release identity')
        if type(self.size) is not int or not 0 < self.size <= MAX_BYTES:
            raise ValueError('Invalid release size')

def probe(current):
    with _get(FEED, 10) as response:
        raw = response.read(4097)
    if len(raw) > 4096:
        raise ValueError('Oversized update manifest')
    manifest = json.loads(raw)
    if manifest.pop('format') != 1:
        return None
    release = Release(**manifest)
    return release if number(release.version) > number(current) else None

def download(release):
    # The feed cannot select an external host, arbitrary filename or moving ref.
    url = ORIGIN + release.commit + '/Voiceland-Update.zip'
    data = bytearray()
    with _get(url, 30) as response:
        while chunk := response.read(64 * 1024):
            data.extend(chunk)
            if len(data) > release.size:
                raise ValueError('Oversized application update')
            report('app_updating', len(data) * 80 // release.size, 100)
    if len(data) != release.size or hashlib.sha256(data).hexdigest() != release.sha256:
        raise ValueError('Invalid application checksum')
    return data

def unpack(data, target, version):
    seen = set()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = archive.infolist()
        if len(files) > 1500 or sum(f.file_size for f in files) > MAX_BYTES * 3:
            raise ValueError('Update too large')
        for f in files:
            name = f.filename
            parts = name.split('/')
            if (not (name in REQUIRED or name == 'README.md' or name.startswith('app/'))
                    or name.lower() in seen or f.orig_filename != name
                    or any(not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_. -]*', p)
                           or p.endswith(('.', ' ')) or p.split('.')[0].lower() in RESERVED
                           for p in parts)
                    or stat.S_IFMT(f.external_attr >> 16) not in (0, stat.S_IFREG)):
                raise ValueError('Invalid application path')
            seen.add(name.lower())
            dest = target.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            content = archive.read(f)
            if name.endswith('.py'):
                compile(content, name, 'exec')
            with dest.open('xb') as output:
                output.write(content)
    if not all((target / name).is_file() for name in REQUIRED):
        raise ValueError('Incomplete application')
    if not re.search(r"^VERSION='"+re.escape(version)+r"'$", (target/'start.py').read_text('utf-8'), re.M):
        raise ValueError('Unexpected application version')

def install(data, current, release, validate):
    from setup_models import installation_lock
    if number(release.version) <= number(current):
        raise ValueError('Already installed')
    report('app_updating', 0, 100)
    package = download(release)
    with installation_lock(data):
        root = data / 'releases'
        root.mkdir(exist_ok=True)
        pointer = root / 'current'
        if pointer.exists():
            previous = pointer.read_text('ascii').strip()
            if (re.fullmatch(r'[0-9]+(?:\.[0-9]+){2}-[a-z0-9_]{8,32}',previous)
                    and (root/previous/'start.py').is_file() and (root/previous/'active').is_file()
                    and number(previous.split('-',1)[0]) >= number(release.version)):
                return
        target = Path(tempfile.mkdtemp(prefix=release.version+'-', dir=root))
        pending = root / (target.name+'.tmp')
        try:
            unpack(package, target, release.version)
            report('app_updating', 85, 100)
            validate(target)
            report('app_updating', 98, 100)
            pending.write_text(target.name, encoding='ascii')
            pending.replace(pointer)
        except Exception:
            pending.unlink(missing_ok=True)
            shutil.rmtree(target, ignore_errors=True)
            raise
    report('app_updating', 100, 100)

import os, shutil, plistlib, subprocess, zipfile, tarfile, hashlib
from pathlib import Path

src=Path(__file__).resolve().parents[1]
stage=Path(os.environ.get('VOICELAND_STAGE','/tmp/voibuild')).resolve()
out=Path(os.environ.get('VOICELAND_OUT',src.parent/'Voiceland')).resolve()
out.mkdir(exist_ok=True)
pkg=src/'packaging'
os.chdir(stage)
os.environ['NSISDIR']=str(stage/'nsis/usr/share/nsis')
nsis=str(stage/'nsis/usr/bin/makensis')

def cp(source,dest,mode=0o644):
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,dest)
    dest.chmod(mode)

def common(root):
    root.mkdir(exist_ok=True,parents=True)
    for name in ['README.md','start.py','setup_models.py','requirements.txt']:
        cp(src/name,root/name)
    for item in (src/'app').rglob('*'):
        if item.is_file() and '__pycache__' not in item.parts:
            cp(item,root/item.relative_to(src))

def populate(root,key):
    common(root)
    name='uv.exe' if key=='win_amd64' else 'uv'
    with zipfile.ZipFile(next(stage.glob('uv-0.13.9-*'+key+'*.whl'))) as wheel:
        for path in wheel.namelist():
            if path.endswith('/scripts/'+name):
                (root/name).write_bytes(wheel.read(path))
                (root/name).chmod(0o755)
            if '/licenses/' in path:
                (root/('uv-'+Path(path).name)).write_bytes(wheel.read(path))
    if name=='uv':
        cp(pkg/'Voiceland.sh',root/'Voiceland.sh',0o755)
        cp(pkg/'Update.command',root/'Update.command',0o755)
    else:
        for file in ['Voiceland.cmd','Update.cmd']:
            (root/file).write_bytes((pkg/file).read_text().replace('\n','\r\n').encode())
    assert (root/name).is_file()

def zipped(root,fname,prefix):
    with zipfile.ZipFile(out/fname,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(root.rglob('*')):
            if f.is_file():z.write(f,Path(prefix)/f.relative_to(root))
    with zipfile.ZipFile(out/fname) as z:assert not z.testzip()

common(stage/'update')
zipped(stage/'update','Voiceland-Update.zip','')
populate(stage/'win','win_amd64')
from PySide6.QtGui import QGuiApplication,QIcon
app=QGuiApplication([])
assert QIcon(str(src/'app/static/logo.svg')).pixmap(64,64).save('Voiceland.ico','ICO')
for n in ('launcher','setup'):
    cp(pkg/(n+'.nsi'),stage/(n+'.nsi'))
    subprocess.run([nsis,'-V2',n+'.nsi'],check=True)
cp(stage/'Voiceland-Windows-x64-Setup.exe',out/'Voiceland-Windows-x64-Setup.exe')
zipped(stage/'win','Voiceland-Windows-x64-Portable.zip','Voiceland')
populate(stage/'linux','manylinux_2_17_x86_64')
with tarfile.open(out/'Voiceland-Linux-x86_64.tar.gz','w:gz') as tar:tar.add(stage/'linux','Voiceland')
for key,arch in [('macosx_11_0_arm64','Apple-Silicon'),('macosx_10_12_x86_64','Intel')]:
    folder=stage/arch/'Voiceland.app'
    root=folder/'Contents'
    populate(root/'Resources',key)
    cp(pkg/'Voiceland.command',root/'Resources'/'Voiceland.command',0o755)
    cp(pkg/'mac.sh',root/'MacOS'/'Voiceland',0o755)
    (root/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleName='Voiceland',CFBundleDisplayName='Voiceland',CFBundleIdentifier='net.antoniofradique.voiceland',CFBundlePackageType='APPL',CFBundleExecutable='Voiceland',CFBundleVersion='1.2.23',CFBundleShortVersionString='1.2.23',LSMinimumSystemVersion='14.0',NSMicrophoneUsageDescription='Record audio locally for translation.')))
    zipped(folder,'Voiceland-macOS-'+arch+'.zip','Voiceland.app')
    with zipfile.ZipFile(out/('Voiceland-macOS-'+arch+'.zip')) as z:
        for p in ('MacOS/Voiceland','Resources/Voiceland.command','Resources/Voiceland.sh','Resources/uv'):
            assert (z.getinfo('Voiceland.app/Contents/'+p).external_attr>>16) & 0o111

from universal import build_universal
build_universal(stage,out)

with zipfile.ZipFile(out/'Voiceland-source.zip','w',zipfile.ZIP_DEFLATED) as z:
    for item in ['README.md','app','requirements.txt','start.py','setup_models.py','test_voiceland.py','packaging']:
        p=src/item
        for f in ([p] if p.is_file() else p.rglob('*')):
            if f.is_file() and '__pycache__' not in f.parts:z.write(f,Path('Voiceland')/f.relative_to(src))
(out/'SHA256SUMS.txt').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.name+'\n' for f in sorted(out.iterdir()) if f.suffix in ('.gz','.exe','.zip')))

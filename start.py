"""Private, per-installation runtime for the native application."""
from pathlib import Path
import hashlib
from importlib.metadata import distributions
import os
import re
import site
import subprocess
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('VOICELAND_HOME') or
          (Path(os.environ['LOCALAPPDATA'])/'Voiceland'/'Data' if (ROOT/'installed.flag').is_file() else ROOT/'Data'))
os.environ['UV_CACHE_DIR']=str(DATA/'cache'/'uv')
os.environ['UV_PYTHON_INSTALL_DIR']=str(DATA/'Runtime')
RUNTIME=str(Path(sys.executable).with_name('python.exe')) if os.name=='nt' else sys.executable
NO_CONSOLE=getattr(subprocess,'CREATE_NO_WINDOW',0)
if sys.stderr is None:
    sys.stderr=open(os.devnull,'w')
if sys.stdout is None:
    sys.stdout=sys.stderr
BOOT=globals().get('_launcher',ROOT)
os.environ['VOICELAND_BOOT_DIR']=str(BOOT)
UV=BOOT/('uv.exe' if os.name=='nt' else 'uv')
LOCK=DATA/'dependencies.txt'
MARK=DATA/'ready'
VERSION='1.2.23'
ACTIVE=DATA/'active' if ROOT==BOOT else ROOT/'active'
os.environ['VOICELAND_MODELS']=str(DATA/'models')
os.environ['HF_HOME']=str(DATA/'cache'/'huggingface')
os.environ['HF_HUB_OFFLINE']='1'
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['PYTHONUTF8']='1'
os.environ['OMP_NUM_THREADS']='3'

def normalized(name):
    return re.sub('[-_.]+','-',name.lower())

def installed(folder):
    return {normalized(d.name):d.version for d in distributions(path=[str(folder)]) if d.name}

def inform(current,desired):
    missing=[]
    changes=[]
    for name,new in desired.items():
        old=current.get(name)
        if old is None:
            missing.append(name)
        elif old!=new:
            changes.append(f'  {name}    {old}  ->  {new}')
    if changes:
        message='Voiceland will update these private dependencies / A Voiceland vai atualizar estas dependências privadas:\n'+'\n'.join(changes)
        print(message,flush=True)
        (DATA/'updates.txt').write_text(message,encoding='utf-8')
        time.sleep(3)
    if missing:
        print('Installing / A instalar:',', '.join(missing),flush=True)
    if not (changes or missing):print('Dependencies up to date / Dependências atualizadas.',flush=True)
    return bool(changes or missing)

def packages():
    return DATA/ACTIVE.read_text(encoding='ascii').strip() if ACTIVE.exists() else DATA/'Packages'

def resolve(timeout=120,root=ROOT):
    raw = subprocess.check_output(
        [str(UV),'--no-config','pip','compile','--python',RUNTIME,
         '--only-binary=:all:','--no-header','--no-annotate','--upgrade',str(root/'requirements.txt')],
        creationflags=NO_CONSOLE, text=True, timeout=timeout, stderr=subprocess.PIPE,
        env={**os.environ,'UV_HTTP_RETRIES':'1','UV_HTTP_TIMEOUT':'10'})
    desired = dict(line.strip().split('==',1) for line in raw.splitlines() if '==' in line)
    if 'pyside6-essentials' not in desired:
        raise RuntimeError('No Qt runtime resolved.')
    return raw, desired

def prepare_packages(raw,desired):
    # Keep the running application's files intact until the next launch.
    target=DATA/('packages-'+hashlib.sha256(raw.encode()).hexdigest()[:12])
    LOCK.write_text(raw,encoding='utf-8')
    subprocess.run([str(UV),'--no-config','pip','install','--python',RUNTIME,
                    '--only-binary=:all:','--link-mode','copy','--target',str(target),
                    '-r',str(LOCK)],creationflags=NO_CONSOLE,check=True)
    if desired.items() - installed(target).items():
        raise RuntimeError('Incomplete installation')
    return target

def smoke_test(root,base):
    subprocess.run([RUNTIME,'-I','-B','-c',
                    'import site,sys; site.addsitedir(sys.argv[1]); sys.path.insert(0,sys.argv[2]); '
                    'from app import desktop, releases; import start, setup_models',
                    str(base),str(root)],cwd=root,creationflags=NO_CONSOLE,check=True,timeout=120)

def activate(raw,desired):
    target=prepare_packages(raw,desired)
    smoke_test(ROOT,target)
    temp=ACTIVE.with_suffix('.tmp')
    temp.write_text(target.name,encoding='ascii')
    temp.replace(ACTIVE)

def probe_application():
    from app import releases
    return releases.probe(VERSION)

def validate_application(root):
    base=packages()
    if (root/'requirements.txt').read_bytes()!=(ROOT/'requirements.txt').read_bytes():
        raw,desired=resolve(root=root)
        if desired.items()-installed(base).items():
            base=prepare_packages(raw,desired)
    smoke_test(root,base)
    (root/'active').write_text(base.name,encoding='ascii')

def apply_application(release):
    from app import releases
    releases.install(DATA,VERSION,release,validate_application)

def restart():
    subprocess.Popen([sys.executable,'-E','-s','-B','-X','utf8',str(BOOT/'start.py')],
                     cwd=BOOT,creationflags=NO_CONSOLE,
                     env={**os.environ,'VOICELAND_HOME':str(DATA)})

def selected_start():
    # Keep the original launcher (including macOS bundle and portable Data).
    if ROOT!=BOOT:return None
    folder=DATA/'releases'
    try:
        name=(folder/'current').read_text('ascii').strip()
        match=re.fullmatch(r'([0-9]{1,6}(?:\.[0-9]{1,6}){2})-[a-z0-9_]{8,32}',name)
        if match and tuple(map(int,match[1].split('.')))>tuple(map(int,VERSION.split('.'))):
            target=folder/name
            if (target/'active').is_file() and (target/'start.py').is_file():
                return target/'start.py'
    except (OSError,ValueError):
        pass
    return None

def launch():
    entry=selected_start()
    if entry is None:return main()
    import runpy
    os.environ['VOICELAND_HOME']=str(DATA)
    sys.path.insert(0,str(entry.parent))
    runpy.run_path(str(entry),run_name='__main__',init_globals={'_launcher':BOOT})

def probe_updates():
    """Resolve without writing packages or changing the active installation."""
    from packaging.version import Version
    base=packages()
    current=installed(base)
    raw,desired=resolve(timeout=45)
    changes=[]
    for name,new in desired.items():
        old=current.get(name)
        if old is not None and Version(new)<Version(old):
            return None
        if old is None or Version(new)>Version(old):
            changes.append(f"{name}   {old or '—'} → {new}")
    return (base,raw,desired,changes) if changes else None

def apply_updates(plan):
    """Only invoked after the user clicks Update."""
    from setup_models import installation_lock
    base,raw,desired,changes=plan
    with installation_lock(DATA):
        if packages()!=base:
            if not desired.items()-installed(packages()).items():
                return
            raise RuntimeError('The active installation has changed. Reopen Voiceland.')
        activate(raw,desired)
        (DATA/'updates.txt').write_text('\n'.join(changes),encoding='utf-8')

def check():
    print('Checking compatible updates / A procurar atualizações compatíveis…',flush=True)
    raw,desired=resolve()
    if inform(installed(packages()),desired):
        activate(raw,desired)
    print('Local models / Modelos locais (~4.2 GB)…',flush=True)
    import setup_models
    setup_models.install()
    site.addsitedir(str(packages()))
    from app import cloning
    try:cloning.install(DATA/'models')
    except (OSError,subprocess.CalledProcessError) as err:
        print('OpenVoice unavailable. Retry with Update.',type(err).__name__,flush=True)
    from app import reference_models
    print('Chatterbox Multilingual · 1.56 GB',flush=True)
    try:reference_models.install(DATA/'models')
    except (OSError,subprocess.CalledProcessError) as err:
        print('Chatterbox unavailable. Retry with Update.',type(err).__name__,flush=True)
    if reference_models.present(DATA/'models'):
        from app import acceleration
        acceleration.configure(DATA)
        state,backend=acceleration.status()
        if state in ('pending','missing'):
            if state=='missing':
                print('Installing private GPU runtime / A instalar suporte para a placa gráfica:',
                      backend,'(CUDA: ~1.3 GB download)' if backend=='CUDA' else '',flush=True)
            print('Testing local speech speed / A comparar a velocidade da placa gráfica e do processador…',flush=True)
            state,backend=acceleration.calibrate(force=True)
            acceleration.shutdown()
        print('Voiceland · High fidelity / Alta fidelidade:',backend if state=='gpu' else 'CPU',flush=True)
    MARK.write_text(VERSION)
    print('Ready / Instalação concluída.',flush=True)

def needs_setup():
    return ('--install' in sys.argv or not MARK.exists() or not packages().is_dir())

def main():
    DATA.mkdir(parents=True,exist_ok=True)
    os.chdir(DATA)
    if needs_setup():
        from setup_models import installation_lock
        with installation_lock(DATA):
            if needs_setup():
                check()
    if '--install' in sys.argv:return
    site.addsitedir(str(packages()))
    from app.desktop import create
    app,window=create(DATA,updater=None if '--test' in sys.argv else sys.modules[__name__])
    if '--test' in sys.argv:
        app.processEvents()
        print('Voiceland desktop OK',window.lang,window.size())
        window.close()
        return
    code=app.exec()
    if window.restart_requested:restart()
    sys.exit(code)

if __name__=='__main__':
    try:launch()
    except Exception:
        traceback.print_exc()
        if os.name=='nt' and Path(sys.executable).name.lower()=='pythonw.exe':
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,'Voiceland could not start. Run Update.cmd. / Não foi possível iniciar. Executa Update.cmd.', 'Voiceland',16)
        print('Installation or launch failed. Check your connection and free space, then retry.\nFalha na instalação ou no arranque. Verifica a ligação e o espaço livre e tenta novamente.',flush=True)
        sys.exit(1)

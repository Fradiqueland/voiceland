"""Private voice library, plus bounded cleanup of the two work folders."""
from pathlib import Path
import os
import stat

from PySide6.QtCore import QFile
from . import cloning
from .languages import MEDIA_FOLDERS

CLONES={'en':'Cloned voices','pt':'Vozes clonadas','pt-BR':'Vozes clonadas',
        'es':'Voces clonadas','fr':'Voix clonées','hi':'क्लोन की गई आवाज़ें',
        'ar':'الأصوات المستنسخة','zh':'克隆声音','bn':'ক্লোন করা কণ্ঠ',
        'ru':'Клонированные голоса','id':'Suara kloning','de':'Geklonte Stimmen',
        'it':'Voci clonate'}
WORK_TYPES=set('.mp3 .wav .mp4 .m4a .ogg .flac .webm .txt .srt .md .pdf .csv .html'.split())

def safe(path,kind):
    info=path.lstat()
    return kind(info.st_mode) and not getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT

def profile_folder(uploads):
    lang=next((k for k,pair in MEDIA_FOLDERS.items() if pair[0]==uploads.name),'en')
    return uploads.parent/CLONES[lang]

def profiles(legacy,folder):
    """Retain the original for backwards compatibility. Never overwrite another profile."""
    older=cloning.load(legacy)
    try:
        folder.mkdir(parents=True,mode=0o700,exist_ok=True)
        if not safe(folder,stat.S_ISDIR):return older
        for key in older:
            dest=folder/(key+'.json')
            if dest.exists():continue
            src=legacy/dest.name
            try:
                payload=src.read_bytes()
                with dest.open('xb') as f:f.write(payload)
            except OSError:continue
    except OSError:return older
    return older|cloning.load(folder)

def fingerprint(p):
    info=p.lstat()
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)

class WorkFiles:
    def __init__(self,data,uploads,generated):
        self.folders=(uploads,generated)
        self.pending={}
        self.setting=Path(data)/'recycle-work-files'
        self.recycle=self.setting.is_file()
        self.closed=False

    def change(self,enabled):
        if enabled:self.setting.write_text('1',encoding='ascii')
        else:self.setting.unlink(missing_ok=True)
        self.recycle=enabled

    def track(self,copy,source):
        # Only private copies actually created by this import. Never track a
        # pre-existing, deduplicated file, an external path or a voice archive.
        if copy.parent==self.folders[0] and copy.suffix.lower() in WORK_TYPES:
            self.pending[copy]=(source.resolve(),fingerprint(source.resolve()),fingerprint(copy))

    def close(self):
        if self.closed:return
        self.closed=True
        for folder in self.folders:
            try:
                if not all(safe(p,stat.S_ISDIR) for p in (folder.parent,folder)):continue
                paths=list(folder.iterdir()) if self.recycle else [p for p in self.pending if p.parent==folder]
            except OSError:continue
            for path in paths:
                try:
                    if path.suffix.lower() not in WORK_TYPES or not safe(path,stat.S_ISREG):continue
                    temporary=self.pending.get(path)
                    if temporary:
                        source,original,stamp=temporary
                        if stamp==fingerprint(path) and source.is_file() and fingerprint(source)==original and not path.samefile(source):
                            path.unlink()
                            continue
                    if self.recycle:
                        # Keep files in place when trash is unavailable. No recursive deletion.
                        QFile.moveToTrash(str(path))
                except OSError:continue
        self.pending.clear()

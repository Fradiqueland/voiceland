"""Voiceland desktop. No HTTP listener, WebView or remote inference."""
import io
import filecmp
import os
from tempfile import NamedTemporaryFile
from pathlib import Path
from types import SimpleNamespace
import traceback
import sys
import time
from queue import SimpleQueue, Empty
from threading import Thread
import wave

import miniaudio
import numpy as np
from PySide6.QtCore import Qt, QUrl, QSize, QTimer, QThread, Signal, QDir, QStandardPaths, QLocale
from PySide6.QtGui import QDesktopServices, QFontDatabase, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication,QDialog,QWidget,QLabel,QPushButton,QMenu,QComboBox,QVBoxLayout,
    QHBoxLayout,QFrame,QTableWidget,QTableWidgetItem,QHeaderView,QFileDialog,QMessageBox,
    QAbstractItemView,QStyledItemDelegate,QScrollArea,QSizePolicy,QPlainTextEdit,QDoubleSpinBox,QCheckBox)
from .languages import (LANGUAGES, AUDIO, TARGETS, AUDIO_NAMES, base_language,
                        MESSAGES, SOCIAL, SITE, TUTORIAL, DOWNLOADS, MEDIA_FOLDERS)
from . import library, theme, engine, srt, cloning, plain_text, casting, acceleration
from .recording import open_capture
from .activity import ActivityBar
from .progress import report,tracking
from .results import Results,pictogram
from .transcript import PCMStream,TranscriptDialog,formats,subtitles,transcript,write_transcript

ASSETS=Path(__file__).parent/'static'
FILTER="MP3, WAV, MP4, M4A, OGG, FLAC, WebM, SRT (*.srt *.SRT *.mp3 *.wav *.mp4 *.m4a *.ogg *.flac *.webm *.MP3 *.WAV *.MP4 *.M4A *.OGG *.FLAC *.WEBM)"
IMPORT_FILTER=FILTER.replace('SRT (*.', 'SRT, TXT (*.txt *.TXT *.')
CENTER=Qt.AlignmentFlag.AlignCenter

def media_folders(root):
    # Use the OS display language independently of the in-app menu language.
    locale=QLocale.system()
    tags=locale.uiLanguages()
    parts=(tags[0] if tags else locale.name()).replace('_','-').split('-')
    code=parts[0].lower()
    if code=='pt' and ('BR' in parts or (len(parts)==1 and locale.name()=='pt_BR')):
        code='pt-BR'
    names=MEDIA_FOLDERS.get(code,MEDIA_FOLDERS['en'])
    # Keep an existing library together if the user later changes the OS language.
    for pair in (names,*MEDIA_FOLDERS.values()):
        if all((root/name).is_dir() for name in pair):
            names=pair
            break
    return tuple(root/name for name in names)

def copy_upload(source,output):
    total=os.fstat(source.fileno()).st_size
    report('copying',0,total)
    while block:=source.read(4*1024*1024):
        output.write(block)
        report('copying',output.tell(),total)

def save_audio(path,*,recording=None,rendered=None):
    # Commit only a complete file, even if a large export runs out of space.
    tmp=NamedTemporaryFile(dir=path.parent,delete=False)
    try:
        with tmp:
            if recording is not None:
                total=len(recording)
                with wave.open(tmp,'wb') as out:
                    out.setparams((1,2,16000,total,'NONE','NONE'))
                    report('saving',0,total)
                    for offset in range(0,total,16000*30):
                        block=recording[offset:offset+16000*30]
                        out.writeframesraw(np.rint(block*32768).clip(-32768,32767).astype('<i2').tobytes())
                        report('saving',offset+len(block),total)
            else:
                data=memoryview(rendered)
                report('saving',0,len(data))
                for offset in range(0,len(data),4*1024*1024):
                    tmp.write(data[offset:offset+4*1024*1024])
                    report('saving',tmp.tell(),len(data))
        os.replace(tmp.name,path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)

def store_upload(path,folder,work=None):
    folder.mkdir(parents=True,exist_ok=True)
    if path.parent.samefile(folder):
        return path
    target=folder/path.name
    index=2
    while True:
        try:
            output=target.open('xb')
        except FileExistsError:
            if target.is_file() and not target.is_symlink() and filecmp.cmp(path,target,shallow=False):
                return target
            target=folder/f'{path.stem} ({index}){path.suffix}'
            index+=1
            continue
        try:
            with output, path.open('rb') as source:
                copy_upload(source,output)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        if work:work.track(target,path)
        return target

class InvalidText(ValueError):
    pass

def read_import(path,folder,*,subtitle=False,plain=False,work=None):
    # Validate before saving, and keep large file copies off the GUI thread.
    report('importing')
    if plain:
        try:value=plain_text.decode(path.read_bytes())
        except ValueError as exc:raise InvalidText from exc
        duration=None
    elif subtitle:
        value=srt.read(path)
        duration=max(g['end'] for g in value)
    else:
        with path.open('rb') as f:value,duration=engine.decode_file(f,with_duration=True)
    if folder is not None:
        try:
            path=store_upload(path,folder,work)
        except OSError:
            return value,path.name,False,duration
    return value,path.name,True,duration

def label(text='',style='',center=False):
    a=QLabel(text)
    a.setTextFormat(Qt.TextFormat.PlainText)
    a.setWordWrap(True)
    a.setObjectName(style)
    if center:a.setAlignment(CENTER)
    return a

def btn(text,fn,kind=''):
    w=QPushButton(text)
    w.setObjectName(kind)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    w.clicked.connect(lambda:fn())
    return w

class ProcessingCombo(QComboBox):
    def showPopup(self):
        super().showPopup()
        # Qt can omit the popup margins when sizing the last row.
        view=self.view()
        missing=sum(view.sizeHintForRow(i) for i in range(self.count()))-view.viewport().height()
        if missing>0:
            popup=view.window()
            popup.resize(popup.width(),popup.height()+missing)


def combo(items,value):
    c=QComboBox()
    for code,text in items.items():c.addItem(text,code)
    c.setCurrentIndex(c.findData(value))
    return c

def language_combo(languages,value,auto=None):
    items={'auto':auto} if auto is not None else {}
    if languages is TARGETS and value=='pt':value='pt-PT'
    for code,name in languages.items():
        # BD is the requested display label. Bengali still uses bn internally.
        suffix='BD' if code=='bn' else code.upper()
        items[code]=f'{name} ({suffix})'
    return combo(items,value)

def row(*items):
    layout=QHBoxLayout()
    layout.setSpacing(10)
    for it in items:
        if it is None:layout.addStretch()
        elif isinstance(it,(QVBoxLayout,QHBoxLayout)):layout.addLayout(it)
        else:layout.addWidget(it)
    return layout

def panel(name='card',margin=22):
    frame=QFrame()
    frame.setObjectName(name)
    layout=QVBoxLayout(frame)
    layout.setContentsMargins(margin,margin,margin,margin)
    layout.setSpacing(12)
    return frame,layout

def clear(layout):
    while layout.count():
        it=layout.takeAt(0)
        if it.widget():
            it.widget().hide()
            it.widget().deleteLater()
        elif it.layout():clear(it.layout())

def link(url):
    return lambda:QDesktopServices.openUrl(QUrl(url))

def inputs():
    """Only enumerate capture devices. Device IDs belong to one backend."""
    backends = [miniaudio.Backend.WASAPI, miniaudio.Backend.WINMM] if sys.platform == 'win32' else [None]
    scanned = False
    for backend in backends:
        try:
            manager = miniaudio.Devices([backend] if backend is not None else None)
            if manager.backend.lower() == 'null':
                return []
            sources = [s for s in manager.get_captures()
                       if not (manager.backend.lower() == 'alsa' and 'generate zero samples' in s['name'])]
            scanned = True
            if sources:
                return [(item['name'], item['id'], backend) for item in sources]
        except Exception:
            continue
    return [] if scanned else None


class InputDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.t = t = parent.t
        self.setWindowTitle('Voiceland')
        self.setMinimumWidth(470)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box = QVBoxLayout(self)
        box.setContentsMargins(24,22,24,22)
        box.setSpacing(14)
        box.addWidget(label(t['input'], 'heading'))
        self.message = label('', 'muted')
        self.message.setMinimumHeight(3*self.message.fontMetrics().lineSpacing())
        box.addWidget(self.message)
        self.selector = QComboBox()
        self.selector.setAccessibleName(t['input'])
        self.selector.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.selector.setMinimumContentsLength(26)
        box.addWidget(self.selector)
        if sys.platform == 'win32':
            box.addLayout(row(btn(t['sound'],link('ms-settings:sound'),'link'),
                              btn(t['privacy'],link('ms-settings:privacy-microphone'),'link'), None))
        self.refresh = btn(t['rescan'], self.scan)
        self.start = btn(t['record'], self.begin, 'primary')
        box.addLayout(row(self.refresh,None,btn(t['back'],self.reject),self.start))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.scan()

    def scan(self):
        self.refresh.setEnabled(False)
        self.start.setEnabled(False)
        self.selector.hide()
        self.selector.clear()
        self.message.setText(self.t['scan'])
        self.scan_started = time.monotonic()
        self.results = SimpleQueue()
        # Enumeration can wait for Windows drivers. Closing the dialog must
        # stay possible and a late result must never start recording.
        Thread(target=lambda q: q.put(inputs()),args=(self.results,),daemon=True).start()
        self.timer.start(100)

    def poll(self):
        try:
            self.sources = self.results.get_nowait()
        except Empty:
            if time.monotonic() - self.scan_started < 20:
                return
            self.sources = None
        self.timer.stop()
        self.refresh.setEnabled(True)
        if not self.sources:
            self.message.setText(self.t['input_error' if self.sources is None else 'no_input'])
            self.adjustSize()
            return
        self.message.setText(self.t['select_input'])
        self.selector.addItems([s[0] for s in self.sources])
        self.selector.show()
        self.start.setEnabled(True)
        self.selector.setFocus()
        self.adjustSize()

    def begin(self):
        if self.parent().start_recording(self.sources[self.selector.currentIndex()]):
            self.accept()
        else:
            self.message.setText(self.t['input_error'])
            self.adjustSize()


class NarrationEdit(QPlainTextEdit):
    """Keep Qt's edit actions, availability and platform-specific shortcuts."""
    def __init__(self,messages):
        super().__init__()
        self.messages=messages

    def createStandardContextMenu(self,*args):
        menu=super().createStandardContextMenu(*args)
        for action in menu.actions():
            name=action.objectName()
            if name in self.messages:
                _,tab,shortcut=action.text().partition('\t')
                action.setText(self.messages[name]+tab+shortcut)
        return menu

    def contextMenuEvent(self,event):
        menu=self.createStandardContextMenu(event.pos())
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(event.globalPos())
        event.accept()


class TextDialog(QDialog):
    """Keep typed and pasted text in the project only, never on disk."""
    def __init__(self,parent):
        super().__init__(parent)
        t=parent.t
        self.owner=parent
        self.primary_voice=parent.primary_voice
        self.first_selected=parent.first_selected
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(t['write_text']+' · Voiceland')
        self.resize(690,555)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(24,22,24,22)
        layout.setSpacing(12)
        layout.addWidget(label(t['write_text'],'heading'))
        layout.addWidget(label(t['text_hint'],'muted'))
        self.input=NarrationEdit(t)
        self.input.setTabChangesFocus(True)
        self.input.setAccessibleName(t['plain'])
        self.input.setPlaceholderText(t['text_placeholder'])
        self.input.setPlainText(parent.plain_text or '')
        layout.addWidget(self.input,1)
        self.source=language_combo(AUDIO,parent.src,t['as_is'])
        self.target=language_combo(TARGETS,parent.dst)
        left,right=QVBoxLayout(),QVBoxLayout()
        for column,key,box in [(left,'src',self.source),(right,'text_voice',self.target)]:
            column.addWidget(label(t[key],'bold'))
            box.setAccessibleName(t[key])
            column.addWidget(box)
        layout.addLayout(row(left,right))
        self.voice_button=btn(parent.voice_button_label(self.primary_voice),self.pick_voice,'tint')
        self.voice_button.setAutoDefault(False)
        self.quality=combo({False:t['fast_hint'],True:t['fidelity']},parent.fidelity)
        self.quality.setAccessibleName(t['fidelity'])
        self.set_quality(parent.fidelity)
        voices=row(self.voice_button,self.quality)
        voices.setStretch(0,1)
        layout.addLayout(voices)
        self.speed_hint=label(t['gpu_speed'],'muted')
        layout.addWidget(self.speed_hint)
        self.review=btn(t['text_review'],self.accept,'primary')
        self.review.setDefault(True)
        self.review.setEnabled(bool(parent.plain_text))
        self.input.textChanged.connect(lambda:self.review.setEnabled(any(c.isalnum() for c in self.input.toPlainText())))
        layout.addLayout(row(btn(t['back'],self.reject),None,self.review))
        self.input.setFocus()

    @property
    def fidelity(self):
        return self.quality.currentData()

    def set_quality(self,requested):
        profile=self.owner.profiles.get(self.primary_voice)
        reason=None
        if not engine.reference_models.present(engine.ROOT):reason='model_hint'
        elif profile and not profile.prompt:reason='no_prompt'
        self.quality.setEnabled(not reason)
        self.quality.setCurrentIndex(self.quality.findData(requested and not reason))
        self.quality.setToolTip(self.owner.t[reason or 'fidelity_hint'])

    def pick_voice(self):
        from .voice_dialog import VoicePicker
        self.owner.stop()
        self.picker=picker=VoicePicker(self.owner,self.primary_voice,False,draft=self)
        def apply():
            self.primary_voice=picker.selected
            self.first_selected=True
            self.set_quality(picker.quality.isChecked())
            self.voice_button.setText(self.owner.voice_button_label(self.primary_voice))
        picker.accepted.connect(apply)
        picker.open()


class Worker(QThread):
    done=Signal(object,object)
    progress=Signal(str,object,object)
    def __init__(self,fn):
        super().__init__()
        self.fn=fn
    def run(self):
        try:
            with tracking(self.progress.emit):
                result=self.fn()
        except Exception as exc:
            traceback.print_exc()
            self.done.emit(None,exc)
        else:self.done.emit(result,None)

class Window(QWidget):
    def __init__(self,data,updater=None):
        super().__init__()
        self.release=self.deferred_version=None
        self.restart_requested=self.restart_dismissed=False
        self.updater=updater
        self.plan=None
        self.updated=False
        self.installing=False
        self.data=Path(data)
        self.theme_path=self.data/'theme.txt'
        self.dark=QApplication.instance().property('voicelandDark') or False
        self.settings=self.data/'language.txt'
        music=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MusicLocation)
        self.media_folder=(Path(music) if music and Path(music).is_absolute() else Path.home())/'Voiceland'
        self.uploads,self.generated=media_folders(self.media_folder)
        self.profiles_dir=library.profile_folder(self.uploads)
        self.legacy_profiles=self.data/'voice-profiles'
        self.profiles=library.profiles(self.legacy_profiles,self.profiles_dir)
        self.work_files=library.WorkFiles(self.data,self.uploads,self.generated)
        self.references=engine.voice_pack.load(self.uploads)|engine.voice_pack.load(self.profiles_dir)
        self.lang=self.settings.read_text().strip() if self.settings.is_file() else 'en'
        if self.lang not in LANGUAGES:self.lang='en'
        version=getattr(updater,'VERSION',None)
        self.setWindowTitle('Voiceland '+version if isinstance(version,str) else 'Voiceland')
        self.setWindowIcon(QIcon(str(ASSETS/'logo.svg')))
        self.setObjectName('window')
        self.resize(1140,min(770,self.screen().availableGeometry().height()-38))
        self.setMinimumSize(900,660)
        self.setAcceptDrops(True)
        self.source_duration=None
        self.audio=self.job=self.rendered=self.output=self.capture=self.worker=None
        self.speech_cache=engine.SpeechCache()
        self.on_results=False
        self.playback=self.play_button=self.play_bar=None
        self.play_timer=QTimer(self)
        self.play_timer.timeout.connect(self.check_playback)
        self.src='auto'
        self.dst='en'
        self.text_ext=''
        self.primary_voice=10
        self.auto_cast=True
        self.first_selected=False
        self.fidelity=bool(self.references or any(v.prompt for v in self.profiles.values()))
        self.filename=''
        self.cues=None
        self.plain_text=None
        self.recorded=False
        self.layout_root=QHBoxLayout(self)
        self.layout_root.setContentsMargins(0,0,0,0)
        self.layout_root.setSpacing(0)
        self.build()

        if updater is not None:
            self.update_results=SimpleQueue()
            self.probe_timer=QTimer(self)
            self.probe_timer.timeout.connect(self.poll_updates)
            self.pending_probes=set()
            self.begin_probe('components',updater.probe_updates)
            if isinstance(getattr(updater,'VERSION',None),str):
                self.begin_probe('app',updater.probe_application)
                self.release_timer=QTimer(self)
                self.release_timer.timeout.connect(lambda:self.begin_probe('app',updater.probe_application))
                self.release_timer.start(6*3600*1000)

    def begin_probe(self,kind,probe):
        if kind in self.pending_probes or self.updated or self.installing:return
        self.pending_probes.add(kind)
        self.probe_timer.start(250)
        Thread(target=self.check_updates,args=(kind,probe,self.update_results),daemon=True).start()

    @staticmethod
    def check_updates(kind,probe,results):
        try:
            result=probe()
        except Exception as exc:
            print("Update check unavailable:",type(exc).__name__,flush=True)
            result=None
        results.put((kind,result))

    def poll_updates(self):
        if self.installing:return
        while self.pending_probes:
            try:kind,result=self.update_results.get_nowait()
            except Empty:break
            self.pending_probes.discard(kind)
            if self.updated:continue
            if kind=='components':self.plan=result
            elif result and result.version!=self.deferred_version:self.release=result
        if not self.pending_probes:self.probe_timer.stop()
        self.refresh_notice()

    def refresh_notice(self):
        restart=self.updated and hasattr(self.updater,'restart')
        self.notice.setVisible(not self.restart_dismissed and bool(self.release or self.plan or self.updated))
        self.update_button.setVisible(bool(self.release or self.plan or restart))
        self.update_button.setEnabled(not self.capture and not self.installing)
        self.update_button.setText(self.t['restart_now' if restart else 'app_update' if self.release else 'update'])
        self.defer_button.setText('×' if self.updated else self.t['later'])
        self.change_list.setVisible(bool(self.plan and not self.release))
        if self.updated:
            self.update_label.setText(self.t['restart'])
        elif self.release:
            self.update_label.setText(self.t['app_available'].format(version=self.release.version))
        elif self.plan:
            self.update_label.setText(self.t['available'])
            self.change_list.clear()
            for item in self.plan[3]:
                self.change_list.addItem(item)
            self.change_list.setToolTip('\n'.join(self.plan[3]))

    def dismiss_notice(self):
        if self.updated:self.restart_dismissed=True
        if self.release:
            self.deferred_version=self.release.version
            self.release=None
        else:self.plan=None
        self.notice.hide()
        if self.plan:self.refresh_notice()

    def install_updates(self):
        if self.capture or self.worker or self.installing:return
        if self.updated:
            if self.job or self.audio is not None or self.cues or self.plain_text is not None:
                buttons=QMessageBox.StandardButton
                if QMessageBox.question(self,'Voiceland',self.t['restart_confirm'],
                                         buttons.Yes|buttons.No,buttons.No)!=buttons.Yes:return
            self.restart_requested=True
            if not self.close():self.restart_requested=False
            return
        release,plan=self.release,self.plan
        if not release and not plan:return
        self.installing=True
        def ready(_):
            self.release=self.plan=None
            self.updated=True
            self.refresh_notice()
        if release:
            self.background(lambda:self.updater.apply_application(release),ready,stage='app_updating')
        else:
            self.background(lambda:self.updater.apply_updates(plan),ready)

    def refresh_acceleration(self):
        state,device=acceleration.status()
        choice=acceleration.preference()
        available=acceleration.gpu_selectable()
        install=state=='missing' or (choice=='cpu' and acceleration.needs_install())
        box=self.processing
        box.blockSignals(True)
        try:
            box.model().item(box.findData('gpu')).setEnabled(available)
            box.setCurrentIndex(box.findData(choice))
        finally:box.blockSignals(False)
        key={'cpu':'gpu_faster' if device else 'gpu_cpu','gpu':'gpu_active',
             'pending':'gpu_pending','missing':'gpu_missing','failed':'gpu_failed'}[state]
        text=self.t[key].format(device=device)
        if choice=='gpu' and not available and state=='cpu':
            text='CPU · '+self.t['gpu_unavailable']
        self.gpu_status.setText(text)
        name=acceleration.device_name()
        self.gpu_name.setText(self.gpu_name.fontMetrics().elidedText(name,Qt.TextElideMode.ElideRight,224))
        self.gpu_name.setVisible(bool(name))
        self.gpu_name.setToolTip(name)
        if device and state!='gpu':text+=' · '+device
        hint='\n'.join(filter(None,(name,text,self.t['processor_hint'],self.t['gpu_speed'])))
        self.gpu_status.setToolTip(hint)
        box.setToolTip(hint)
        box.setItemData(box.findData('gpu'),hint if available else self.t['gpu_unavailable'],Qt.ToolTipRole)
        self.gpu_button.setText(self.t['gpu_install' if install else 'gpu_check'])
        self.gpu_button.setAccessibleName(self.t['gpu_install' if install else 'gpu_compare'])
        self.gpu_button.setAccessibleDescription(self.t['fidelity']+' · '+hint)
        self.gpu_button.setToolTip(self.t['gpu_confirm'] if install else self.t['gpu_compare']+'\n'+hint)
        if acceleration.take_fallback():
            self.device_notice(self.t['gpu_fallback'],warning=True)

    def device_notice(self,text,*,warning=False):
        parent=QApplication.activeModalWidget() or self
        icon=QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Information
        notice=QMessageBox(icon,'Voiceland · '+self.t['fidelity'],text,QMessageBox.StandardButton.Ok,parent)
        notice.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        notice.setTextFormat(Qt.TextFormat.PlainText)
        notice.open()

    def change_processing(self):
        if not (self.worker or self.capture or self.installing):
            try:acceleration.set_preference(self.processing.currentData())
            except OSError:self.warn(self.t['processor_save_error'])
            except ValueError:self.warn(self.t['gpu_unavailable'])
        self.refresh_acceleration()

    def show_performance(self,_):
        times=acceleration.timings()
        if times:
            locale=QLocale(self.lang)
            cpu,gpu=(locale.toString(float(x),'f',2) for x in times)
            self.device_notice(self.t['gpu_compare']+f'\n\nCPU   {cpu} s\nGPU   {gpu} s\n\n'+self.gpu_status.text())
        elif acceleration.needs_install():
            self.device_notice(self.t['gpu_missing'])
        elif not acceleration.device_name():
            self.device_notice(self.t['gpu_unavailable'])
        else:
            self.device_notice(self.t['gpu_failed'],warning=True)

    def test_acceleration(self):
        if self.worker or self.capture or self.installing:return
        if any(getattr(d,'worker',None) or getattr(d,'capture',None) for d in self.findChildren(QDialog)):return
        state,device=acceleration.status()
        if state=='missing' or (acceleration.preference()=='cpu' and acceleration.needs_install()):
            buttons=QMessageBox.StandardButton
            title=self.t['fidelity']+' · '+(device or 'GPU')
            answer=QMessageBox.question(self,title,self.t['gpu_confirm'],buttons.Yes|buttons.No,buttons.No)
            if answer!=buttons.Yes:return
        self.background(lambda:acceleration.calibrate(force=True),self.show_performance,stage='gpu_test')

    def build(self):
        self.stop()
        clear(self.layout_root)
        self.t=MESSAGES[self.lang]
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft if self.lang=='ar' else Qt.LayoutDirection.LeftToRight)
        sidebar,nav=panel('sidebar',14)
        sidebar.setFixedWidth(260)
        nav.setContentsMargins(14,8,14,8)
        # Keep the entire menu visible at 720p, including taller Arabic glyphs.
        nav.setSpacing(2 if self.lang=='ar' else 4)
        logo=QLabel()
        logo.setPixmap(QIcon(str(ASSETS/'logo.svg')).pixmap(38,38))
        self.theme_button=btn('',self.toggle_theme,'theme')
        self.theme_button.setFixedSize(32,32)
        theme.update_switch(self.theme_button,self.t,self.dark)
        nav.addLayout(row(logo,label('Voiceland','brand'),None,self.theme_button))
        self.language=language_combo(LANGUAGES,self.lang)
        self.language.currentIndexChanged.connect(self.switch)
        nav.addWidget(self.language)
        self.clone_button=btn(self.t['clone'],self.manage_voices,'primary')
        nav.addWidget(self.clone_button)
        self.folder_button=btn(self.t['folder'],self.open_folder,'tint')
        self.folder_button.setIcon(QIcon(pictogram('archive',18)))
        self.folder_button.setIconSize(QSize(18,18))
        self.folder_button.setToolTip(self.t['folder_hint']+'\n'+str(self.media_folder))
        self.folder_button.setAccessibleDescription(self.t['folder_hint'])
        self.files_menu=QPushButton()
        self.files_menu.setObjectName('filesMenu')
        self.files_menu.setAccessibleName(self.t['cleanup'])
        self.files_menu.setToolTip(self.t['mine']+' · '+self.t['cleanup'])
        self.files_menu.setCursor(Qt.PointingHandCursor)
        self.files_menu.setFixedSize(30,self.folder_button.sizeHint().height())
        choices=QMenu(self.files_menu)
        choices.addAction(self.t['mine'],self.open_clones)
        choices.addSeparator()
        self.recycle_action=choices.addAction(self.t['cleanup'])
        self.recycle_action.setCheckable(True)
        self.recycle_action.setChecked(self.work_files.recycle)
        self.recycle_action.triggered.connect(self.set_recycle)
        self.files_menu.setMenu(choices)
        files=row(self.folder_button,self.files_menu)
        files.setSpacing(4)
        files.setStretch(0,1)
        nav.addLayout(files)
        tutorial=btn(self.t['tutorial'],link(TUTORIAL),'tint')
        tutorial.setToolTip(TUTORIAL)
        nav.addWidget(tutorial)
        self.versions=QPushButton(self.t['other_versions'])
        self.versions.setObjectName('versions')
        self.versions.setCursor(Qt.CursorShape.PointingHandCursor)
        menu=QMenu(self.versions)
        menu.setMinimumWidth(sidebar.width()-2*nav.contentsMargins().left())
        for name,url in DOWNLOADS.items():
            action=menu.addAction(name)
            action.setToolTip(url)
            action.triggered.connect(link(url))
        self.versions.setMenu(menu)
        nav.addWidget(self.versions)
        hardware=QVBoxLayout()
        hardware.setSpacing(2)
        self.gpu_button=btn('',self.test_acceleration,'link')
        hardware.addLayout(row(label(self.t['fidelity'],'bold'),None,self.gpu_button))
        self.processing=ProcessingCombo()
        for mode in ('auto','cpu','gpu'):
            self.processing.addItem(self.t['processor_'+mode],mode)
        self.processing.setObjectName('processing')
        self.processing.setItemDelegate(QStyledItemDelegate(self.processing))
        self.processing.setAccessibleName(self.t['fidelity'])
        self.processing.setAccessibleDescription(self.t['processor_hint'])
        self.processing.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.processing.currentIndexChanged.connect(self.change_processing)
        hardware.addWidget(self.processing)
        self.gpu_name=label('','device')
        self.gpu_name.setWordWrap(False)
        hardware.addWidget(self.gpu_name)
        self.gpu_status=label('','deviceState')
        hardware.addWidget(self.gpu_status)
        self.refresh_acceleration()
        nav.addLayout(hardware)
        nav.addStretch()
        nav.addWidget(label(self.t['creator'],'muted',True))
        nav.addWidget(label('Antonio Fradique','name',True))
        pic=label(center=True)
        pix=QPixmap(str(ASSETS/'Antonio-Fradique.webp'))
        pic.setPixmap(pix.scaledToWidth(128 if self.lang=='ar' else 188,Qt.TransformationMode.SmoothTransformation))
        nav.addWidget(pic)
        nav.addWidget(label(self.t['products'],'muted',True))
        nav.addWidget(btn('AntonioFradique.net',link(SITE),'link'))
        self.social=[]
        for name,path in SOCIAL.items():
            url='https://antoniofradique.net/'+path
            icon=btn('',link(url),'social')
            icon.setAccessibleName(name)
            icon.setToolTip(name+' · '+url)
            icon.setIcon(QIcon(str(ASSETS/'icons'/(name.lower()+'.svg'))))
            icon.setIconSize(QSize(19,19))
            icon.setFixedSize(33,33)
            self.social.append(icon)
        nav.addLayout(row(None,*self.social[:5],None))
        nav.addLayout(row(None,*self.social[5:],None))
        nav.addStretch()
        self.layout_root.addWidget(sidebar)
        content,self.main=panel('workspace',28)
        self.layout_root.addWidget(content,1)
        self.notice,note=panel('card',10)
        self.update_label=label('','bold',True)
        self.change_list=QComboBox()
        self.change_list.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.change_list.setMinimumContentsLength(18)
        self.update_button=btn(self.t['update'],self.install_updates,'primary')
        self.defer_button=btn(self.t['later'],self.dismiss_notice,'link')
        note.addLayout(row(self.update_label,None,self.update_button,self.defer_button))
        note.addWidget(self.change_list)
        self.main.addWidget(self.notice)
        self.refresh_notice()
        self.table=self.results=None
        self.actions={}
        if not self.job:self.home()
        elif self.on_results:
            self.results=Results(self)
            self.actions=self.results.buttons
            self.preview=self.actions['listen']
            self.savewav=self.actions['save']
            self.main.addWidget(self.results,1)
        else:self.editor()
        self.status=label('','status',True)
        self.status.hide()
        self.bar=ActivityBar(self.status)
        self.main.addWidget(self.status)
        self.main.addWidget(self.bar)

    def toggle_theme(self):
        try:self.theme_path.write_text('light' if self.dark else 'dark',encoding='ascii')
        except OSError as exc:
            self.warn(str(exc))
            return
        self.dark=not self.dark
        theme.apply(self.dark)
        theme.update_switch(self.theme_button,self.t,self.dark)

    def switch(self):
        if self.job:self.sync()
        self.lang=self.language.currentData()
        self.settings.write_text(self.lang)
        self.build()

    def home(self):
        t=self.t
        plain=self.plain_text is not None
        self.main.addStretch()
        self.main.addWidget(label(t['write_text' if plain else 'title'],'title',True))
        self.main.addWidget(label(t['text_hint' if plain else 'srt_hint' if self.cues else 'subtitle'],'muted',True))
        if self.lang!='ar':self.main.addSpacing(10)
        card,box=panel()
        self.main.addWidget(card)
        self.voice_button=btn(self.voice_button_label(self.primary_voice),self.pick_voice,'tint')
        box.addWidget(self.voice_button)
        if self.audio is not None and len(self.references)>1:
            self.match_voices=QCheckBox(t['auto_cast'])
            self.match_voices.setChecked(self.auto_cast)
            self.match_voices.setToolTip(t['auto_cast_tip'])
            self.match_voices.toggled.connect(self.toggle_cast)
            box.addWidget(self.match_voices)
        auto=t['as_is'] if self.cues or plain else t['auto']
        self.source=language_combo(AUDIO,self.src,auto)
        self.target=language_combo(TARGETS,self.dst)
        def select():
            self.src=self.source.currentData()
            self.dst=self.target.currentData()
        self.source.currentIndexChanged.connect(select)
        self.target.currentIndexChanged.connect(select)
        left,right=QVBoxLayout(),QVBoxLayout()
        for col,key,selectbox in [(left,'src',self.source),(right,'text_voice' if plain else 'dst',self.target)]:
            col.addWidget(label(t[key],'bold'))
            col.addWidget(selectbox)
        box.addLayout(row(left,right))
        drop,area=panel('drop',20)
        box.addWidget(drop)
        mark=label(center=True)
        area.addWidget(mark)
        self.filelabel=label(self.filename or t['drop'],'name',True)
        area.addWidget(self.filelabel)
        area.addWidget(label('MP3, WAV, MP4, M4A, OGG, FLAC, WebM, SRT, TXT','muted',True))
        self.pick=btn(t['open'],self.choose,'primary')
        self.record=btn(t['record'],self.recording)
        self.pause_record=btn('Ⅱ  '+t['pause'],self.toggle_recording,'tint')
        self.pause_record.hide()
        self.write_text=btn(t['text_edit' if plain else 'write_text'],self.enter_text,'tint')
        self.listen=btn('▶︎  '+t['play'],self.listen_source)
        self.listen.setVisible(self.audio is not None)
        self.save_original=btn(t['save']+' WAV',self.save_recording)
        self.save_original.setVisible(self.recorded)
        self.demo=btn(t['demo']+'   ·   PT   0:11',lambda:self.load(ASSETS/'conversa.wav',True),'link')
        if self.audio is None:
            area.addLayout(row(None,self.pick,self.pause_record,self.record,self.write_text,self.listen,self.save_original,None))
            box.addWidget(self.demo)
        else:
            area.addLayout(row(None,self.pick,self.pause_record,self.record,self.listen,self.save_original,None))
            box.addLayout(row(None,self.write_text,self.demo,None))
        self.translate=btn(t['text_review' if plain else 'srt_actions' if self.cues else 'translate'],self.analyse,'primary')
        self.translate.setEnabled(self.audio is not None or bool(self.cues) or plain)
        box.addWidget(self.translate)
        self.library_note=label(t['cleanup' if self.work_files.recycle else 'local'],'muted',True)
        self.main.addWidget(self.library_note)
        self.main.addStretch()
        self.home_box,self.drop_area,self.drop_mark=box,area,mark
        self.compact_home=None
        self.fit_home()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if not self.job and hasattr(self,'drop_mark'):self.fit_home()

    def fit_home(self):
        # Reserve space for the progress bar on small screens without hiding actions.
        arabic=self.lang=='ar'
        compact=arabic or self.height()<770
        if compact==self.compact_home:return
        self.compact_home=compact
        spacing,margin=(4,4) if arabic else (7,12)
        for layout,padding in ((self.main,28),(self.home_box,22),(self.drop_area,20)):
            vertical=margin if compact else padding
            layout.setContentsMargins(padding,vertical,padding,vertical)
            layout.setSpacing(spacing if compact else 12)
        self.drop_mark.setHidden(arabic or (compact and self.audio is not None))
        size=40 if compact else 58
        self.drop_mark.setPixmap(QIcon(str(ASSETS/'logo.svg')).pixmap(size,size))

    def warn(self,text):
        QMessageBox.warning(self,'Voiceland',str(text))

    def background(self,fn,callback,*,detail='',stage=None):
        if self.worker:return
        self.stop()
        self.active_preview=next((d for d in self.findChildren(TranscriptDialog) if d.isVisible()),None)
        self.setEnabled(False)
        message=self.t[stage or ('updating' if self.installing else 'busy')]
        if detail:message+='  ·  '+detail
        self.status.setToolTip('')
        self.bar.begin(message)
        self.status.show()
        if self.active_preview:self.active_preview.render_started(message)
        self.worker=Worker(fn)
        self.worker_stage=stage
        self.worker.progress.connect(self.progress_changed)
        self.callback=callback
        self.worker.done.connect(self.completed)
        self.worker.start()

    def progress_changed(self,stage,done,total):
        if not self.worker:return
        message=self.t[stage]
        self.bar.advance(message,done,total,counts=stage not in ('saving','copying','app_updating'))
        if self.active_preview:
            self.active_preview.bar.advance(message,done,total,counts=stage not in ('saving','copying','app_updating'))

    def completed(self,result,err):
        self.worker.wait()
        self.worker.deleteLater()
        self.worker=None
        self.setEnabled(True)
        if self.active_preview:self.active_preview.render_finished()
        self.active_preview=None
        self.bar.finish()
        self.status.hide()
        self.refresh_acceleration()
        if err and self.worker_stage=='gpu_test':
            self.warn(self.t['gpu_failed'])
            return
        if self.installing:
            self.installing=False
            if err:
                self.refresh_notice()
                self.warn(self.t['update_error'])
                return
        if isinstance(err,engine.chatter.Unfinished):
            self.warn(self.t['unfinished'])
            return
        if isinstance(err,InvalidText):
            self.warn(self.t['text_invalid'])
            return
        if err:
            self.warn(str(err) if self.lang=='pt' else self.t['invalid'] if isinstance(err,engine.UserError) and (self.cues or self.job or 'legenda' in str(err)) else self.t['error'])
            return
        self.callback(result)

    def dragEnterEvent(self,e):
        if not (self.job or self.worker or self.capture) and e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self,e):
        self.load(Path(e.mimeData().urls()[0].toLocalFile()))

    def ensure_folder(self):
        try:
            for folder in (self.uploads,self.generated,self.profiles_dir):
                folder.mkdir(parents=True,exist_ok=True)
            return True
        except OSError as exc:
            self.warn(self.t['folder_error']+'\n'+str(exc))
            return False

    def open_clones(self):
        if self.ensure_folder() and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.profiles_dir))):
            self.warn(self.t['folder_error']+'\n'+str(self.profiles_dir))

    def set_recycle(self,enabled):
        if enabled:
            alert=self.t['cleanup_confirm']+'\n\n'+str(self.uploads)+'\n'+str(self.generated)
            enabled=QMessageBox.question(self,self.t['cleanup'],alert,
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
        try:self.work_files.change(enabled)
        except OSError as exc:self.warn(str(exc))
        self.recycle_action.setChecked(self.work_files.recycle)
        if not self.job:self.library_note.setText(self.t['cleanup' if self.work_files.recycle else 'local'])

    def open_folder(self):
        if self.ensure_folder() and not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.media_folder))):
            self.warn(self.t['folder_error']+'\n'+str(self.media_folder))

    def choose(self):
        if not self.ensure_folder():return
        path,_=QFileDialog.getOpenFileName(self,self.t['open'],str(self.uploads),IMPORT_FILTER)
        if path:self.load(Path(path))

    def enter_text(self):
        self.stop()
        self.text_dialog=dialog=TextDialog(self)
        def review():
            text=dialog.input.toPlainText().strip()
            if not text:
                self.warn(self.t['text_invalid'])
                return
            self.src=dialog.source.currentData()
            self.dst=dialog.target.currentData()
            self.primary_voice=dialog.primary_voice
            self.first_selected=dialog.first_selected
            self.fidelity=dialog.fidelity
            if text!=self.plain_text:self.filename=self.t['plain']
            self.plain_text=text
            self.recorded=False
            self.audio=self.cues=self.source_duration=None
            self.build()
            self.analyse()
        dialog.accepted.connect(review)
        dialog.open()

    def save_path(self,stem,ext,*,original=False,parent=None):
        if not self.ensure_folder():return None
        folder=self.uploads if original else self.generated
        suggested=folder/f'{stem}.{ext}'
        index=2
        while suggested.exists():
            suggested=folder/f'{stem} ({index}).{ext}'
            index+=1
        dest,_=QFileDialog.getSaveFileName(parent or self,self.t['save'],str(suggested),f'{ext.upper()} (*.{ext})')
        if not dest:return None
        return Path(dest if dest.lower().endswith('.'+ext) else dest+'.'+ext)

    def save_recording(self):
        if not self.recorded or self.audio is None:return
        if len(self.audio)*2+36 > 0xffffffff:
            self.warn('A gravação ultrapassa a capacidade do formato WAV clássico (4 GiB).')
            return
        path=self.save_path('Voiceland-original','wav',original=True)
        if not path:return
        audio=self.audio
        def saved(_):
            self.filename=path.name+'   ·   %.2f s'%(len(audio)/16000)
            self.filelabel.setText(self.filename)
        self.background(lambda:save_audio(path,recording=audio),saved,stage='saving')

    def load(self,path,demo=False):
        subtitle=path.suffix.lower()=='.srt'
        plain=path.suffix.lower()=='.txt'
        folder=None if demo or path.parent==self.generated else self.uploads
        def ready(result):
            value,name,copied,duration=result
            self.cues=value if subtitle else None
            self.plain_text=value if plain else None
            self.audio=None if subtitle or plain else value
            self.recorded=False
            self.source_duration=duration
            self.filename=name if plain else name+'   ·   %.2f s'%duration
            if demo:
                self.src='pt'
                if base_language(self.dst)=='pt':self.dst='en'
            self.build()
            if not copied:self.warn(self.t['copy_failed'])
        self.background(lambda:read_import(path,folder,subtitle=subtitle,plain=plain,work=self.work_files),ready)

    def stop(self):
        self.play_timer.stop()
        output,self.output=self.output,None
        self.playback=None
        if self.play_bar is not None:
            self.play_bar.bind(None)
            self.play_bar.hide()
            self.play_bar=None
        if self.play_button is not None:
            self.play_button.setText(self.play_label)
            self.play_button=None
        if output is not None:output.close()

    def check_playback(self):
        if self.playback is None:return
        if self.playback.drained:self.stop()
        else:self.play_bar.position(self.playback.position,self.playback.length,self.t['play'])

    def toggle_playback(self,button):
        if self.playback is None or self.play_button is not button:return False
        paused=self.playback.toggle_pause()
        if paused is None:
            self.stop()
            return False
        button.setText('▶  '+self.t['resume'] if paused else 'Ⅱ  '+self.t['pause'])
        return True

    def listen_source(self):
        if not self.toggle_playback(self.listen):
            self.play(self.audio,16000,button=self.listen)

    def play(self,audio,rate,*,channels=None,width=None,button=None):
        self.stop()
        try:
            if width is None:
                channels=audio.shape[1] if audio.ndim==2 else 1
                audio=np.ascontiguousarray(audio,dtype='<f4')
                width=4
            self.playback=PCMStream(audio,rate,channels,width)
            self.output=miniaudio.PlaybackDevice(nchannels=channels,sample_rate=rate,
                output_format=self.playback.format,buffersize_msec=40)
            stream=self.playback.frames()
            next(stream)
            self.output.start(stream)
            self.play_bar=next((d.bar for d in self.findChildren(QDialog)
                                if d.isVisible() and hasattr(d,'bar')),self.bar)
            self.play_bar.bind(self.playback)
            self.play_bar.position(0,self.playback.length,self.t['play'])
            if button is not None:
                self.play_button=button
                self.play_label=button.text()
                button.setText('Ⅱ  '+self.t['pause'])
            self.play_timer.start(65)
        except Exception as exc:
            self.stop()
            self.warn(exc)

    def recording(self):
        self.stop()
        if self.capture:
            self.finish_recording()
            return
        self.input_dialog = InputDialog(self)
        self.input_dialog.open()

    def start_recording(self, source):
        if self.capture:return False
        self.capture,self.samples=open_capture(source)
        if not self.capture:return False
        self.refresh_notice()
        for w in [self.pick,self.listen,self.write_text,self.demo,self.language,self.translate,self.save_original,self.clone_button,self.voice_button,self.processing,self.gpu_button]:
            w.setEnabled(False)
        for w in [self.pick,self.listen,self.write_text,self.save_original]:w.hide()
        self.pause_record.show()
        self.record.setText('■  '+self.t['stop'])
        self.filelabel.setToolTip(source[0])
        self.filelabel.setText('●   0:00')
        self.bar.setAccessibleName(self.t['record'])
        self.bar.recording(False)
        self.last_frame = time.monotonic()
        self.received = 0
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.record_tick)
        self.clock.start(200)
        return True

    def toggle_recording(self):
        if not self.capture:return
        if not self.capture.toggle_pause():
            self.finish_recording(interrupted=True)
            return
        paused=self.capture.paused
        self.bar.recording(paused)
        self.pause_record.setText('▶  '+self.t['resume'] if paused else 'Ⅱ  '+self.t['pause'])
        if paused:self.clock.stop()
        else:self.clock.start(200)
        self.last_frame=time.monotonic()
        self.record_tick()

    def record_tick(self):
        if not self.capture:return
        count = len(self.samples)
        if count != self.received:
            self.last_frame = time.monotonic()
            self.received = count
        elif not self.capture.paused and time.monotonic() - self.last_frame >= 4:
            self.finish_recording(interrupted=True)
            return
        seconds = count // 32000
        hours,rest=divmod(seconds,3600)
        mins,secs=divmod(rest,60)
        elapsed=f'{hours}:{mins:02d}:{secs:02d}' if hours else f'{mins}:{secs:02d}'
        self.filelabel.setText(('Ⅱ   ' if self.capture.paused else '●   ')+elapsed)

    def release_input(self):
        self.bar.finish()
        self.clock.stop()
        self.clock.deleteLater()
        self.capture.close()
        self.capture = None

    def finish_recording(self, interrupted=False):
        self.release_input()
        self.language.setEnabled(True)
        issue = None
        if len(self.samples) < 16000:
            issue = 'short'
        elif not any(self.samples):
            issue = 'silent'
        else:
            self.cues=None
            self.plain_text=None
            self.recorded=True
            self.audio = np.frombuffer(self.samples,dtype='<i2').astype('float32')
            self.audio /= 32768
            self.source_duration=len(self.audio)/16000
            self.filename = self.t['record']+'   ·   %.2f s'%(len(self.audio)/16000)
        self.samples = None
        self.build()
        if interrupted or issue:
            self.warn(self.t['lost' if interrupted else issue])

    def toggle_cast(self,enabled):
        self.auto_cast=enabled
        if enabled:self.first_selected=False

    def voice_pool(self):
        # Additional packs can be unequal in size. Skip unoccupied slots.
        return sorted(set(engine.default_voices(self.dst,len(engine.natural.CAST)))|set(self.references))

    def assign_voices(self,count,segments=None):
        if segments is None:
            segments=[dict(speaker=i,start=0,end=1) for i in range(count)]
        pool=[k for k in self.voice_pool() if k not in engine.voice_pack.CHILD_KEYS]
        return casting.distribute(segments,pool,self.primary_voice)

    def analyse(self):
        def ready(job):
            self.speech_cache.clear()
            self.job=job
            count=1+max(g['speaker'] for g in job['segments'])
            if job.get('plain') and count==1:
                self.voices=[self.primary_voice]
            else:
                self.voices=job.pop('matches',None) or self.assign_voices(count,job['segments'])
            self.rendered=None
            self.on_results=self.offers_options()
            self.build()
        if self.plain_text is not None:
            def prepare():
                try:return engine.prepare_plain(self.plain_text,self.src,self.dst)
                except ValueError as exc:raise InvalidText from exc
            self.background(prepare,ready)
        elif self.cues:
            self.background(lambda:srt.prepare(self.cues,self.src,self.dst),ready)
        else:
            def analyse_audio():
                job=engine.analyse(self.audio,self.src,self.dst,self.source_duration)
                if self.auto_cast and len(self.references)>1 and any(g['speaker'] for g in job['segments']):
                    pinned=self.primary_voice if self.first_selected else None
                    pool=self.voice_pool()
                    try:
                        job['matches']=casting.match(self.audio,job['segments'],self.references,engine.ROOT,pinned,
                                                     pool=pool)
                    except (ValueError,RuntimeError,OSError):
                        # Keep a finished transcription usable if a model becomes unavailable.
                        job['matches']=[]
                    if not job['matches']:
                        defaults=[k for k in pool if k not in engine.voice_pack.CHILD_KEYS]
                        job['matches']=casting.distribute(job['segments'],defaults,pinned,automatic=True)
                return job
            self.background(analyse_audio,ready)

    def offers_options(self):
        # A plain narration with no translation starts in the text editor.
        return not self.job.get('plain') or base_language(self.job['src'])!=base_language(self.job['dst'])

    def open_editor(self):
        self.on_results=False
        self.build()

    def show_options(self):
        if not self.validate():return
        self.on_results=True
        self.build()

    def back(self):
        self.stop()
        if self.job and self.job.get('plain') and base_language(self.job['src'])==base_language(self.job['dst']):
            self.sync()
            rows=self.job['segments']
            if any(g['translation']!=g['text'] for g in rows):
                edited='\n'.join(g['translation'] for g in rows)
                if edited.strip():
                    self.plain_text=edited
                    self.filename=self.t['plain']
        self.job=self.rendered=None
        self.speech_cache.clear()
        self.on_results=False
        self.build()

    def invalidate(self):
        self.stop()
        self.rendered=None
        self.savewav.setEnabled(False)
        self.preview.setEnabled(False)
        self.status.hide()
        if self.job.get('plain'):self.plain_timing()

    def voice_label(self,key):
        if key is None:return self.t['pick_voice']
        if isinstance(key,str):return '★ '+self.profiles[key].name
        if key in self.references:return self.references[key].name+' · '+self.t[engine.voice_pack.category(key)]
        return engine.voice_name(key)+' · '+self.t['female' if key%2==0 else 'male']

    def voice_button_label(self,key):
        return self.t['pick_voice']+'   ·   '+self.voice_label(key)

    def pick_voice(self,index=None):
        from .voice_dialog import VoicePicker
        self.stop()
        current=self.primary_voice if index is None else self.voices[index]
        picker=VoicePicker(self,current,index is None)
        self.picker=picker
        def apply():
            choice=picker.selected
            if self.fidelity!=picker.quality.isChecked():
                self.fidelity=picker.quality.isChecked()
                self.rendered=None
            if index is None:
                self.primary_voice=choice
                self.first_selected=True
                self.dst=picker.target.currentData()
                self.target.setCurrentIndex(self.target.findData(self.dst))
                self.voice_button.setText(self.voice_button_label(choice))
            else:
                self.set_voice(index,choice)
                if index==0:
                    self.primary_voice=choice
                    self.first_selected=True
                self.voice_buttons[index].setText(self.voice_label(choice))
        picker.accepted.connect(apply)
        picker.open()

    def manage_voices(self):
        from .voice_dialog import Voices
        self.stop()
        self.voice_dialog=Voices(self)
        self.voice_dialog.open()

    def reload_voices(self):
        self.speech_cache.clear()
        if isinstance(self.primary_voice,str) and self.primary_voice not in self.profiles:
            self.primary_voice=10
            self.first_selected=False
        if not self.job:
            self.build()
            return
        self.sync()
        default=self.assign_voices(len(self.voices))
        for i,k in enumerate(self.voices):
            if isinstance(k,str) and k not in self.profiles:
                self.voices[i]=default[i]
                self.rendered=None
        self.build()

    def chosen(self,index):
        key=self.voices[index]
        voice=self.profiles[key] if isinstance(key,str) else self.references.get(key,key)
        return engine.quality_voice(voice,self.fidelity)

    def sound_controls(self):
        t=self.t
        def control(key,low,high,step,default,decimals,suffix):
            spin=QDoubleSpinBox()
            spin.setAccessibleName(t[key])
            spin.setDecimals(decimals)
            spin.setRange(low,high)
            spin.setSingleStep(step)
            spin.setSuffix(' '+suffix)
            spin.setValue(self.job.get(key,default))
            spin.setKeyboardTracking(False)
            spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            spin.setAlignment(CENTER)
            spin.setToolTip(t['speed_hint'])
            spin.valueChanged.connect(self.sound_changed)
            return spin
        self.speed=control('speed',.50,2.,.05,1.,2,'×')
        self.pitch=control('pitch',-12.,12.,.5,0.,1,t['pitch_unit'])
        self.reset_sound=btn(t['reset'],self.reset_adjustments,'tint')
        self.reset_sound.setEnabled(self.speed.value()!=1 or self.pitch.value()!=0)
        def stepper(spin):
            minus,plus=btn('−',spin.stepDown,'tint'),btn('+',spin.stepUp,'tint')
            for button in (minus,plus):
                button.setFixedSize(27,34)
                button.setAutoRepeat(True)
                button.setAccessibleName(spin.accessibleName()+' '+button.text())
                button.setStyleSheet('QPushButton#tint{padding:0;font-size:18px;border-radius:7px}')
            layout=row(minus,spin,plus)
            layout.setSpacing(3)
            return layout
        self.main.addLayout(row(label(t['speed'],'bold'),stepper(self.speed),
                                label(t['pitch'],'bold'),stepper(self.pitch),None,self.reset_sound))

    def sound_changed(self):
        speed,pitch=self.speed.value(),self.pitch.value()
        self.job.update(speed=speed,pitch=pitch)
        self.reset_sound.setEnabled(speed!=1 or pitch!=0)
        self.stop()
        self.invalidate()

    def reset_adjustments(self):
        self.speed.setValue(1.)
        self.pitch.setValue(0.)

    def editor(self):
        t=self.t
        job=self.job
        plain=job.get('plain',False)
        same=base_language(job['src'])==base_language(job['dst'])
        read_as_is=plain and same
        languages=AUDIO_NAMES[job['dst']] if read_as_is else AUDIO_NAMES[job['src']]+' → '+AUDIO_NAMES[job['dst']]
        options=self.offers_options()
        self.options_button=btn('‹  '+t['result_options' if options else 'back'],self.show_options if options else self.back)
        self.main.addLayout(row(self.options_button,label(t['write_text' if plain else 'review'],'heading'),None,
            label(languages,'bold')))
        if plain:
            self.timing_hint=label(t['text_ready'],'muted')
            self.main.addWidget(self.timing_hint)
        elif same and not job.get('srt'):self.main.addWidget(label(t['same'],'muted'))
        voices=QWidget()
        strip=QHBoxLayout(voices)
        strip.setContentsMargins(0,0,0,0)
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(109)
        scroll.setWidget(voices)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.voice_scroll=scroll
        self.main.addWidget(scroll)
        self.voice_buttons=[]
        for i,v in enumerate(self.voices):
            pane,layout=panel('card',9)
            layout.setSpacing(5)
            name=next((g.get('name') for g in job['segments'] if g['speaker']==i and g.get('name')),None)
            layout.addWidget(label(t['person']+' '+str(i+1)+(' · '+name if name else ''),'bold'))
            sel=btn(self.voice_label(v),lambda index=i:self.pick_voice(index))
            sel.setAccessibleName(t['pick_voice']+' '+str(i+1))
            self.voice_buttons.append(sel)
            layout.addLayout(row(sel,btn('▶ '+t['sample'],lambda index=i:self.test_voice(index),'tint')))
            strip.addWidget(pane)
        add=btn('+ '+t['add'],self.add_person)
        add.setEnabled(len(self.voices)<55)
        strip.addWidget(add)
        strip.addStretch()
        self.sound_controls()
        self.table=QTableWidget(len(job['segments']),6)
        table=self.table
        table.setHorizontalHeaderLabels(['▶︎',t['person'],t['start'],t['end'],t['original'],t['plain' if read_as_is else 'translation']])
        table.setColumnHidden(4,read_as_is)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.verticalHeader().setDefaultSectionSize(82)
        table.setAlternatingRowColors(True)
        for i,size in enumerate([48,85,81,81]):table.setColumnWidth(i,size)
        for i in [4,5]:table.horizontalHeader().setSectionResizeMode(i,QHeaderView.ResizeMode.Stretch)
        for i,g in enumerate(job['segments']):
            table.setCellWidget(i,0,btn('▶︎',lambda n=i:self.hear(n),'tint'))
            person=combo({n:str(n+1) for n in range(len(self.voices))},g['speaker'])
            person.currentIndexChanged.connect(self.invalidate)
            table.setCellWidget(i,1,person)
            for col,k in enumerate(['start','end','text','translation'],2):
                clock=plain and k in ('start','end')
                item=QTableWidgetItem(f'{g[k]:.3f}' if clock else str(g[k]))
                if k=='text' or clock:item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                table.setItem(i,col,item)
        table.itemChanged.connect(self.invalidate)
        table.selectRow(0)
        self.main.addWidget(table,1)
        self.main.addLayout(row(btn(t['split'],self.split),btn(t['merge'],self.merge),None,btn('■ '+t['stop'],self.stop)))
        self.preview=btn('▶︎ '+t['play'],self.listen_result)
        self.savewav=btn(t['save']+' WAV · HQ',lambda:self.export('wav'))
        self.preview.setEnabled(bool(self.rendered))
        self.savewav.setToolTip('Stereo · 48 kHz · 24-bit PCM')
        self.savewav.setEnabled(bool(self.rendered))
        self.text_menu=combo({'':t['audio_only'],**formats(t)},self.text_ext)
        self.text_menu.setAccessibleName(t['text_format'])
        self.text_menu.currentIndexChanged.connect(self.choose_text)
        self.view_text=btn(t['view_text'],self.show_text,'tint')
        if plain:self.plain_timing()
        self.main.addLayout(row(label(t['text_format'],'bold'),self.text_menu,None,self.view_text))
        self.main.addLayout(row(btn(t['generate'],self.generate,'primary'),self.preview,None,self.savewav))

    def plain_timing(self):
        # A plain-text project only has meaningful timestamps after synthesis.
        ready=bool(self.rendered)
        for col in (2,3):self.table.setColumnHidden(col,not ready)
        self.timing_hint.setVisible(not ready)
        self.view_text.setEnabled(ready)

    def choose_text(self):
        self.text_ext=self.text_menu.currentData()

    def transcript_job(self):
        # Source clocks remain editable in their original units. Plain narration
        # already has the final output clock measured from the synthesized WAV.
        job=self.job
        speed=job.get('speed',1.)
        if job.get('plain') or speed==1:return job
        return dict(job,duration=job['duration']/speed,segments=[
            dict(g,start=g['start']/speed,end=g['end']/speed) for g in job['segments']])

    def show_text(self,ext=None):
        ext=ext or self.text_ext or ('srt' if self.job.get('srt') else 'txt')
        if not self.validate():return
        if self.job.get('plain') and not self.rendered and ext!='txt':
            self.generate(lambda:self.show_text(ext))
            return
        self.stop()
        self.transcript_dialog=TranscriptDialog(self,ext)
        self.transcript_dialog.open()

    def set_voice(self,index,n):
        self.voices[index]=n
        self.invalidate()

    def test_voice(self,i):
        if self.voices[i] is None:
            self.pick_voice(i)
            return
        voice=self.chosen(i)
        speed,pitch=self.speed.value(),self.pitch.value()
        def sample():
            audio,rate=engine.preview_voice(self.dst,voice)
            if speed!=1 or pitch!=0:audio=engine.adjust_audio(audio,rate,speed,pitch)
            return audio,rate
        self.background(sample,lambda pair:self.play(*pair),detail=self.voice_label(self.voices[i]))

    def sync(self):
        if self.table is None:return
        for i,g in enumerate(self.job['segments']):
            g['speaker']=self.table.cellWidget(i,1).currentData()
            g['translation']=self.table.item(i,5).text().strip()
            if self.job.get('plain'):continue
            for col,k in [(2,'start'),(3,'end')]:
                try:g[k]=float(self.table.item(i,col).text().replace(',','.'))
                except ValueError:g[k]=-1

    def validate(self):
        self.sync()
        for i,g in enumerate(self.job['segments']):
            plain=self.job.get('plain',False)
            valid=0<len(g['translation'])<=550
            if plain:
                valid=valid and any(c.isalnum() for c in g['translation'])
            else:
                valid=valid and 0<=g['start']<g['end']<=self.job['duration'] and g['end']-g['start']>=.049999
            if not valid:
                if self.on_results:self.open_editor()
                self.table.selectRow(i)
                self.warn(self.t['text_line_error' if plain else 'invalid']+' (#%d)'%(i+1))
                return False
        return True

    def voices_ready(self,rows):
        for g in rows:
            i=g['speaker']
            if self.voices[i] is None:
                if self.on_results:self.open_editor()
                self.voice_scroll.ensureWidgetVisible(self.voice_buttons[i])
                self.warn(self.t['person']+' '+str(i+1)+' · '+self.t['choose_unmatched'])
                return False
        return True

    def render_job(self,rows,duration):
        return SimpleNamespace(duration=duration,dst=self.dst,cache=self.speech_cache,
            speed=self.job.get('speed',1.),pitch=self.job.get('pitch',0.),
            segments=[SimpleNamespace(**g,voice=self.chosen(g['speaker'])) for g in rows])

    def hear(self,n):
        self.table.selectRow(n)
        if self.rendered:
            g=self.transcript_job()['segments'][n]
            self.play_wav(self.rendered,g['start'],g['end'])
            return
        plain=self.job.get('plain',False)
        if plain or self.job.get('srt') or self.speed.value()!=1 or self.pitch.value()!=0:
            if not self.validate():return
            g=self.job['segments'][n]
            if not self.voices_ready([g]):return
            duration=g['end']-g['start']
            job=self.render_job([dict(g,start=0.,end=duration)],duration)
            render=engine.render_plain if plain else engine.render
            self.background(lambda:render(job)[0],self.play_wav)
            return
        self.sync()
        g=self.job['segments'][n]
        if 0<=g['start']<g['end']<=self.job['duration']:
            self.play(self.audio[round(16000*g['start']):round(16000*g['end'])],16000)

    def add_person(self):
        if len(self.voices)>=55:return
        self.sync()
        pool=[k for k in self.voice_pool() if k not in engine.voice_pack.CHILD_KEYS]
        self.voices.append(next((k for k in pool if k not in self.voices),pool[len(self.voices)%len(pool)]))
        self.build()

    def split(self):
        if not self.validate():return
        n=self.table.currentRow()
        if n<0:return
        g=self.job['segments'][n]
        if not self.job.get('plain') and g['end']-g['start']<.12:return
        mid=round((g['start']+g['end'])/2,3)
        a,b=dict(g,end=mid),dict(g,start=mid)
        for k in ['translation','text']:
            s=g[k]
            pos=min((i for i,c in enumerate(s) if c.isspace()),key=lambda i:abs(i-len(s)/2),default=len(s)//2)
            a[k],b[k]=s[:pos].strip(),s[pos:].strip()
            if self.job.get('plain') and not all(any(c.isalnum() for c in part) for part in (a[k],b[k])):return
        self.job['segments'][n:n+1]=[a,b]
        self.rendered=None
        self.build()
        self.table.selectRow(n+1)

    def merge(self):
        self.sync()
        n=self.table.currentRow()
        if n<1:return
        g=self.job['segments'][n]
        prev=self.job['segments'][n-1]
        if self.job.get('plain') and len(prev['translation'])+1+len(g['translation'])>550:
            self.warn(self.t['text_line_error'])
            return
        self.job['segments'].pop(n)
        prev['end']=g['end']
        for k in ['translation','text']:prev[k]+=' '+g[k]
        self.rendered=None
        self.build()
        self.table.selectRow(n-1)

    def generate(self,after=None):
        if not self.validate() or not self.voices_ready(self.job['segments']):return
        job=self.render_job(self.job['segments'],self.job['duration'])
        plain=self.job.get('plain',False)
        def ready(result):
            if plain:
                self.rendered,times=result
                with wave.open(io.BytesIO(self.rendered)) as w:
                    self.job['duration']=w.getnframes()/w.getframerate()
                if self.table is not None:self.table.blockSignals(True)
                try:
                    for i,(g,(start,end)) in enumerate(zip(self.job['segments'],times,strict=True)):
                        g['start'],g['end']=start,end
                        if self.table is not None:
                            self.table.item(i,2).setText(f'{start:.3f}')
                            self.table.item(i,3).setText(f'{end:.3f}')
                finally:
                    if self.table is not None:self.table.blockSignals(False)
                if not self.on_results:self.plain_timing()
                fast=[]
            else:self.rendered,fast=result
            if self.on_results:self.results.refresh()
            self.preview.setEnabled(True)
            self.savewav.setEnabled(True)
            if fast:
                self.status.setText(self.t['fast']+' · '+', '.join(map(str,fast)))
                self.status.show()
            if after is not None:after()
            elif self.text_ext and not self.on_results:self.show_text()
        self.background(lambda:engine.render_plain(job) if plain else engine.render(job),ready)

    def listen_result(self):
        if not self.toggle_playback(self.preview):
            self.play_wav(self.rendered,button=self.preview)

    def play_wav(self,raw,start=0,end=None,*,button=None):
        with wave.open(io.BytesIO(raw)) as w:
            stride=w.getnchannels()*w.getsampwidth()
            data=memoryview(raw)[-w.getnframes()*stride:]
            low=round(start*w.getframerate())*stride
            high=round(end*w.getframerate())*stride if end is not None else len(data)
            self.play(data[low:high],w.getframerate(),
                      channels=w.getnchannels(),width=w.getsampwidth(),button=button)

    def export_stem(self):
        return 'Voiceland-'+('BD' if self.dst=='bn' else self.dst)

    def export(self,ext):
        if not self.validate():return
        path=self.save_path(self.export_stem(),ext)
        if not path:return
        # Ask for the destination before any potentially long synthesis.
        if not self.rendered and (ext=='wav' or (self.job.get('plain') and ext!='txt')):
            self.generate(lambda:self.save_export(ext,path))
        else:self.save_export(ext,path)

    def save_export(self,ext,path):
        if ext=='wav':
            data=self.rendered
            save=lambda:save_audio(path,rendered=data)
        else:
            job,t=self.transcript_job(),self.t
            save=lambda:write_transcript(path,ext,transcript(job,ext,t),t['transcript'])
        def saved(_):
            self.status.setText('✓  '+self.status.fontMetrics().elidedText(
                path.name,Qt.TextElideMode.ElideMiddle,max(180,self.status.width()-54)))
            self.status.setToolTip(str(path))
            self.status.show()
        self.background(save,saved,stage='saving')

    def clear_previews(self):
        acceleration.shutdown()
        self.speech_cache.clear()
        engine.clear_preview_cache(self.data)
        casting.clear_cache()

    def closeEvent(self,event):
        if self.worker or any(getattr(d,'worker',None) for d in self.findChildren(QDialog)):
            event.ignore()
            return
        if self.capture:self.release_input()
        self.stop()
        self.clear_previews()
        self.work_files.close()
        event.accept()

def create(data,updater=None):
    acceleration.configure(data)
    app=QApplication.instance() or QApplication([])
    app.setApplicationName('Voiceland')
    app.setStyle('Fusion')
    QFontDatabase.addApplicationFont(str(ASSETS/'dm.ttf'))
    for path in (ASSETS/'fonts').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(path))
    QDir.addSearchPath('assets',str(ASSETS))
    try:dark=(Path(data)/'theme.txt').read_bytes().strip()==b'dark'
    except OSError:dark=False
    theme.apply(dark)
    window=Window(data,updater)
    # Application quit and OS session shutdown can bypass closeEvent.
    app.aboutToQuit.connect(window.clear_previews)
    app.aboutToQuit.connect(window.work_files.close)
    window.show()
    return app,window

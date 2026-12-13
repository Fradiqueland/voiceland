"""Private voice samples and saved profiles, independent of the current project."""
from pathlib import Path
import time
import numpy as np
from PySide6.QtWidgets import QDialog,QLineEdit,QCheckBox,QFileDialog,QMessageBox
from PySide6.QtCore import QTimer
from . import cloning,engine
from .desktop import InputDialog, Worker, btn, label, panel, row, combo, FILTER, QVBoxLayout, Qt, read_import
from .recording import open_capture
from .activity import ActivityBar
from .languages import PREVIEW

class Voices(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.owner=parent
        self.t=t=parent.t
        self.setWindowTitle(t['clone']+' · Voiceland')
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setMinimumWidth(555)
        self.setMaximumWidth(750)
        self.sample=self.worker=self.capture=None
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.dirty=False
        layout=QVBoxLayout(self)
        layout.setContentsMargins(23,20,23,20)
        layout.setSpacing(12)
        layout.addWidget(label(t['clone'],'heading'))
        layout.addWidget(label(t['reference'],'muted'))
        layout.addWidget(label(t['import_copy']+' '+str(parent.uploads),'muted'))
        self.pick=btn(t['open'],self.choose)
        self.record=btn(t['record'],self.recording)
        self.current=btn(t['current'],lambda:self.use(parent.audio,parent.filename))
        self.current.setVisible(parent.audio is not None)
        layout.addLayout(row(self.pick,self.record,self.current,None))
        self.note=label('','status')
        self.listen=btn('▶  '+t['play'],self.play_sample,'tint')
        self.pause_record=btn('Ⅱ  '+t['pause'],self.toggle_record_pause,'tint')
        layout.addLayout(row(self.note,None,self.pause_record,self.listen))
        self.name=QLineEdit()
        self.name.setMaxLength(32)
        self.name.setPlaceholderText(t['voice_name'])
        self.name.setAccessibleName(t['voice_name'])
        self.name.setObjectName('profileName')
        self.consent=QCheckBox(t['consent'])
        self.create=btn(t['create_voice'],self.create_profile,'primary')
        self.consent.toggled.connect(self.update_buttons)
        self.name.textChanged.connect(self.update_buttons)
        layout.addLayout(row(self.name,self.create))
        layout.addWidget(self.consent)
        self.retain=QCheckBox(t['retain_voice'])
        layout.addWidget(self.retain)
        self.download=label(t['voice_download'],'muted')
        layout.addWidget(self.download)
        saved,box=panel('drop',14)
        box.addWidget(label(t['mine'],'bold'))
        self.menu=combo({},None)
        self.menu.currentIndexChanged.connect(lambda _:self.owner.stop())
        self.preview=btn('▶  '+t['play'],self.play_profile,'tint')
        self.remove=btn(t['remove_voice'],self.delete_profile,'link')
        box.addLayout(row(self.menu,self.preview,self.remove))
        box.addWidget(label(t['local_voice'],'muted'))
        self.saved=saved
        layout.addWidget(saved)
        self.back=btn(t['back'],self.reject)
        self.progress=label('','status')
        self.bar=ActivityBar(self.progress)
        layout.addWidget(self.bar)
        footer=row(self.progress,self.back)
        footer.setStretch(0,1)
        layout.addLayout(footer)
        for button in [self.pick,self.record,self.current,self.create,self.remove,self.preview,self.back,self.listen,self.pause_record]:
            button.setAutoDefault(False)
        self.refresh()

    def refresh(self,key=None):
        self.menu.clear()
        for v in sorted(self.owner.profiles.values(),key=lambda x:x.name.casefold()):
            self.menu.addItem(v.name,v.key)
        if key:self.menu.setCurrentIndex(self.menu.findData(key))
        self.saved.setVisible(bool(self.owner.profiles))
        self.note.setVisible(self.sample is not None or self.capture is not None)
        self.download.setVisible(not all((engine.ROOT/'openvoice'/f).exists() for f in cloning.FILES))
        self.update_buttons()

    def update_buttons(self,*_):
        active=self.capture is not None
        for button in (self.pick,self.current,self.saved,self.name,self.consent):
            button.setEnabled(not active)
        self.note.setMinimumWidth(160 if active else 380)
        self.note.setVisible(self.sample is not None or active)
        self.pause_record.setVisible(active)
        self.listen.setVisible(self.sample is not None and not active)
        self.create.setEnabled(bool(self.sample is not None and not active and
                                    self.consent.isChecked() and self.name.text().strip()))

    def warn(self,key):
        QMessageBox.warning(self,self.t['clone'],self.t[key])

    def use(self,audio,title):
        self.owner.stop()
        self.sample=audio
        self.consent.setChecked(False)
        self.note.setText(title.split('   ·   ')[0][:42]+'  ·  %.1f s'%(len(audio)/16000))
        self.update_buttons()

    def play_sample(self):
        if self.worker or self.capture or self.sample is None:return
        if not self.owner.toggle_playback(self.listen):
            self.owner.play(self.sample,16000,button=self.listen)

    def start_job(self,fn,done):
        if self.worker or self.capture:return
        self.owner.stop()
        self.bar.begin(self.t['busy'])
        self.setEnabled(False)
        self.worker=Worker(fn)
        self.worker.progress.connect(self.progress_changed)
        self.callback=done
        self.worker.done.connect(self.completed)
        self.worker.start()

    def progress_changed(self,stage,done,total):
        self.bar.advance(self.t[stage],done,total,counts=stage!='copying')

    def completed(self,result,error):
        self.worker.wait()
        self.worker.deleteLater()
        self.worker=None
        self.setEnabled(True)
        self.bar.finish()
        self.owner.refresh_acceleration()
        if error:
            self.warn('unfinished' if isinstance(error,engine.chatter.Unfinished) else 'sample_error' if isinstance(error,(engine.UserError,cloning.SampleError)) else 'voice_error')
        else:
            self.callback(result)

    def choose(self):
        self.owner.stop()
        if not self.owner.ensure_folder():return
        path,_=QFileDialog.getOpenFileName(self,self.t['open'],str(self.owner.uploads),FILTER.replace(', SRT','').replace('*.srt *.SRT ',''))
        if not path:return
        self.load(Path(path))

    def load(self,path):
        def ready(result):
            audio,name,copied,_=result
            self.use(audio,name)
            if not copied:self.warn('copy_failed')
        folder=None if path.parent==self.owner.generated else self.owner.uploads
        self.start_job(lambda:read_import(path,folder,work=self.owner.work_files),ready)

    def recording(self):
        self.owner.stop()
        if self.capture:
            self.finish()
        else:
            self.devices=InputDialog(self)
            self.devices.open()

    def start_recording(self,source):
        if self.capture:return False
        self.owner.stop()
        self.capture,self.buffer=open_capture(source,30)
        if not self.capture:return False
        self.last=time.monotonic()
        self.count=0
        self.record.setText('■  '+self.t['stop'])
        self.pause_record.setText('Ⅱ  '+self.t['pause'])
        self.note.setText('●  0:00 / 0:30')
        self.bar.position(0,30*32000,self.t['record'])
        self.update_buttons()
        self.timer.start(200)
        return True

    def toggle_record_pause(self):
        if self.capture is None:return
        if not self.capture.toggle_pause():
            self.finish(True)
            return
        self.count=len(self.buffer)
        self.bar.position(self.count,30*32000,self.t['record'])
        if self.count>=30*32000:
            self.finish()
            return
        if self.capture.paused:
            self.timer.stop()
            self.pause_record.setText('▶  '+self.t['resume'])
            self.note.setText('Ⅱ  0:%02d / 0:30'%(self.count//32000))
        else:
            self.last=time.monotonic()
            self.pause_record.setText('Ⅱ  '+self.t['pause'])
            self.note.setText('●  0:%02d / 0:30'%(self.count//32000))
            self.timer.start(200)

    def tick(self):
        if self.capture is None or self.capture.paused:return
        count=len(self.buffer)
        self.bar.position(count,30*32000,self.t['record'])
        if count!=self.count:
            self.count=count
            self.last=time.monotonic()
        elif time.monotonic()-self.last>4:
            self.finish(True)
            return
        self.note.setText('●  0:%02d / 0:30'%(count//32000))
        if count>=30*32000:self.finish()

    def finish(self,lost=False):
        self.stop_capture()
        self.record.setText(self.t['record'])
        audio=np.frombuffer(self.buffer,dtype='<i2').astype('float32')/32768
        self.buffer=None
        self.use(audio,self.t['record'])
        if lost:self.warn('lost')

    def stop_capture(self):
        self.timer.stop()
        if self.capture:
            self.bar.hide()
            self.capture.close()
            self.capture=None

    def create_profile(self):
        if not self.create.isEnabled() or not self.consent.isChecked():return
        name=self.name.text().strip()
        if any(v.name.casefold()==name.casefold() for v in self.owner.profiles.values()):
            self.warn('duplicate')
            return
        retain=self.retain.isChecked()
        def make():
            v=cloning.profile(engine.ROOT,self.sample,name,keep_prompt=retain)
            cloning.save(self.owner.profiles_dir,v)
            return v
        def added(v):
            self.owner.profiles[v.key]=v
            self.dirty=True
            self.sample=None
            self.name.clear()
            self.note.clear()
            self.consent.setChecked(False)
            self.retain.setChecked(False)
            self.refresh(v.key)
        self.start_job(make,added)

    def play_profile(self):
        if self.worker or self.capture:return
        voice=self.owner.profiles.get(self.menu.currentData())
        if voice is None or self.owner.toggle_playback(self.preview):return
        lang=self.owner.dst
        voice=engine.quality_voice(voice,self.owner.fidelity)
        self.start_job(lambda:engine.preview_voice(lang,voice),
                       lambda pair:self.owner.play(*pair,button=self.preview))

    def delete_profile(self):
        self.owner.stop()
        key=self.menu.currentData()
        name=self.owner.profiles[key].name
        if QMessageBox.question(self,self.t['remove_voice'],self.t['remove_voice']+' «'+name+'»?',
              QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:return
        try:
            for folder in (self.owner.legacy_profiles,self.owner.profiles_dir):
                (folder/(key+'.json')).unlink(missing_ok=True)
        except OSError:
            self.warn('voice_error')
            return
        self.owner.profiles.pop(key)
        engine.chatter._prompt.cache_clear()
        self.dirty=True
        self.refresh()

    def done(self,result):
        if self.worker:return
        self.stop_capture()
        self.owner.stop()
        self.sample=None
        self.buffer=None
        if self.dirty:self.owner.reload_voices()
        super().done(result)

    def closeEvent(self,event):
        if self.worker:
            event.ignore()
            return
        super().closeEvent(event)


_VOICES = dict(en='Voices',pt='Vozes',es='Voces',fr='Voix',hi='आवाज़ें',
               ar='أصوات',zh='声音',bn='কণ্ঠ',ru='Голоса',id='Suara')

def _voice_pages(parent):
    """Keep the original tabs and stable reference slots, even with partial packs."""
    for first,title in ((10,'classic'),(20,'expressive')):
        yield parent.t[title],list(range(first,first+10))
    count=20
    for first in range(30,engine.voice_pack.CHILD_KEYS.start,10):
        keys=[key for key in range(first,first+10) if key in parent.references]
        if not keys:continue
        if len(keys)==1:
            title=f"{parent.t['voice']} {count+1}"
        else:
            numbers=f'{count+1}–{count+len(keys)}'
            if parent.lang=='ar':numbers='\u2066'+numbers+'\u2069'
            title=f"{_VOICES[parent.lang]} {numbers}"
        count+=len(keys)
        yield title,keys
    children=[key for key in engine.voice_pack.CHILD_KEYS if key in parent.references]
    if children:yield parent.t['child'],children


class VoicePicker(QDialog):
    """One local preview button per voice, independent of the target language."""
    def __init__(self,parent,current,choose_language,*,draft=None):
        from PySide6.QtWidgets import QRadioButton,QButtonGroup,QGridLayout,QPushButton,QTabWidget,QWidget
        from .desktop import language_combo
        from .languages import TARGETS
        # A text draft owns its modal picker, while the window owns playback
        # and the voice library. Only reviewing the draft commits its settings.
        super().__init__(draft if draft is not None else parent)
        self.owner=parent
        self.preview_language=draft.target.currentData() if draft is not None else parent.dst
        fidelity=draft.fidelity if draft is not None else parent.fidelity
        self.t=t=parent.t
        self.selected=current
        self.worker=None
        self.target=None
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle('Voiceland · '+t['pick_voice'])
        self.setMinimumWidth(710)
        main=QVBoxLayout(self)
        main.setContentsMargins(22,14,22,14)
        main.setSpacing(7)
        # The Arabic font has taller line metrics. Keep the footer visible on 720p.
        if parent.lang=='ar':
            main.setSpacing(5)
            self.setStyleSheet('QPushButton#tint{padding:4px 6px} '
                               'QPushButton#primary,QPushButton{padding:6px 13px} '
                               'QComboBox{padding:6px 22px 6px 13px}')
        self.phrase=label('','muted',True)
        header=row(label(t['pick_voice'],'heading'),self.phrase)
        header.setStretch(1,1)
        main.addLayout(header)
        self.group=QButtonGroup(self)
        self.buttons={}
        self.demos={}
        self.tabs=QTabWidget(self)
        self.tabs.setObjectName('voiceTabs')
        for title,keys in _voice_pages(parent):
            tab=QWidget()
            grid=QGridLayout(tab)
            grid.setHorizontalSpacing(12)
            child_page=keys[0] in engine.voice_pack.CHILD_KEYS
            if child_page:
                # Style references have no gender. Balance by count, not key parity.
                half=(len(keys)+1)//2
                groups=(keys[:half],keys[half:])
                grid.addWidget(label(t['child_hint'],'muted',True),0,0,1,2)
                grid.setRowStretch(1,1)
            else:
                groups=([key for key in keys if key%2==i] for i in (0,1))
            for column,group in enumerate(groups):
                if not group:continue
                section=t['child'] if child_page else t[('female','male')[column]]
                pane,layout=panel('drop',12)
                layout.setSpacing(5)
                layout.setAlignment(Qt.AlignmentFlag.AlignTop)
                if not child_page:layout.addWidget(label(section,'bold'))
                for key in group:
                    reference=parent.references.get(key)
                    name=reference.name if reference else engine.voice_name(key)
                    if not reference and key>=20:
                        style='elder' if key==23 else engine.natural.STYLES[key-20]
                        name+=' · '+t[style]
                    radio=QRadioButton(name)
                    radio.setAccessibleName(name+' · '+section)
                    self.group.addButton(radio,key)
                    self.buttons[key]=radio
                    radio.setChecked(key==current)
                    demo=btn('▶  '+t['sample'],lambda k=key:self.preview(k),'tint')
                    demo.setAccessibleName(t['sample']+' · '+name)
                    self.demos[key]=demo
                    layout.addLayout(row(radio,None,demo))
                grid.setColumnStretch(column,1)
                grid.addWidget(pane,int(child_page),column)
            self.tabs.addTab(tab,title)
            if current in keys:self.tabs.setCurrentWidget(tab)
        padding=4 if self.tabs.count()>5 else 10
        self.tabs.tabBar().setStyleSheet(f'QTabBar::tab{{padding:7px {padding}px}}')
        main.addWidget(self.tabs)
        self.group.idClicked.connect(self.select)
        self.custom=None
        if parent.profiles:
            self.custom=combo({None:'—',**{k:v.name for k,v in parent.profiles.items()}},current if isinstance(current,str) else None)
            self.custom.currentIndexChanged.connect(self.choose_profile)
            self.custom_demo=btn('▶  '+t['sample'],lambda:self.preview(self.custom.currentData()),'tint')
            self.custom_demo.setEnabled(isinstance(current,str))
            main.addLayout(row(label(t['mine'],'bold'),self.custom,self.custom_demo))
        if choose_language:
            self.target=language_combo(TARGETS,parent.dst)
            self.target.currentIndexChanged.connect(self.update_phrase)
            main.addLayout(row(label(t['dst'],'bold'),self.target))
        self.update_phrase()
        self.quality=QCheckBox(t['fidelity'])
        self.quality.setChecked(fidelity and engine.reference_models.present(engine.ROOT))
        self.detail=label('','muted')
        quality_row=row(self.quality,self.detail)
        quality_row.setStretch(1,1)
        main.addLayout(quality_row)
        self.speed_hint=label(t['gpu_speed'],'muted')
        main.addWidget(self.speed_hint)
        self.quality.toggled.connect(self.describe_quality)
        if self.target:self.target.currentIndexChanged.connect(self.describe_quality)
        self.describe_quality()
        self.notice=label('','status',True)
        self.bar=ActivityBar(self.notice)
        main.addWidget(self.bar)
        self.apply=btn(t['use_voice'],self.accept,'primary')
        self.apply.setEnabled(self.selected is not None)
        footer=row(btn(t['back'],self.reject),self.notice,self.apply)
        footer.setStretch(1,1)
        main.addLayout(footer)
        for button in self.findChildren(QPushButton):button.setAutoDefault(False)

    def update_phrase(self):
        if self.target:self.preview_language=self.target.currentData()
        self.phrase.setText(PREVIEW[self.preview_language])
        self.owner.stop()

    def describe_quality(self):
        lang=self.preview_language
        present=engine.reference_models.present(engine.ROOT)
        self.quality.setEnabled(present)
        profile=self.owner.profiles.get(self.selected)
        if not present:
            self.detail.setText(self.t['model_hint'])
        elif self.quality.isChecked() and profile and not profile.prompt:
            self.detail.setText(self.t['no_prompt'])
        elif self.quality.isChecked() and lang in engine.CODEC_LANGS:
            self.detail.setText(self.t['codec_hint'])
        elif self.quality.isChecked():
            self.detail.setText(self.t['fidelity_hint'])
        else:self.detail.setText(self.t['fast_hint'])
        self.owner.stop()

    def select(self,key):
        self.selected=key
        self.apply.setEnabled(True)
        if self.custom:self.custom.setCurrentIndex(0)
        self.describe_quality()

    def choose_profile(self):
        key=self.custom.currentData()
        self.custom_demo.setEnabled(bool(key))
        if key:
            self.group.setExclusive(False)
            for button in self.buttons.values():button.setChecked(False)
            self.group.setExclusive(True)
            self.selected=key
        elif isinstance(self.selected,str):
            self.selected=None
        self.apply.setEnabled(self.selected is not None)
        self.describe_quality()

    def preview(self,key):
        if self.worker or key is None:return
        self.owner.stop()
        lang=self.preview_language
        voice=self.owner.profiles[key] if isinstance(key,str) else self.owner.references.get(key,key)
        voice=engine.quality_voice(voice,self.quality.isChecked())
        name=voice.name if hasattr(voice,'name') else engine.voice_name(key)
        self.preview_message=self.t['busy']+'  ·  '+name
        self.bar.begin(self.preview_message)
        self.setEnabled(False)
        self.worker=Worker(lambda:engine.preview_voice(lang,voice))
        self.worker.progress.connect(self.preview_progress)
        self.worker.done.connect(self.play_result)
        self.worker.start()

    def preview_progress(self,stage,done,total):
        if self.worker:
            message=self.preview_message if stage=='dubbing' else self.t[stage]
            self.bar.advance(message,done,total,counts=False)

    def play_result(self,result,error):
        self.worker.wait()
        self.worker.deleteLater()
        self.worker=None
        self.setEnabled(True)
        self.bar.finish()
        self.owner.refresh_acceleration()
        if error:QMessageBox.warning(self,'Voiceland',self.t['unfinished' if isinstance(error,engine.chatter.Unfinished) else 'voice_error'])
        else:self.owner.play(*result)

    def done(self,result):
        if self.worker:return
        self.owner.stop()
        super().done(result)

    def closeEvent(self,event):
        if self.worker:event.ignore()
        else:super().closeEvent(event)

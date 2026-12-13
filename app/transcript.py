"""Local transcript previews and exports made from the same edited segments."""
from bisect import bisect_right
from threading import Lock
import wave
import miniaudio
import csv
from html import escape
import io
import re

from PySide6.QtCore import QBuffer, QIODevice, QSaveFile, Qt, QTimer
from PySide6.QtGui import QPageSize, QPdfWriter, QTextDocument, QColor, QTextCursor, QTextCharFormat, QTextFormat
from PySide6.QtWidgets import (QApplication,QComboBox,QDialog,QHBoxLayout,QLabel,
    QMessageBox,QPushButton,QTextEdit,QVBoxLayout,QTextBrowser,QCheckBox,QWidget)
from .languages import AUDIO_NAMES
from .activity import ActivityBar


def formats(t):
    return {'txt':t['plain']+' (.txt)','srt':t['captions']+' (.srt)',
            'md':'Markdown (.md)','pdf':'PDF (.pdf)','csv':'CSV (.csv)'}


def stamp(t):
    m,ms=divmod(round(t*1000),60000)
    return '%02d:%02d:%02d,%03d'%(m//60,m%60,ms//1000,ms%1000)


def subtitles(segments):
    return ''.join(f"{i}\n{stamp(g['start'])} --> {stamp(g['end'])}\n{g['translation']}\n\n"
                   for i,g in enumerate(sorted(segments,key=lambda g:g['start']),1))


def markdown_text(text):
    return re.sub(r'([\\`*_{}\[\]()<>#!|~])',r'\\\1',text).replace('\n','  \n')


def csv_cell(text):
    # Prevent imported subtitle text from executing as a spreadsheet formula.
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) else text


def transcript(job,ext,t):
    rows=sorted(job['segments'],key=lambda g:g['start'])
    if ext=='srt':return subtitles(rows)
    if ext=='txt':return '\n'.join(g['translation'] for g in rows)+'\n'
    title=t['transcript']+' · '+AUDIO_NAMES[job['dst']]
    names={g['speaker']:g['name'] for g in rows if g.get('name')}
    def speaker(g):
        return names.get(g['speaker'],f"{t['person']} {g['speaker']+1}")
    if ext=='csv':
        stream=io.StringIO(newline='')
        out=csv.writer(stream)
        out.writerow([t[k] for k in ('start','end','person','original','translation')])
        for g in rows:
            out.writerow([g['start'],g['end'],csv_cell(speaker(g)),csv_cell(g['text']),csv_cell(g['translation'])])
        return stream.getvalue()
    if ext=='md':
        lines=['# '+title]
        for g in rows:
            lines.append(f"**{markdown_text(speaker(g))}** · `{stamp(g['start'])}`  \n{markdown_text(g['translation'])}")
        return '\n\n'.join(lines)+'\n'
    if ext!='pdf':raise ValueError(ext)
    # QTextDocument handles Unicode shaping, RTL, word wrapping and pagination.
    direction='rtl' if job['dst']=='ar' else 'ltr'
    html=['<html><body style="font-family:DM Sans; color:#242039; font-size:12pt">',
          '<p style="color:#6541c5;font-size:12pt"><b>Voiceland</b></p>',
          '<h1 style="font-size:21pt;margin-bottom:24px">'+escape(title)+'</h1>']
    for g in rows:
        text=escape(g['translation']).replace('\n','<br>')
        html.append(f'<p dir="{direction}" style="margin-top:14px;line-height:135%">'
                    f'<span style="font-size:10pt;color:#593bb1"><b>{escape(speaker(g))}</b>'
                    f' &nbsp; {stamp(g["start"])} &nbsp;–&nbsp; {stamp(g["end"])}</span> &nbsp; {text}</p>')
    return ''.join(html)+'</body></html>'


def pdf_bytes(html,title):
    buffer=QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(buffer.errorString())
    writer=QPdfWriter(buffer)
    writer.setCreator('Voiceland')
    writer.setTitle(title)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setResolution(96)
    doc=QTextDocument()
    doc.setHtml(html)
    doc.print_(writer)
    del writer
    data=bytes(buffer.data())
    if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-128:]:
        raise OSError('PDF')
    return data


def write_transcript(path,ext,text,title):
    if ext=='pdf':
        raw=pdf_bytes(text,title)
    else:
        raw=text.encode('utf-8-sig' if ext=='csv' else 'utf-8')
    dest=QSaveFile(str(path))
    if (not dest.open(QIODevice.OpenModeFlag.WriteOnly) or
            dest.write(raw)!=len(raw) or not dest.commit()):
        raise OSError(dest.errorString())


class PCMStream:
    """Keep the playback cursor when pausing, for both continuous audio and SRT."""
    def __init__(self,pcm,rate,channels,width,segments=None):
        self.rate=rate
        self.channels=channels
        self.stride=width*channels
        self.format={2:miniaudio.SampleFormat.SIGNED16,3:miniaudio.SampleFormat.SIGNED24,
                     4:miniaudio.SampleFormat.FLOAT32}[width]
        self.pcm=memoryview(pcm).cast('B')
        self.length=len(self.pcm)//self.stride
        self.skip=segments is not None
        if segments is None:segments=()
        self.starts=[round(g['start']*self.rate) for g in segments]
        spans=[]
        for start,g in zip(self.starts,segments):
            end=min(self.length,round(g['end']*self.rate))
            if spans and start<=spans[-1][1]:
                spans[-1][1]=max(spans[-1][1],end)
            elif end>start:
                spans.append([start,end])
        self.spans=spans
        self.ends=[end for start,end in spans]
        self.position=0
        self.drained=False
        self.paused=False
        self.lock=Lock()

    def toggle_pause(self):
        with self.lock:
            if self.drained:return None
            self.paused=not self.paused
            return self.paused

    def seek_frame(self,frame):
        # The device may be reading in another thread. Never restart a paused device.
        with self.lock:
            self.position=max(0,min(int(frame),self.length-1))
            if self.skip and self.spans:
                i=bisect_right(self.ends,self.position)
                if i<len(self.spans):self.position=max(self.position,self.spans[i][0])
            self.drained=False

    def seek(self,index):
        with self.lock:
            self.position=self.starts[index]
            self.drained=False
            self.paused=False

    def frames(self):
        count=yield b''
        while True:
            result=bytearray()
            with self.lock:
                # Close only after the device has consumed the last speech buffer.
                self.drained=self.position>=self.length
                while count and not self.paused and self.position<self.length:
                    end=self.length
                    if self.skip:
                        i=bisect_right(self.ends,self.position)
                        if i==len(self.spans):
                            self.position=self.length
                            break
                        start,end=self.spans[i]
                        self.position=max(self.position,start)
                    size=min(count,end-self.position)
                    result.extend(self.pcm[self.stride*self.position:self.stride*(self.position+size)])
                    self.position+=size
                    count-=size
            count=yield bytes(result)+bytes(count*self.stride)


class CueStream(PCMStream):
    def __init__(self,wav,segments):
        with wave.open(io.BytesIO(wav)) as source:
            rate=source.getframerate()
            channels=source.getnchannels()
            width=source.getsampwidth()
            size=source.getnframes()*width*channels
        # Voiceland puts interleaved PCM at the end of its WAV output.
        super().__init__(memoryview(wav)[len(wav)-size:],rate,channels,width,segments)


class TranscriptDialog(QDialog):
    def __init__(self,parent,ext):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.owner=parent
        self.t=t=parent.t
        self.setWindowTitle('Voiceland · '+t['transcript'])
        self.resize(820,610)
        self.setMinimumSize(500,340)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(22,22,22,22)
        layout.setSpacing(14)
        top=QHBoxLayout()
        heading=QLabel(t['transcript'])
        heading.setObjectName('heading')
        top.addWidget(heading)
        top.addStretch()
        self.format=QComboBox()
        self.format.setAccessibleName(t['text_format'])
        for key,title in formats(t).items():
            if parent.job.get('plain') and not parent.rendered and key!='txt':continue
            self.format.addItem(title,key)
        self.format.setCurrentIndex(self.format.findData(ext))
        top.addWidget(self.format)
        layout.addLayout(top)
        self.view=QTextBrowser()
        self.view.setReadOnly(True)
        self.view.setAccessibleName(t['transcript'])
        self.dark=bool(QApplication.instance().property('voicelandDark'))
        layout.addWidget(self.view,1)
        self.job=parent.transcript_job()
        self.rows=sorted(self.job['segments'],key=lambda g:g['start'])
        self.player=self.device=None
        self.index=0
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.finished.connect(self.stop)
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(lambda url:self.jump(int(url.path())))
        self.hint=QLabel(t['jump'])
        self.hint.setObjectName('muted')
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.progress=QLabel()
        self.progress.setObjectName('status')
        self.progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress.setWordWrap(True)
        self.progress.hide()
        self.bar=ActivityBar(self.progress)
        layout.addWidget(self.progress)
        layout.addWidget(self.bar)
        self.controls=QWidget()
        controls=QHBoxLayout(self.controls)
        controls.setContentsMargins(0,0,0,0)
        self.previous=QPushButton('◀')
        self.play=QPushButton(t['play'])
        self.next=QPushButton('▶')
        for button,key,step in [(self.previous,'prev_cue',-1),(self.next,'next_cue',1)]:
            button.setAccessibleName(t[key])
            button.setToolTip(t[key])
            button.clicked.connect(lambda checked=False,step=step:self.jump(self.index+step))
        self.play.clicked.connect(self.toggle)
        self.time=QLabel()
        self.skip=QCheckBox(t['skip_gaps'])
        self.skip.setChecked(True)
        self.skip.toggled.connect(self.change_skip)
        for widget in (self.previous,self.play,self.next,self.time):
            controls.addWidget(widget)
        controls.addStretch()
        controls.addWidget(self.skip)
        layout.addWidget(self.controls)
        bottom=QHBoxLayout()
        self.copy=QPushButton(t['copy'])
        self.copy.clicked.connect(self.copy_text)
        self.save=QPushButton()
        self.save.setObjectName('primary')
        self.save.clicked.connect(self.save_text)
        back=QPushButton(t['back'])
        back.clicked.connect(self.reject)
        bottom.addWidget(back)
        bottom.addStretch()
        bottom.addWidget(self.copy)
        bottom.addWidget(self.save)
        layout.addLayout(bottom)
        self.format.currentIndexChanged.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.stop()
        self.view.setExtraSelections([])
        is_srt=self.format.currentData()=='srt'
        self.controls.setVisible(is_srt)
        self.hint.setVisible(is_srt)
        ext=self.format.currentData()
        self.text=transcript(self.job,ext,self.t)
        if ext=='pdf':
            preview=self.text
            if self.dark:
                preview=preview.replace('#242039','#f3f1ff').replace('#6541c5','#c6afff').replace('#593bb1','#cebbff')
            self.view.setHtml(preview)
        else:self.view.setPlainText(self.text)
        if is_srt:self.install_cues()
        self.view.verticalScrollBar().setValue(0)
        self.save.setText(self.t['save']+' '+ext.upper())
        self.copy.setText(self.t['copy'])

    def install_cues(self):
        self.blocks=[]
        number=1
        doc=self.view.document()
        for i,g in enumerate(self.rows):
            self.blocks.append(number)
            cursor=QTextCursor(doc.findBlockByNumber(number))
            cursor.select(QTextCursor.SelectionType.BlockUnderCursor)
            style=QTextCharFormat()
            style.setAnchor(True)
            style.setAnchorHref('cue:'+str(i))
            style.setForeground(QColor('#cabbff' if self.dark else '#5833c7'))
            style.setFontUnderline(True)
            cursor.mergeCharFormat(style)
            number+=4+g['translation'].count('\n')
        self.highlight(0)

    def highlight(self,index):
        self.index=index
        self.previous.setEnabled(index>0)
        self.next.setEnabled(index+1<len(self.rows))
        self.time.setText(stamp(self.rows[index]['start']))
        block=self.view.document().findBlockByNumber(self.blocks[index])
        selection=QTextEdit.ExtraSelection()
        selection.cursor=QTextCursor(block)
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection,True)
        selection.format.setBackground(QColor('#453c70' if self.dark else '#e8e1ff'))
        self.view.setExtraSelections([selection])
        if not self.view.textCursor().hasSelection():
            self.view.setTextCursor(selection.cursor)
            self.view.ensureCursorVisible()

    def change_skip(self,enabled):
        if self.player:self.player.skip=enabled

    def jump(self,index):
        if not 0<=index<len(self.rows) or self.owner.worker:return
        self.highlight(index)
        if not self.owner.rendered:
            self.owner.generate(lambda:self.jump(index))
            if not self.owner.worker:self.render_finished()
            return
        self.hint.setText(self.t['jump'])
        try:
            if not self.player:
                self.player=CueStream(self.owner.rendered,self.rows)
                self.player.skip=self.skip.isChecked()
                self.player.seek(index)
                self.device=miniaudio.PlaybackDevice(nchannels=self.player.channels,sample_rate=self.player.rate,
                                                      output_format=self.player.format,buffersize_msec=40)
                stream=self.player.frames()
                next(stream)
                self.device.start(stream)
                self.timer.start(75)
            else:
                self.player.seek(index)
            self.bar.bind(self.player)
            self.bar.position(self.player.position,self.player.length,self.t['play'])
            self.play.setText(self.t['pause'])
        except Exception as exc:
            self.stop()
            QMessageBox.warning(self,'Voiceland',str(exc))

    def render_started(self,message):
        self.setEnabled(False)
        self.hint.hide()
        self.progress.show()
        self.bar.begin(message)

    def render_finished(self):
        self.bar.finish()
        if self.player:self.bar.bind(self.player)
        self.progress.hide()
        self.setEnabled(True)
        self.hint.setVisible(self.format.currentData()=='srt')
        self.hint.setText(self.t['jump'])

    def toggle(self):
        if self.player is None:
            self.jump(self.index)
        else:
            paused=self.player.toggle_pause()
            if paused is None:self.jump(0)
            else:self.play.setText(self.t['resume' if paused else 'pause'])

    def tick(self):
        player=self.player
        if not player:return
        if not self.owner.worker:self.bar.position(player.position,player.length,self.t['play'])
        if player.drained:
            self.stop()
            self.highlight(0)
            return
        index=max(0,bisect_right(player.starts,player.position)-1)
        if index!=self.index:self.highlight(index)
        self.time.setText(stamp(player.position/player.rate))

    def stop(self):
        self.timer.stop()
        self.bar.bind(None)
        if not self.owner.worker:self.bar.hide()
        if self.device:self.device.close()
        self.device=self.player=None
        self.play.setText(self.t['play'])

    def reject(self):
        if not self.owner.worker:super().reject()

    def copy_text(self):
        QApplication.clipboard().setText(self.view.toPlainText() if self.format.currentData()=='pdf' else self.text)
        self.copy.setText(self.t['copied'])

    def save_text(self):
        ext=self.format.currentData()
        path=self.owner.save_path(self.owner.export_stem(),ext,parent=self)
        if path:
            text,title=self.text,self.t['transcript']
            self.owner.background(lambda:write_transcript(path,ext,text,title),lambda _:None,stage='saving')

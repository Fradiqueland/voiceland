"""Desktop actions for a translated project. No subtitle editor is needed here."""
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
                               QPushButton, QMenu, QSizePolicy)

from .languages import AUDIO_NAMES,base_language
from .transcript import formats

_PATHS={
    'archive':'<rect x="3" y="4" width="18" height="4" rx="1"/><path d="M5 8v11q0 1 1 1h12q1 0 1-1V8M10 12h4"/>',
    'listen':'<path d="M7 5.2q0-1.6 1.4-.8l11 6.8q1.2.8 0 1.6l-11 6.8q-1.4.8-1.4-.8z" fill="#6842e9"/>',
    'pause':'<path d="M8 5v14M16 5v14" stroke-width="4"/>',
    'save':'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/>',
    'text':'<path d="M4 5h16M4 10h13M4 15h16M4 20h9"/>',
    'srt':'<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M6 12h2m4 0h6M6 16h6m4 0h2"/>',
    'edit':'<path d="M3 7h3m5 0h10M3 17h10m5 0h3"/><circle cx="8.5" cy="7" r="2.5"/><circle cx="15.5" cy="17" r="2.5"/>',
    'export':'<path d="M13 21H6q-2 0-2-2V5q0-2 2-2h8l5 5v2M13 3v6h6M8 13h3M8 17h2m3-1h9m-3-3 3 3-3 3"/>',
}

def pictogram(name,size=24):
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{size*2}" height="{size*2}" '
         'viewBox="0 0 24 24" fill="none" stroke="#6842e9" stroke-width="1.85" '
         f'stroke-linejoin="round" stroke-linecap="round">{_PATHS[name]}</svg>')
    image=QPixmap()
    image.loadFromData(svg.encode(), 'SVG')
    image.setDevicePixelRatio(2)
    return image


def caption(text,style):
    label=QLabel(text)
    label.setObjectName(style)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


class ActionButton(QPushButton):
    """Wrap longer translations and keep each whole tile keyboard accessible."""
    def __init__(self,key,title,callback):
        super().__init__()
        self.setObjectName('listenAction' if key=='listen' else 'resultAction')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(72)
        self.setMaximumHeight(96)
        line=QHBoxLayout(self)
        line.setContentsMargins(17,9,15,9)
        line.setSpacing(13)
        self.mark=caption('','actionMark')
        self.mark.setFixedSize(40,40)
        self.mark.setPixmap(pictogram(key,22))
        self.title=caption('','actionTitle')
        self.title.setAlignment(Qt.AlignmentFlag.AlignLeading|Qt.AlignmentFlag.AlignVCenter)
        for widget in (self.mark,self.title):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        line.addWidget(self.mark)
        line.addWidget(self.title,1)
        self.setText(title)
        self.clicked.connect(lambda:callback())

    def setText(self,text):
        # The existing player changes a button's label on pause and resume.
        if self.objectName()=='listenAction':
            self.mark.setPixmap(pictogram('pause' if text.startswith('Ⅱ') else 'listen',22))
            text=text.removeprefix('Ⅱ  ').removeprefix('▶  ')
        self.title.setText(text)
        self.setAccessibleName(text)

    def text(self):
        return self.title.text()


class Results(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        t=owner.t
        job=owner.job
        self.translated=base_language(job['src'])!=base_language(job['dst'])
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(10)
        head=QHBoxLayout()
        back=QPushButton('‹  '+t['back'])
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(owner.back)
        head.addWidget(back)
        head.addStretch()
        route=AUDIO_NAMES[job['src']]+'  →  '+AUDIO_NAMES[job['dst']]
        head.addWidget(caption(route if self.translated else AUDIO_NAMES[job['dst']],'bold'))
        layout.addLayout(head)
        layout.addStretch(1)

        self.heading=caption('','resultHeading')
        layout.addWidget(self.heading)
        layout.addWidget(caption(t['result_next'],'resultNext'))
        layout.addSpacing(12)
        grid=QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)
        for col in (0,1):grid.setColumnStretch(col,1)
        self.buttons={}
        actions=[
            ('listen',self.listen),
            ('save',lambda:owner.export('wav')),
            ('text',lambda:owner.show_text('txt')),
            ('srt',lambda:owner.show_text('srt')),
            ('edit',owner.open_editor),
            ('export',self.choose_format)
        ]
        for n,(key,callback) in enumerate(actions):
            button=ActionButton(key,t['result_'+key],callback)
            self.buttons[key]=button
            grid.addWidget(button,n//2,n%2)
        self.buttons['save'].setToolTip('WAV · Stereo · 48 kHz · 24-bit PCM')
        layout.addLayout(grid,3)
        self.export_menu=QMenu(self)
        self.export_menu.setObjectName('resultFormats')
        for ext,description in formats(t).items():
            action=self.export_menu.addAction(description)
            action.setData(ext)
            action.triggered.connect(lambda checked=False,fmt=ext:owner.export(fmt))
        self.info=caption('','muted')
        layout.addSpacing(8)
        layout.addWidget(self.info)
        layout.addStretch(1)
        self.refresh()

    def refresh(self):
        t=self.owner.t
        ready=bool(self.owner.rendered)
        self.heading.setText(t['result_audio' if ready else 'result_title' if self.translated else 'transcript'])
        self.buttons['listen'].setText(t['result_listen' if self.translated else 'play' if ready else 'result_speech'])
        self.info.setText('WAV  ·  48 kHz  ·  24 bit' if ready else t['result_generate'])

    def listen(self):
        if self.owner.rendered:self.owner.listen_result()
        else:self.owner.generate(self.owner.listen_result)

    def choose_format(self):
        self.owner.stop()
        button=self.buttons['export']
        self.export_menu.setMinimumWidth(button.width())
        self.export_menu.popup(button.mapToGlobal(QPoint(0,button.height())))

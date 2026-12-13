"""Show elapsed time, ongoing activity and measured progress for local work."""
from time import monotonic

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QProgressBar, QToolTip, QApplication


class ActivityBar(QProgressBar):
    def __init__(self,status):
        super().__init__()
        self.status=status
        self.stage=None
        self.recording_active=False
        self.setRange(0,0)
        self.setTextVisible(False)
        self.stream=None
        self.setMouseTracking(True)
        self.bind(None)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.hide()

    def bind(self,stream):
        """Only playback has a seek handle. Recording and work stay read-only."""
        self.stream=stream
        self.dragging=False
        self.setFixedHeight(24 if stream else 8)
        self.setFocusPolicy(Qt.StrongFocus if stream else Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor if stream else Qt.ArrowCursor)
        if not stream and self.isVisible():QToolTip.hideText()

    @staticmethod
    def clock(seconds):
        minutes,secs=divmod(int(seconds),60)
        hours,minutes=divmod(minutes,60)
        return (f'{hours}:' if hours else '')+f'{minutes:02d}:{secs:02d}'

    def point(self,event,move):
        a=self.stream
        if not a:return
        fraction=max(0.,min(1.,(event.position().x()-7)/max(1,self.width()-14)))
        frame=round(fraction*max(0,a.length-1))
        if move:
            a.seek_frame(frame)
            self.position(a.position,a.length,self.accessibleName())
        QToolTip.showText(event.globalPosition().toPoint(),
                          self.clock(frame/a.rate)+' / '+self.clock(a.length/a.rate),self)

    def mousePressEvent(self,event):
        if self.stream and event.button()==Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            self.dragging=True
            self.point(event,True)
        else:super().mousePressEvent(event)

    def mouseMoveEvent(self,event):
        self.point(event,self.dragging)

    def mouseReleaseEvent(self,event):
        if self.dragging and event.button()==Qt.LeftButton:
            self.dragging=False
            self.point(event,True)
        else:super().mouseReleaseEvent(event)

    def keyPressEvent(self,event):
        a=self.stream
        if a:
            targets={Qt.Key_Left:a.position-5*a.rate,Qt.Key_Right:a.position+5*a.rate,
                     Qt.Key_Home:0,Qt.Key_End:a.length-1}
            if event.key() in targets:
                a.seek_frame(targets[event.key()])
                self.position(a.position,a.length,self.accessibleName())
                return
        super().keyPressEvent(event)

    def begin(self,message):
        self.bind(None)
        self.stage=None
        self.recording_active=False
        self.started=monotonic()
        self.advance(message)
        self.show()
        self.timer.start(40)

    def advance(self,message,done=0,total=0,*,counts=True):
        done=max(0,min(done,total))
        # Ignore late reports within a stage. Playback seeks use position() instead.
        if self.stage==message and self.total and (not total or done*self.total<self.done*total):
            return
        self.stage,self.done,self.total=message,done,total
        self.message=message
        self.setAccessibleName(message)
        if total>0:
            # Qt progress values are signed 32-bit even for very large files.
            maximum=min(total*(1000 if isinstance(done,float) else 1),2**31-1)
            self.setRange(0,maximum)
            self.setValue(int(done*maximum//total))
            text=(f'{int(done)}/{total}  ·  ' if counts and (total>1 or isinstance(done,int)) else '')+f'{int(done*100//total)}%'
            if self.isRightToLeft():text=f'\u2066{text}\u2069'
            self.message+=f'  ·  {text}'
        else:
            self.setRange(0,0)
        self.seconds=-1
        self.tick()
        self.update()

    def tick(self):
        if self.recording_active:
            self.update()
            return
        elapsed=monotonic()-self.started
        if int(elapsed)!=self.seconds:
            self.seconds=int(elapsed)
            hours,rest=divmod(self.seconds,3600)
            mins,secs=divmod(rest,60)
            clock=(f'{hours:02d}:' if hours else '')+f'{mins:02d}:{secs:02d}'
            self.status.setText(f'{self.message}  ·  {clock}')
        if not self.maximum():self.update()

    def finish(self):
        self.timer.stop()
        self.hide()
        self.status.clear()

    def position(self,playhead,total,label):
        # A media cursor follows the actual stream, including seeks and pauses.
        self.setAccessibleName(label)
        if self.stream:
            self.setAccessibleDescription(self.clock(playhead/self.stream.rate)+' / '+self.clock(total/self.stream.rate))
        self.setRange(0,10000)
        self.setValue(min(10000,playhead*10000//max(1,total)))
        self.show()

    def recording(self,paused):
        self.bind(None)
        self.recording_active=True
        self.started=monotonic()
        self.show()
        if paused:
            self.timer.stop()
            self.setRange(0,100)
            self.setValue(0)
        else:
            self.setRange(0,0)
            self.timer.start(40)
        self.update()

    def paintEvent(self,event):
        # Native busy bars may freeze when Qt disables the parent during the job.
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        dark=QApplication.instance().property("voicelandDark")
        base=QColor('#45405d' if dark else '#e5dffa')
        accent=QColor('#ae97ff' if dark else '#6b44ea')
        if self.stream:
            span=max(1,self.width()-14)
            end=7+span*max(0,self.value())/max(1,self.maximum())
            painter.setBrush(base)
            painter.drawRoundedRect(QRectF(3,8,self.width()-6,8),4,4)
            painter.setBrush(accent)
            painter.drawRoundedRect(QRectF(3,8,end-3,8),4,4)
            painter.drawEllipse(QRectF(end-7,5,14,14))
            if self.hasFocus():
                painter.setBrush(base)
                painter.drawEllipse(QRectF(end-3,9,6,6))
            return
        track=QPainterPath()
        track.addRoundedRect(QRectF(self.rect()),4,4)
        painter.fillPath(track,base)
        painter.setClipPath(track)
        painter.setBrush(accent)
        if self.maximum():
            # Measured progress grows from the left in every interface language.
            filled=self.width()*self.value()/self.maximum()
            if filled>0:painter.drawRect(QRectF(0,0,filled,self.height()))
        else:
            # Enter from the left and leave completely on the right before restarting.
            width=self.width()*.27
            span=self.width()+width
            left=((monotonic()-self.started)*span/2.4+width)%span-width
            painter.drawRoundedRect(QRectF(left,0,width,self.height()),4,4)

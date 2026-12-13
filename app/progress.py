"""Publish work from one local job without coupling the audio engine to Qt."""
from contextlib import contextmanager
from contextvars import ContextVar

_sink = ContextVar('progress_sink', default=None)
_line = ContextVar('speech_line',default=None)


@contextmanager
def tracking(callback):
    token = _sink.set(callback)
    try:
        yield
    finally:
        _sink.reset(token)


def report(stage, done=0, total=0):
    callback = _sink.get()
    if callback is not None:
        callback(stage, int(done), int(total))


@contextmanager
def speech_line(index,count):
    token=_line.set((index,count))
    try:
        yield
    finally:
        _line.reset(token)


def speech_step(done,total):
    """Report work completed within one line. The final step is writing the mix."""
    callback=_sink.get()
    line=_line.get()
    if line is not None and callback is not None and 0<done<total:
        index,count=line
        callback('dubbing',index+done/total,count)

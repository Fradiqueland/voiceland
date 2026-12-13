"""One microphone session, with a continuous PCM timeline across pauses."""
from threading import Lock

import miniaudio


class Recording:
    def __init__(self,device,limit_seconds):
        self.device=device
        self.samples=bytearray()
        self.limit=None if limit_seconds is None else 32000*limit_seconds
        self.paused=False
        self.lock=Lock()
        self.stream=self._frames()
        next(self.stream)

    def _frames(self):
        while True:
            data=yield
            with self.lock:
                # Ignore a final callback racing with pause. Never pad the gap.
                if self.paused:continue
                block=bytes(data)
                if self.limit is not None:
                    block=block[:max(0,self.limit-len(self.samples))]
                self.samples.extend(block)

    def toggle_pause(self):
        with self.lock:
            self.paused=not self.paused
        # stop() can wait for an in-flight callback, so leave the lock first.
        try:
            if self.paused:self.device.stop()
            else:self.device.start(self.stream)
        except Exception:
            # The caller finalizes the audio already captured.
            return False
        return True

    def close(self):
        with self.lock:
            self.paused=True
        self.device.close()
        self.stream.close()


def open_capture(source,limit_seconds=None):
    _,device_id,backend=source
    session=None
    try:
        device=miniaudio.CaptureDevice(nchannels=1,sample_rate=16000,buffersize_msec=40,device_id=device_id,
                                       backends=[backend] if backend is not None else None)
        session=Recording(device,limit_seconds)
        device.start(session.stream)
    except Exception:
        if session is not None:session.close()
        return None,None
    return session,session.samples

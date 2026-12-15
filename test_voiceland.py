"""Integration tests with real local models. Run with python -m unittest."""
import io
from pathlib import Path
import unittest
import wave
import numpy as np
from app import engine
from types import SimpleNamespace

def unpack24(raw):
    b=np.frombuffer(raw,'u1').reshape(-1,3).astype(np.int32)
    v=b[:,0]|(b[:,1]<<8)|(b[:,2]<<16)
    return ((v ^ 0x800000)-0x800000).reshape(-1,2)

class VoicelandTest(unittest.TestCase):
    def setUp(self):
        # Never put test recordings or large test uploads in the user's music library.
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        locations=patch.object(ui.QStandardPaths,'writableLocation',return_value=temp.name)
        locations.start()
        self.addCleanup(locations.stop)

    def wait_save(self,w):
        import time
        from PySide6.QtWidgets import QApplication
        until=time.monotonic()+60
        while w.worker and time.monotonic()<until:
            QApplication.processEvents()
            time.sleep(.005)
        self.assertIsNone(w.worker,'Save did not finish in 60 seconds')
        # A completion handler may have just installed a new page in the layout.
        QApplication.processEvents()

    def test_pivot_context(self):
        from app import phrases
        self.assertEqual(phrases.english_pivot('It starts at 9:00 a.m.'),'It starts at nine in the morning.')
        self.assertEqual(phrases.english_pivot('We leave at 03:00pm.'),'We leave at three in the afternoon.')
        self.assertEqual(phrases.english_pivot('We leave at 3:05 p.m.'),'We leave at 3:05 p.m.')
        self.assertEqual(phrases.english_result('Son las tres de la tarde.','es',["It's three o'clock.","It's 3 p.m."]),"It's 3 p.m.")
        self.assertEqual(phrases.english_result('los documentos','es',['the papers','the documents']),'the documents')
        self.assertEqual(phrases.english_result('los periódicos','es',['the papers','the documents']),'the papers')

    def test_plain_text(self):
        from app import plain_text
        for encoding in ('utf-8-sig','utf-16','utf-32','cp1252'):
            self.assertEqual(plain_text.decode('Olá!\r\nHoje.'.encode(encoding)),'Olá!\nHoje.')
        for bad in (b'',b'    \n',b'PK\x00name',b'\x01BAD'):
            with self.assertRaises(ValueError):plain_text.decode(bad)
        self.assertEqual(plain_text.split('Olá, Sr. Bruno! São 2.5 euros.\nA seguir.'),
                         ['Olá, Sr. Bruno!','São 2.5 euros.','A seguir.'])
        self.assertEqual(plain_text.split('你好！谢谢。'),['你好！','谢谢。'])
        self.assertEqual(len(plain_text.split('Uma frase.\n'*5000)),5000)
        long=' '.join(['mais']*500)
        self.assertEqual(' '.join(plain_text.split(long)),long)
        for lang,text in engine.PREVIEW.items():
            project=engine.prepare_plain(text,'auto',lang)
            self.assertEqual(project['src'],lang)
            self.assertTrue(project['plain'])
            self.assertTrue(all(g['text']==g['translation'] for g in project['segments']))
        project=engine.prepare_plain('Hello!\nGood morning!','en','pt')
        self.assertEqual([g['translation'] for g in project['segments']],['Olá!','Bom dia!'])

    def test_plain_render(self):
        import tempfile
        from app import srt,transcript
        from unittest.mock import patch
        project=engine.prepare_plain('Olá!\nTudo bem?','auto','pt')
        segments=[SimpleNamespace(**g,voice=i) for i,g in enumerate(project['segments'])]
        segments[1].speaker=1
        job=SimpleNamespace(dst='pt',segments=segments)
        raw=np.sin(np.arange(16001)*.077).astype('float32')*.1
        with patch.object(engine,'speak',side_effect=[(raw,16000),(raw[:8000],16000)]) as synth:
            wav,times=engine.render_plain(job)
            self.assertEqual([a.args for a in synth.call_args_list],[('Olá!','pt',0),('Tudo bem?','pt',1)])
        self.assertEqual(times,[(0.,1.001),(1.301,1.801)])
        with wave.open(io.BytesIO(wav)) as f:
            self.assertEqual((f.getframerate(),f.getsampwidth(),f.getnchannels()),(48000,3,2))
            self.assertEqual(f.getnframes(),round(times[-1][-1]*48000))
            y=unpack24(f.readframes(f.getnframes()))
            self.assertFalse(y[48048:62448].any())
            self.assertTrue(y[:48000].any() and y[62448:].any())
        for g,(a,b) in zip(project['segments'],times):
            g.update(start=a,end=b)
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'narration.srt'
            f.write_text(transcript.subtitles(project['segments']),encoding='utf-8')
            self.assertEqual([(g['start'],g['end']) for g in srt.read(f)],times)

    def test_plain_window(self):
        from app import desktop as ui,srt
        from unittest.mock import patch
        import tempfile,time
        with tempfile.TemporaryDirectory() as tmp, patch.object(ui.Window,'warn') as warn:
            app,w=ui.create(Path(tmp))
            def finish():
                start=time.monotonic()
                while w.worker and time.monotonic()-start<90:
                    app.processEvents()
                    time.sleep(.005)
                app.processEvents()
                self.assertFalse(w.worker)
                warn.assert_not_called()
            try:
                w.write_text.click()
                app.processEvents()
                dialog=w.text_dialog
                self.assertFalse(dialog.review.isEnabled())
                dialog.input.setPlainText('Olá, como estás?\nMuito obrigado.')
                dialog.source.setCurrentIndex(dialog.source.findData('auto'))
                dialog.target.setCurrentIndex(dialog.target.findData('pt-PT'))
                dialog.review.click()
                finish()
                self.assertTrue(w.job['plain'])
                self.assertEqual((w.job['src'],w.job['dst']),('pt-PT','pt-PT'))
                self.assertEqual(w.table.rowCount(),2)
                self.assertFalse(w.view_text.isEnabled())
                w.voices=[0]
                w.generate()
                finish()
                self.assertTrue(w.view_text.isEnabled() and w.savewav.isEnabled())
                with wave.open(io.BytesIO(w.rendered)) as f:
                    self.assertEqual(f.getnframes(),round(w.job['duration']*48000))
                    self.assertEqual(f.getnchannels(),2)
                    self.assertEqual(f.getsampwidth(),3)
                segments=w.job['segments']
                self.assertGreater(segments[1]['start'],segments[0]['end'])
                self.assertEqual(w.job['duration'],segments[1]['end'])
                for ext in ['wav','srt','txt']:
                    path=Path(tmp)/('speech.'+ext)
                    with patch.object(w,'save_path',return_value=path):
                        w.export(ext)
                    self.wait_save(w)
                    self.assertTrue(path.is_file())
                self.assertEqual(len(srt.read(Path(tmp)/'speech.srt')),2)
                w.table.item(1,5).setText('Adeus!')
                self.assertFalse(w.view_text.isEnabled() or w.savewav.isEnabled())
                w.back()
                txt=Path(tmp)/'notes.TXT'
                txt.write_text('Olá!\nBom dia!',encoding='utf-16')
                w.load(txt)
                finish()
                self.assertEqual(w.plain_text,'Olá!\nBom dia!')
                self.assertTrue((w.uploads/txt.name).is_file())
                w.translate.click()
                finish()
                self.assertTrue(w.job['plain'])
                self.assertEqual(w.table.rowCount(),2)
            finally:w.close()


    def test_pitch_and_speed(self):
        rate=48000
        tone=.5*np.sin(np.arange(rate)*220*2*np.pi/rate).astype('float32')
        self.assertIs(engine.adjust_audio(tone,rate,1,0),tone)
        for mono in (True,False):
            x=tone if mono else np.column_stack((tone,tone*-.5))
            for speed,pitch in ((1,-12),(1,12),(.5,0),(2,0),(.5,12),(2,-12),(.8,2),(1.2,-3)):
                y=engine.adjust_audio(x,rate,speed,pitch)
                self.assertEqual(len(y),round(rate/speed))
                if not mono:np.testing.assert_allclose(y[:,0],-2*y[:,1],atol=.00001)
                z=y if mono else y[:,0]
                freq=np.fft.rfftfreq(len(y),1/rate)[abs(np.fft.rfft(z)).argmax()]
                self.assertAlmostEqual(freq,220*2**(pitch/12),delta=1.5)
        for bad in ((-1,0),(0,0),(float('nan'),0),(1,13)):
            with self.assertRaises(ValueError):engine.adjust_audio(tone,rate,*bad)

    def test_adjusted_timing(self):
        from unittest.mock import patch
        tone=(.3*np.sin(np.arange(48000)*.11)).astype('float32')
        line=SimpleNamespace(start=.5,end=1.5,voice=0,speaker=0,translation='Olá!')
        for speed,pitch in ((1.,5),(.75,0),(2.,-3)):
            timed=SimpleNamespace(segments=[line],dst='pt',duration=2.,speed=speed,pitch=pitch)
            with patch.object(engine,'timed_voice',return_value=(tone,1.)):
                data,fast=engine.render(timed)
            samples=unpack24(data[44:])
            self.assertEqual(len(samples),round(96000/speed))
            a,b=round(24000/speed),round(72000/speed)
            self.assertFalse(samples[:a].any() or samples[b:].any())
            self.assertTrue(samples[a:b].any())
            plain=SimpleNamespace(segments=[line,line],dst='pt',speed=speed,pitch=pitch)
            with patch.object(engine,'speak',return_value=(tone,48000)):
                wav,times=engine.render_plain(plain)
            self.assertAlmostEqual(times[0][1],1/speed,delta=.0011)
            self.assertAlmostEqual(times[1][0]-times[0][1],.3/speed,delta=.00051)
            self.assertEqual(len(wav),round(times[-1][-1]*48000)*6+44)

    def test_sound_controls(self):
        import tempfile
        from app import desktop as ui, srt
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            app,w=ui.create(Path(d))
            try:
                w.dst='pt'
                w.job=srt.prepare([dict(text='Olá!',speaker=0,start=.5,end=2.,name='')],'pt','pt')
                w.voices=[0]
                w.build()
                app.processEvents()
                self.assertEqual((w.speed.value(),w.pitch.value()),(1.,0.))
                w.rendered=b'stale'
                w.pitch.setValue(3)
                self.assertIsNone(w.rendered)
                self.assertEqual(w.transcript_job()['duration'],2)
                w.speed.setValue(1.25)
                job=w.transcript_job()
                self.assertEqual(job['duration'],1.6)
                self.assertEqual(job['segments'][0]['start'],.4)
                self.assertEqual(w.job['duration'],2.)
                self.assertEqual(w.job['segments'][0]['start'],.5)
                out=Path(d)/'adjusted.srt'
                with patch.object(w,'save_path',return_value=out):
                    w.export('srt')
                self.wait_save(w)
                row=srt.read(out)[0]
                self.assertEqual((row['start'],row['end']),(.4,1.6))
                w.reset_sound.click()
                self.assertEqual((w.speed.value(),w.pitch.value()),(1.,0.))
                self.assertEqual(w.transcript_job()['duration'],2.)
            finally:w.close()


    def test_preview_session(self):
        import tempfile
        from app import desktop as ui,cloning
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)
            folder=data/'cache'/'voice-previews'
            folder.mkdir(parents=True)
            legacy=folder/('5'*64+'.pcm')
            legacy.write_bytes(b'old preview')
            profile=cloning.Profile('Test',np.zeros(256),0,'7'*32)
            cloning.save(data/'voice-profiles',profile)
            keep=[folder/'notes.pcm',folder/'my.wav',folder/'settings.json',data/'cache'/'uv'/legacy.name,
                  data/'models'/'keep.bin',data/'uploads'/'voice.zip',data/'generated'/'my.wav']
            for p in keep:
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b'keep')
            app,w=ui.create(data)
            w.language.setCurrentIndex(w.language.findData('pt'))
            ref=engine.voice_pack.Reference(data/'demo.zip','Test','sample.mp3',10,1.,1.,'f'*64)
            x=np.sin(np.arange(24000)*.06).astype('float32')
            engine.demo.cache_clear()
            with patch.object(engine,'ROOT',data/'models'),patch.object(engine,'direct_voice',return_value=True), \
                 patch.object(engine.voice_pack.Reference,'original',return_value=(x,24000)), \
                 patch.object(engine.chatter,'speak',return_value=(x,24000)) as synth:
                try:
                    first=engine.preview_voice('pt',ref)
                    self.assertIs(first,engine.preview_voice('pt',ref))
                    synth.assert_called_once()
                    self.assertEqual(len(list(folder.glob('*.pcm'))),2)
                    w.worker=object()
                    self.assertFalse(w.close())
                    self.assertTrue(legacy.is_file())
                    self.assertEqual(engine.demo.cache_info().currsize,1)
                finally:
                    w.worker=None
                    self.assertTrue(w.close())
                self.assertFalse(legacy.exists())
                self.assertEqual(engine.demo.cache_info().currsize,0)
                self.assertTrue(all(p.read_bytes()==b'keep' for p in keep))
                app,w=ui.create(data)
                try:
                    self.assertEqual(w.lang,'pt')
                    self.assertEqual(w.profiles[profile.key].name,'Test')
                    engine.preview_voice('pt',ref)
                    self.assertEqual(synth.call_count,2)
                    self.assertEqual(len(list(folder.glob('*.pcm'))),1)
                finally:w.close()

    def test_cache_safety(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp)
            engine.clear_preview_cache(data)
            self.assertFalse((data/'cache').exists())
            folder=data/'cache'/'voice-previews'
            folder.mkdir(parents=True)
            locked=folder/('0'*64+'.pcm')
            other=folder/('1'*64+'.pcm')
            locked.write_bytes(b'busy')
            other.write_bytes(b'old')
            real=Path.unlink
            def unlink(p):
                if p==locked:raise PermissionError()
                real(p)
            with patch.object(Path,'unlink',unlink):
                engine.clear_preview_cache(data)
            self.assertFalse(other.exists())
            self.assertTrue(locked.exists())
            engine.clear_preview_cache(data)
            self.assertFalse(locked.exists())
            link=data/'redirect'/'cache'
            link.parent.mkdir()
            outside=data/'external'/'voice-previews'
            outside.mkdir(parents=True)
            protected=outside/locked.name
            protected.write_bytes(b'keep')
            try:link.symlink_to(outside.parent,target_is_directory=True)
            except OSError:return  # Windows accounts without symlink privileges
            engine.clear_preview_cache(link.parent)
            self.assertTrue(protected.is_file())

    def test_listen_toggle(self):
        import tempfile,time
        from unittest.mock import patch
        from app import desktop as ui,cloning
        with tempfile.TemporaryDirectory() as tmp, patch.object(ui.miniaudio,'PlaybackDevice') as dev, \
                patch.object(ui.Window,'warn') as warning:
            app,w=ui.create(Path(tmp))
            try:
                w.lang='pt'
                x=np.linspace(.01,.5,16000,dtype='<f4')
                w.audio=x
                w.build()
                def exercise(button,pcm,stride):
                    original=button.text()
                    count=dev.call_count
                    button.click()
                    timeout=time.monotonic()+5
                    while getattr(button.window(),'worker',None) and time.monotonic()<timeout:
                        app.processEvents()
                        time.sleep(.005)
                    self.assertIn('Pausa',button.text())
                    stream=dev.return_value.start.call_args.args[0]
                    self.assertEqual(stream.send(173),pcm[:173*stride])
                    button.click()
                    self.assertIn('Retomar',button.text())
                    self.assertEqual(stream.send(480),bytes(480*stride))
                    self.assertEqual(w.playback.position,173)
                    button.click()
                    self.assertEqual(stream.send(79),pcm[173*stride:252*stride])
                    self.assertEqual(dev.call_count,count+1)
                    self.assertEqual(stream.send(len(pcm)//stride-252),pcm[252*stride:])
                    stream.send(48)
                    w.check_playback()
                    self.assertEqual(button.text(),original)
                    self.assertIsNone(w.output)
                    self.assertFalse(w.play_timer.isActive())
                exercise(w.listen,x.tobytes(),4)
                w.listen.click()
                w.listen.click()
                w.stop()
                w.listen.click()
                self.assertEqual(w.playback.position,0)
                w.stop()
                profile=cloning.Profile('Test',np.zeros(256),0,'a'*32)
                w.profiles[profile.key]=profile
                w.manage_voices()
                app.processEvents()
                v=w.voice_dialog
                v.use(x,'sample')
                exercise(v.listen,x.tobytes(),4)
                with patch.object(engine,'preview_voice',return_value=(x,16000)) as synth:
                    exercise(v.preview,x.tobytes(),4)
                    synth.assert_called_once()
                v.reject()
                w.job=engine.prepare_plain('Olá!','auto','pt')
                w.voices=[0]
                w.rendered=engine.wav_bytes(x)
                w.build()
                exercise(w.preview,w.rendered[44:],6)
                w.preview.click()
                w.preview.click()
                w.table.item(0,5).setText('Adeus!')
                self.assertIsNone(w.output)
                self.assertFalse(w.preview.isEnabled())
                warning.assert_not_called()
            finally:w.close()

    def test_listen_callback(self):
        import time,miniaudio
        from app.transcript import PCMStream
        p=PCMStream(np.ones(64000,dtype='<f4'),16000,1,4)
        with miniaudio.PlaybackDevice(nchannels=1,output_format=p.format,sample_rate=16000,
                backends=[miniaudio.Backend.NULL],buffersize_msec=40) as d:
            stream=p.frames()
            next(stream)
            d.start(stream)
            def progressed(pos):
                start=time.monotonic()
                while p.position<=pos and time.monotonic()-start<2:time.sleep(.01)
                self.assertGreater(p.position,pos)
            progressed(0)
            self.assertTrue(p.toggle_pause())
            hold=p.position
            time.sleep(.15)
            self.assertEqual(p.position,hold)
            self.assertFalse(p.toggle_pause())
            progressed(hold)


    def test_record_pause_resume(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch,Mock
        with tempfile.TemporaryDirectory() as d,patch.object(ui.miniaudio,'CaptureDevice') as mic:
            app,w=ui.create(Path(d))
            try:
                w.warn=Mock()
                w.lang='pt'
                w.build()
                app.processEvents()
                self.assertFalse(w.pause_record.isVisible())
                self.assertTrue(w.start_recording(('test',None,None)))
                stream=mic.return_value.start.call_args.args[0]
                self.assertTrue(w.pause_record.isVisible())
                parts=[]
                for i in [1,2,3]:
                    part=np.full(16000,i*1234,dtype='<i2')
                    parts.append(part.tobytes())
                    stream.send(part)
                    w.pause_record.click()
                    self.assertTrue(w.capture.paused)
                    self.assertIn('Retomar',w.pause_record.text())
                    self.assertIn('0:0'+str(i),w.filelabel.text())
                    self.assertFalse(w.clock.isActive())
                    w.last_frame-=90
                    stream.send(-part)
                    w.record_tick()
                    self.assertEqual(len(w.samples),i*32000)
                    self.assertTrue(w.record.isEnabled())
                    if i<3:
                        w.pause_record.click()
                        self.assertTrue(w.clock.isActive())
                        self.assertFalse(w.capture.paused)
                        self.assertIn('Pausa',w.pause_record.text())
                        w.record_tick()
                w.record.click()  # Stop while paused.
                self.assertFalse(w.pause_record.isVisible())
                self.assertEqual(w.source_duration,3)
                self.assertEqual(mic.return_value.stop.call_count,3)
                self.assertEqual(mic.return_value.start.call_count,3)
                mic.return_value.close.assert_called_once()
                w.warn.assert_not_called()
                path=Path(d)/'seamless.wav'
                with patch.object(w,'save_path',return_value=path):
                    w.save_original.click()
                self.wait_save(w)
                with wave.open(str(path)) as f:
                    self.assertEqual(f.getnframes(),48000)
                    self.assertEqual(f.readframes(48000),b''.join(parts))
                self.assertTrue(w.start_recording(('test',None,None)))
                self.assertFalse(w.capture.paused)
                self.assertEqual(len(w.samples),0)
            finally:w.close()

    def test_resume_failure(self):
        from app import desktop as ui
        import tempfile
        from unittest.mock import patch,Mock
        with tempfile.TemporaryDirectory() as d,patch.object(ui.miniaudio,'CaptureDevice') as mic:
            app,w=ui.create(Path(d))
            try:
                w.warn=Mock()
                self.assertTrue(w.start_recording(('test',None,None)))
                mic.return_value.start.call_args.args[0].send(np.ones(16000,dtype='<i2')*4096)
                w.pause_record.click()
                mic.return_value.start.side_effect=RuntimeError('input lost')
                w.pause_record.click()
                self.assertIsNone(w.capture)
                self.assertTrue(w.save_original.isEnabled())
                self.assertTrue((w.audio==.125).all())
                w.warn.assert_called_once_with(w.t['lost'])
            finally:w.close()

    def test_clone_pause(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import Mock,patch
        with tempfile.TemporaryDirectory() as d,patch.object(ui.miniaudio,'CaptureDevice') as mic:
            app,w=ui.create(Path(d))
            try:
                w.clone_button.click()
                dlg=w.voice_dialog
                dlg.warn=Mock()
                self.assertTrue(dlg.start_recording(('test',None,None)))
                stream=mic.return_value.start.call_args.args[0]
                part=np.full(16000,8192,dtype='<i2')
                stream.send(part)
                dlg.pause_record.click()
                self.assertTrue(dlg.capture.paused)
                self.assertIn('0:01',dlg.note.text())
                dlg.last-=90
                for _ in range(35):stream.send(-part)
                dlg.tick()
                self.assertEqual(len(dlg.buffer),32000)
                dlg.pause_record.click()
                self.assertFalse(dlg.capture.paused)
                dlg.tick()
                for _ in range(32):stream.send(part)
                dlg.tick()
                self.assertIsNone(dlg.capture)
                self.assertEqual(len(dlg.sample),30*16000)
                self.assertTrue((dlg.sample==.25).all())
                self.assertTrue(dlg.start_recording(('test',None,None)))
                mic.return_value.start.call_args.args[0].send(-part)
                dlg.pause_record.click()
                dlg.record.click()
                self.assertTrue((dlg.sample==-.25).all())
                dlg.warn.assert_not_called()
                dlg.reject()
            finally:w.close()

    def test_capture_pause_callback(self):
        import miniaudio,time
        from app.recording import open_capture
        capture,data=open_capture(('test',None,miniaudio.Backend.NULL))
        self.assertIsNotNone(capture)
        try:
            def progress(n):
                until=time.monotonic()+2.
                while len(data)==n and time.monotonic()<until:time.sleep(.01)
                self.assertGreater(len(data),n)
            progress(0)
            for _ in range(3):
                self.assertTrue(capture.toggle_pause())
                self.assertFalse(capture.device.running)
                pos=len(data)
                time.sleep(.15)
                self.assertEqual(len(data),pos)
                self.assertTrue(capture.toggle_pause())
                self.assertTrue(capture.device.running)
                progress(pos)
        finally:capture.close()


    def test_newprogress(self):
        import time,tempfile
        from threading import Event
        from unittest.mock import patch
        from app import desktop as ui
        from app.progress import report,tracking
        hold=Event()
        def synthesise(text,lang,voice,size,*,cache=None):
            if text=='Até já!':hold.wait(8)
            return np.zeros(size,dtype='float32'),1.
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'timed_voice',side_effect=synthesise), \
                patch.object(ui.miniaudio,'PlaybackDevice') as device,patch.object(ui.Window,'warn') as warn:
            app,w=ui.create(Path(d))
            try:
                w.lang='pt'
                w.dst='pt-PT'
                w.job=dict(src='en',dst=w.dst,srt=True,duration=4,segments=[
                    dict(start=0,end=1,speaker=0,name='Ana',text='Hello!',translation='Olá!'),
                    dict(start=1,end=2,speaker=1,name='João',text='How are you?',translation='Como estás?'),
                    dict(start=2,end=4,speaker=0,name='Ana',text='See you soon!',translation='Até já!')])
                w.voices=[0,10]
                w.build()
                w.show_text()
                app.processEvents()
                v=w.transcript_dialog
                v.jump(0)
                end=time.monotonic()+5
                while v.bar.value()!=2 and time.monotonic()<end:
                    app.processEvents()
                    time.sleep(.005)
                for bar in (w.bar,v.bar):
                    self.assertTrue(bar.isVisible() and bar.timer.isActive())
                    self.assertEqual((bar.value(),bar.maximum()),(2,3))
                    self.assertIn('2/3',bar.status.text())
                    self.assertIn('66%',bar.status.text())
                    self.assertIn('falas',bar.status.text())
                hold.set()
                self.wait_save(w)
                self.assertTrue(w.bar.isHidden())
                self.assertTrue(v.bar.isVisible())
                self.assertFalse(v.bar.timer.isActive())
                stream=device.return_value.start.call_args.args[0]
                stream.send(engine.RATE)
                v.tick()
                self.assertEqual(v.bar.value(),2500)
                v.stop()
                v.reject()
                app.processEvents()
                self.assertIsNotNone(w.rendered)
                out=Path(d)/'audio.wav'
                with patch.object(w,'save_path',return_value=out):
                    w.export('wav')
                    self.assertTrue(w.bar.isVisible())
                    self.assertIn('guardar',w.status.text())
                    self.wait_save(w)
                self.assertEqual(out.read_bytes(),w.rendered)
                self.assertTrue(w.bar.isHidden())
                warn.assert_not_called()
                reports=[]
                with tracking(lambda *args:reports.append(args)):
                    ui.save_audio(out,rendered=b'x'*(5*1024*1024))
                report('outside')
                self.assertEqual([x[1] for x in reports],[0,4194304,5242880])
                self.assertTrue(all(x[0]=='saving' for x in reports))
            finally:
                hold.set()
                self.wait_save(w)
                w.close()

    def test_result_navigation(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'render') as render, \
                patch.object(ui.Window,'warn') as warn:
            path=Path(d)/'conversation.srt'
            path.write_text('1\n00:00:00,125 --> 00:00:01,750\nAna: Good morning!\n\n'
                            '2\n00:00:02,375 --> 00:00:04,000\nLee: Hello!',encoding='utf-8')
            app,w=ui.create(Path(d))
            try:
                w.load(path)
                self.wait_save(w)
                w.analyse()
                self.wait_save(w)
                self.assertTrue(w.on_results)
                self.assertEqual(set(w.actions),{'listen','save','text','srt','edit','export'})
                self.assertTrue(all(b.isVisible() and b.isEnabled() for b in w.actions.values()))
                self.assertFalse(w.findChildren(ui.QTableWidget))
                w.actions['edit'].click()
                self.assertFalse(w.on_results)
                self.assertEqual(w.table.rowCount(),2)
                w.table.item(0,5).setText('Good afternoon!')
                w.table.item(0,2).setText('0.250')
                w.table.item(0,3).setText('1.625')
                w.text_menu.setCurrentIndex(w.text_menu.findData('md'))
                w.options_button.click()
                self.assertTrue(w.on_results)
                for key,ext in [('text','txt'),('srt','srt')]:
                    w.actions[key].click()
                    app.processEvents()
                    v=w.transcript_dialog
                    self.assertTrue(v.isVisible())
                    self.assertEqual(v.format.currentData(),ext)
                    text=v.view.toPlainText()
                    self.assertIn('Good afternoon!',text)
                    if ext=='txt':self.assertNotIn('-->',text)
                    else:
                        self.assertIn('00:00:00,250 --> 00:00:01,625',text)
                        self.assertIn('00:00:02,375 --> 00:00:04,000',text)
                    v.reject()
                    app.processEvents()
                w.actions['edit'].click()
                self.assertEqual(w.table.item(0,5).text(),'Good afternoon!')
                self.assertEqual(float(w.table.item(0,2).text()),.25)
                self.assertEqual(float(w.table.item(0,3).text()),1.625)
                self.assertEqual(w.table.cellWidget(1,1).currentData(),1)
                self.assertIsNone(w.rendered)
                render.assert_not_called()
                warn.assert_not_called()
            finally:w.close()

    def test_result_playback_save(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        wav=engine.wav_bytes(np.full((engine.RATE,2),.25,dtype=np.float32))
        revised=engine.wav_bytes(np.full((engine.RATE,2),-.25,dtype=np.float32))
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(ui.miniaudio,'PlaybackDevice') as device, \
                patch.object(engine,'render',side_effect=[(wav,[]),(revised,[])]) as render:
            app,w=ui.create(Path(d))
            try:
                w.cues=[dict(start=0,end=1,text='Hello!',name='a',speaker=0)]
                w.text_ext='pdf'
                w.analyse()
                self.wait_save(w)
                with patch.object(w,'save_path',return_value=None):
                    w.actions['save'].click()
                    self.wait_save(w)
                render.assert_not_called()
                listen=w.actions['listen']
                listen.click()
                self.wait_save(w)
                stream=device.return_value.start.call_args.args[0]
                self.assertTrue(any(stream.send(80)))
                listen.click()
                self.assertIn(w.t['resume'],listen.text())
                self.assertFalse(any(stream.send(160)))
                self.assertEqual(w.playback.position,80)
                listen.click()
                self.assertTrue(any(stream.send(120)))
                self.assertEqual(w.playback.position,200)
                device.return_value.start.assert_called_once()
                out=Path(d)/'first.wav'
                with patch.object(w,'save_path',return_value=out) as choose:
                    w.actions['save'].click()
                    self.wait_save(w)
                    choose.assert_called_once()
                self.assertEqual(out.read_bytes(),wav)
                render.assert_called_once()
                self.assertFalse(any(v.isVisible() for v in w.findChildren(ui.TranscriptDialog)))
                w.actions['edit'].click()
                w.table.item(0,5).setText('Bye!')
                w.text_menu.setCurrentIndex(w.text_menu.findData('pdf'))
                w.options_button.click()
                self.assertIsNone(w.rendered)
                out=Path(d)/'revised.wav'
                with patch.object(w,'save_path',return_value=out) as choose:
                    w.actions['save'].click()
                    self.wait_save(w)
                    choose.assert_called_once()
                self.assertEqual(out.read_bytes(),revised)
                self.assertEqual(render.call_count,2)
                self.assertEqual(render.call_args.args[0].segments[0].translation,'Bye!')
                device.return_value.start.assert_called_once()
                self.assertFalse(any(v.isVisible() for v in w.findChildren(ui.TranscriptDialog)))
                warn.assert_not_called()
            finally:w.close()

    def test_result_audio_home(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        audio=np.ones(32000,dtype=np.float32)
        job=dict(duration=2.,src='pt',dst='en',segments=[
            dict(start=.15,end=1.8,speaker=0,text='Olá!',translation='Hello!')])
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(ui,'read_import',return_value=(audio,'film.mp4',True,2.)), \
                patch.object(engine,'analyse',return_value=job) as analyse,patch.object(engine,'render') as render:
            app,w=ui.create(Path(d))
            try:
                w.load(Path(d)/'film.mp4')
                self.wait_save(w)
                w.translate.click()
                self.wait_save(w)
                analyse.assert_called_once_with(audio,'auto','en',2.)
                self.assertTrue(w.on_results)
                self.assertTrue(w.actions['edit'].isVisible())
                w.back()
                app.processEvents()
                self.assertFalse(w.on_results)
                self.assertIsNone(w.job)
                self.assertIs(w.audio,audio)
                self.assertTrue(w.translate.isVisible() and w.translate.isEnabled())
                render.assert_not_called()
                warn.assert_not_called()
            finally:w.close()

    def test_result_export_formats(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'render') as render, \
                patch.object(ui.Window,'warn') as warn:
            app,w=ui.create(Path(d))
            try:
                w.cues=[dict(start=.15,end=1.5,text='Hello!',name='a',speaker=0)]
                w.analyse()
                self.wait_save(w)
                for lang in ui.LANGUAGES:
                    w.language.setCurrentIndex(w.language.findData(lang))
                    app.processEvents()
                    self.assertTrue(w.on_results)
                    self.assertIn(w.t['folder_hint'],w.folder_button.toolTip())
                    self.assertIn(str(w.media_folder),w.folder_button.toolTip())
                    self.assertTrue(all(b.isVisible() and b.accessibleName() for b in w.actions.values()))
                    self.assertTrue(w.folder_button.sizeHint().width()<=w.folder_button.width())
                w.language.setCurrentIndex(w.language.findData('pt'))
                app.processEvents()
                self.assertEqual(w.folder_button.text(),'Ficheiros guardados')
                self.assertEqual(w.actions['srt'].text(),'Ver SRT com tempos')
                menu=w.results.export_menu
                self.assertEqual({a.data() for a in menu.actions()},{'txt','srt','md','csv','pdf'})
                for action in menu.actions():
                    ext=action.data()
                    w.actions['export'].click()
                    app.processEvents()
                    self.assertTrue(menu.isVisible())
                    menu.hide()
                    path=Path(d)/('out.'+ext)
                    with patch.object(w,'save_path',return_value=path):
                        action.trigger()
                        self.wait_save(w)
                    self.assertTrue(w.on_results)
                    raw=path.read_bytes()
                    if ext=='pdf':self.assertTrue(raw.startswith(b'%PDF-'))
                    elif ext=='md':self.assertIn(rb'Hello\!',raw)
                    else:self.assertIn(b'Hello!',raw)
                render.assert_not_called()
                warn.assert_not_called()
            finally:w.close()

    def test_result_translated_plain(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui
        wav=engine.wav_bytes(np.full((engine.RATE,2),.1,dtype=np.float32))
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(engine,'translate',return_value=['Olá!']), \
                patch.object(engine,'render_plain',return_value=(wav,[(0.,1.)])) as generate:
            app,w=ui.create(Path(d))
            try:
                w.plain_text='Hello!'
                w.src,w.dst='en','pt-PT'
                w.analyse()
                self.wait_save(w)
                self.assertTrue(w.on_results)
                w.actions['text'].click()
                app.processEvents()
                self.assertEqual(w.transcript_dialog.view.toPlainText().strip(),'Olá!')
                self.assertEqual(w.transcript_dialog.format.count(),1)
                w.transcript_dialog.reject()
                generate.assert_not_called()
                w.actions['srt'].click()
                self.wait_save(w)
                self.assertIn('00:00:00,000 --> 00:00:01,000',w.transcript_dialog.view.toPlainText())
                w.transcript_dialog.reject()
                self.assertEqual(w.job['duration'],1.)
                w.actions['edit'].click()
                self.assertEqual(w.table.item(0,3).text(),'1.000')
                w.options_button.click()
                self.assertEqual(w.rendered,wav)
                generate.assert_called_once()
                warn.assert_not_called()
            finally:w.close()

    def test_tts_reuse(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        sample=np.sin(np.arange(16000)*.077).astype('float32')*.1
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(ui.Window,'play_wav'),patch.object(engine,'speak',return_value=(sample,16000)) as speak:
            app,w=ui.create(Path(d))
            try:
                w.write_text.click()
                w.text_dialog.input.setPlainText('Good morning!\nHow are you?')
                w.text_dialog.review.click()
                self.wait_save(w)
                w.hear(0)
                self.wait_save(w)
                w.generate()
                self.wait_save(w)
                self.assertEqual(speak.call_count,2)
                first=w.rendered
                w.pitch.setValue(2.)
                w.speed.setValue(1.25)
                w.generate()
                self.wait_save(w)
                self.assertNotEqual(first,w.rendered)
                self.assertEqual(speak.call_count,2)
                w.table.item(1,5).setText('Goodbye!')
                w.generate()
                self.wait_save(w)
                self.assertEqual(speak.call_count,3)
                self.assertEqual(speak.call_args.args[0],'Goodbye!')
                self.assertGreater(w.speech_cache.size,0)
                w.back()
                self.assertEqual(w.speech_cache.size,0)
                warn.assert_not_called()
            finally:w.close()

    def test_tts_cache_keys(self):
        from unittest.mock import patch
        from app import cloning
        cache=engine.SpeechCache()
        profile=cloning.Profile('Test',np.zeros(256),0,'7'*32,prompt=bytes(150000))
        signal=np.sin(np.arange(16000)*.077).astype('float32')*.1
        with patch.object(engine,'speak',return_value=(signal,16000)) as synth:
            for mode in (False,False,True,True):
                cache.synthesize('Olá','pt-PT',engine.quality_voice(profile,mode))
            self.assertEqual(synth.call_count,2)
            cache.synthesize('Olá','pt-BR',profile)
            cache.synthesize('Olá','pt-PT',profile,length_scale=.9)
            cache.synthesize('Olá','pt-PT',10)
            cache.synthesize('Olá','pt-PT',engine.Preset(10))
            self.assertEqual(synth.call_count,6)
            row=SimpleNamespace(translation='Olá',start=0.,end=1.,voice=10)
            job=SimpleNamespace(duration=1.,dst='pt-PT',segments=[row],cache=cache)
            first,_=engine.render(job)
            row.start=.25
            row.end=1.25
            job.duration=1.25
            shifted,_=engine.render(job)
            self.assertEqual(synth.call_count,6)
            self.assertEqual(first[44:],shifted[44+12000*6:])
            cache=engine.SpeechCache(signal.nbytes)
            for phrase in ('a','b','a','a'):
                cache.synthesize(phrase,'en',10)
            self.assertEqual(synth.call_count,9)
            self.assertEqual(cache.size,signal.nbytes)
            cache.clear()
            self.assertEqual(cache.size,0)
            self.assertFalse(cache.takes)

    def test_tts_edit_cancel(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d,patch.object(engine.reference_models,'present',return_value=True):
            app,w=ui.create(Path(d))
            try:
                w.plain_text='Keep this text.'
                w.build()
                before=(w.plain_text,w.dst,w.primary_voice,w.fidelity,w.first_selected)
                w.write_text.click()
                dialog=w.text_dialog
                self.assertEqual(dialog.input.toPlainText(),w.plain_text)
                dialog.input.setPlainText('Uma alteração.')
                dialog.target.setCurrentIndex(dialog.target.findData('pt-PT'))
                dialog.quality.setCurrentIndex(dialog.quality.findData(True))
                dialog.voice_button.click()
                picker=dialog.picker
                self.assertIs(picker.parent(),dialog)
                self.assertTrue(picker.quality.isChecked())
                picker.buttons[15].click()
                picker.quality.setChecked(False)
                picker.reject()
                app.processEvents()
                self.assertEqual((dialog.primary_voice,dialog.fidelity),(w.primary_voice,True))
                dialog.quality.setCurrentIndex(dialog.quality.findData(False))
                dialog.voice_button.click()
                picker=dialog.picker
                self.assertFalse(picker.quality.isChecked())
                picker.buttons[15].click()
                picker.quality.setChecked(True)
                picker.apply.click()
                app.processEvents()
                self.assertEqual((dialog.primary_voice,dialog.fidelity),(15,True))
                self.assertIn(engine.voice_name(15),dialog.voice_button.text())
                self.assertEqual(dialog.input.toPlainText(),'Uma alteração.')
                self.assertEqual((w.plain_text,w.dst,w.primary_voice,w.fidelity,w.first_selected),before)
                dialog.reject()
                app.processEvents()
                self.assertEqual((w.plain_text,w.dst,w.primary_voice,w.fidelity,w.first_selected),before)
                self.assertIsNone(w.job)
            finally:w.close()

    def test_tts_voice_review(self):
        import tempfile
        from app import desktop as ui
        from app.languages import PREVIEW
        from unittest.mock import patch
        sample=np.sin(np.arange(16000)*.077).astype('float32')*.1
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(engine,'preview_voice',return_value=(sample,16000)) as demo, \
                patch.object(ui.Window,'play') as play,patch.object(engine,'speak',return_value=(sample,16000)) as speak:
            app,w=ui.create(Path(d))
            try:
                w.write_text.click()
                dialog=w.text_dialog
                dialog.input.setPlainText('Olá!')
                dialog.target.setCurrentIndex(dialog.target.findData('pt-PT'))
                dialog.voice_button.click()
                picker=dialog.picker
                self.assertIsNone(picker.target)
                self.assertEqual(picker.phrase.text(),PREVIEW['pt-PT'])
                picker.buttons[15].click()
                picker.demos[16].click()
                self.assertTrue(picker.bar.isVisible())
                self.wait_save(picker)
                demo.assert_called_once_with('pt-PT',16)
                play.assert_called_once()
                self.assertEqual(picker.selected,15)
                picker.apply.click()
                dialog.review.click()
                self.wait_save(w)
                self.assertTrue(w.first_selected)
                self.assertEqual((w.primary_voice,w.voices,w.dst),(15,[15],'pt-PT'))
                self.assertIn(engine.voice_name(15),w.voice_buttons[0].text())
                w.generate()
                self.wait_save(w)
                speak.assert_called_once_with('Olá!','pt-PT',15)
                self.assertTrue(w.rendered)
                warn.assert_not_called()
            finally:w.close()

    def test_tts_profile_demo(self):
        import tempfile
        from app import desktop as ui,cloning
        from unittest.mock import patch
        profile=cloning.Profile('Narrator',np.zeros(256),0,'7'*32,prompt=bytes(150000))
        sample=np.sin(np.arange(16000)*.077).astype('float32')*.1
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn, \
                patch.object(engine.reference_models,'present',return_value=True), \
                patch.object(engine,'preview_voice',return_value=(sample,16000)) as demo, \
                patch.object(ui.Window,'play'),patch.object(engine,'speak',return_value=(sample,16000)) as speak:
            app,w=ui.create(Path(d))
            try:
                w.profiles[profile.key]=profile
                w.write_text.click()
                dialog=w.text_dialog
                dialog.input.setPlainText('Bonjour !')
                dialog.target.setCurrentIndex(dialog.target.findData('fr'))
                dialog.voice_button.click()
                picker=dialog.picker
                self.assertFalse(picker.custom_demo.isEnabled())
                picker.custom.setCurrentIndex(picker.custom.findData(profile.key))
                self.assertEqual(picker.custom.currentText(),profile.name)
                self.assertTrue(picker.custom_demo.isEnabled())
                self.assertFalse(any(b.isChecked() for b in picker.buttons.values()))
                picker.quality.setChecked(True)
                picker.custom_demo.click()
                self.wait_save(picker)
                demo.assert_called_once_with('fr',profile)
                picker.apply.click()
                self.assertIn(profile.name,dialog.voice_button.text())
                dialog.review.click()
                self.wait_save(w)
                self.assertEqual(w.voices,[profile.key])
                self.assertTrue(w.fidelity)
                w.generate()
                self.wait_save(w)
                speak.assert_called_once_with('Bonjour !','fr',profile)
                self.assertTrue(w.rendered)
                warn.assert_not_called()
            finally:w.close()

    def test_tts_context_menu(self):
        import tempfile
        from app import desktop as ui
        from PySide6.QtGui import QImage,QContextMenuEvent
        with tempfile.TemporaryDirectory() as d:
            app,w=ui.create(Path(d))
            try:
                w.language.setCurrentIndex(w.language.findData('pt'))
                w.write_text.click()
                app.processEvents()
                edit=w.text_dialog.input
                edit.setPlainText('Text to copy')
                edit.selectAll()
                viewport=edit.viewport()
                pos=viewport.rect().center()
                event=QContextMenuEvent(QContextMenuEvent.Reason.Mouse,pos,viewport.mapToGlobal(pos))
                app.sendEvent(viewport,event)
                app.processEvents()
                menu=app.activePopupWidget()
                self.assertIsNotNone(menu)
                try:
                    self.assertTrue(menu.isVisible())
                    actions={a.objectName():a for a in menu.actions()}
                    self.assertEqual(actions['edit-paste'].text().split('\t')[0],'Colar')
                    self.assertTrue(actions['edit-copy'].isEnabled())
                    image=menu.grab().toImage().convertToFormat(QImage.Format.Format_RGBA8888)
                    rgba=np.frombuffer(image.constBits(),np.uint8).reshape(-1,4)
                    # Check actual paint, including opacity, rather than a style declaration.
                    self.assertGreater(np.all(rgba==255,axis=1).mean(),.60)
                finally:menu.close()
            finally:w.close()

    def test_gpu_check_progress(self):
        import tempfile
        from threading import Event
        from app import desktop as ui
        from unittest.mock import patch
        started,release=Event(),Event()
        def calibrate(*,force):
            started.set()
            release.wait(8)
            gpu.status.return_value=('gpu','CUDA')
            return gpu.status.return_value
        with tempfile.TemporaryDirectory() as d,patch.object(ui,'acceleration') as gpu, \
                patch.object(ui.Window,'warn') as warn,patch.object(ui.QMessageBox,'question') as ask:
            gpu.status.return_value=('pending','CUDA')
            gpu.calibrate.side_effect=calibrate
            gpu.preference.return_value='auto'
            gpu.device_name.return_value=''
            gpu.take_fallback.return_value=False
            gpu.timings.return_value=None
            app,w=ui.create(Path(d))
            try:
                gpu.configure.assert_called_once_with(Path(d))
                self.assertEqual(w.gpu_status.text(),w.t['gpu_pending'])
                self.assertEqual(w.gpu_button.text(),w.t['gpu_check'])
                self.assertTrue(w.gpu_button.isVisible() and w.gpu_button.isEnabled())
                w.capture=object()
                try:w.test_acceleration()
                finally:w.capture=None
                self.assertIsNone(w.worker)
                w.gpu_button.click()
                self.assertTrue(started.wait(3))
                app.processEvents()
                self.assertFalse(w.gpu_button.isEnabled())
                self.assertTrue(w.bar.isVisible() and w.bar.timer.isActive())
                self.assertIn(w.t['gpu_test'],w.status.text())
                w.test_acceleration()
                release.set()
                self.wait_save(w)
                gpu.calibrate.assert_called_once_with(force=True)
                ask.assert_not_called()
                warn.assert_not_called()
                self.assertEqual(w.gpu_status.text(),w.t['gpu_active'].format(device='CUDA'))
                self.assertTrue(w.gpu_button.isEnabled())
                self.assertTrue(w.bar.isHidden())
                self.assertFalse(w.bar.timer.isActive())
            finally:
                release.set()
                self.wait_save(w)
                w.close()

    def test_gpu_runtime_confirmation(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        buttons=ui.QMessageBox.StandardButton
        def install(*,force):
            gpu.status.return_value=('failed','DirectML')
            return gpu.status.return_value
        with tempfile.TemporaryDirectory() as d,patch.object(ui,'acceleration') as gpu, \
                patch.object(ui.QMessageBox,'question',side_effect=[buttons.No,buttons.Yes]) as ask:
            gpu.status.return_value=('missing','DirectML')
            gpu.calibrate.side_effect=install
            gpu.preference.return_value='auto'
            gpu.device_name.return_value=''
            gpu.take_fallback.return_value=False
            gpu.timings.return_value=None
            app,w=ui.create(Path(d))
            try:
                self.assertEqual(w.gpu_status.text(),w.t['gpu_missing'])
                self.assertEqual(w.gpu_button.text(),w.t['gpu_install'])
                w.gpu_button.click()
                ask.assert_called_once()
                self.assertEqual(ask.call_args.args[2],w.t['gpu_confirm'])
                self.assertEqual(ask.call_args.args[-1],buttons.No)
                gpu.calibrate.assert_not_called()
                self.assertIsNone(w.worker)
                self.assertTrue(w.bar.isHidden())
                w.gpu_button.click()
                self.wait_save(w)
                self.assertEqual(ask.call_count,2)
                gpu.calibrate.assert_called_once_with(force=True)
                self.assertEqual(w.gpu_status.text(),w.t['gpu_failed'])
                self.assertEqual(w.gpu_button.text(),w.t['gpu_check'])
                self.assertTrue(w.gpu_button.isEnabled())
            finally:w.close()

    def test_gpu_status(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d,patch.object(ui,'acceleration') as gpu:
            gpu.status.return_value=('cpu','')
            gpu.preference.return_value='auto'
            gpu.device_name.return_value=''
            gpu.take_fallback.return_value=False
            gpu.timings.return_value=None
            app,w=ui.create(Path(d))
            try:
                self.assertEqual(w.gpu_status.text(),w.t['gpu_cpu'])
                for code,detail,key in [('gpu','Core ML','gpu_active'),('cpu','DirectML','gpu_faster')]:
                    gpu.status.return_value=(code,detail)
                    w.refresh_acceleration()
                    self.assertEqual(w.gpu_status.text(),w.t[key].format(device=detail))
                    self.assertIn(detail,w.gpu_status.toolTip())
                w.language.setCurrentIndex(w.language.findData('pt'))
                self.assertEqual(w.gpu_status.text(),w.t['gpu_faster'])
                w.write_text.click()
                draft=w.text_dialog
                self.assertIn(w.t['gpu_speed'],draft.speed_hint.text())
                draft.voice_button.click()
                self.assertIn(w.t['gpu_speed'],draft.picker.speed_hint.text())
                draft.picker.reject()
                draft.reject()
                gpu.calibrate.assert_not_called()
            finally:w.close()

    def test_gpu_preference(self):
        import tempfile
        from unittest.mock import patch,Mock
        from app import acceleration as accel
        device=accel.devices.Device('cuda13',0,'Test NVIDIA','13.3',4095)
        signal=np.sin(np.arange(48000)*.01).astype('float32')
        cpu=Mock(return_value=signal)
        with tempfile.TemporaryDirectory() as d,patch.dict(vars(accel)), \
                patch.object(accel.devices,'detect',return_value=device) as detect, \
                patch.object(accel,'_available',return_value=True), \
                patch.object(accel,'_benchmark',side_effect=[(1.,1.3),(1.,.4)]) as bench, \
                patch.object(accel,'_run_gpu',return_value=signal) as run:
            data=Path(d)
            accel.configure(data)
            self.assertEqual(accel.preference(),'auto')
            accel.set_preference('cpu')
            accel.decode({},cpu)
            bench.assert_not_called()
            cpu.assert_called_once_with()
            accel.set_preference('auto')
            self.assertEqual(accel.calibrate(force=True),('cpu','CUDA'))
            self.assertEqual(accel.timings(),(1.,1.3))
            accel.set_preference('gpu')
            accel.configure(data)
            self.assertEqual(accel.status(),('gpu','CUDA'))
            self.assertIs(accel.decode({},cpu),signal)
            run.assert_called_once()
            self.assertEqual(bench.call_count,1)
            accel.set_preference('cpu')
            self.assertEqual(accel.calibrate(force=True),('cpu',''))
            accel.configure(data)
            self.assertEqual(accel.preference(),'cpu')
            accel.set_preference('auto')
            self.assertEqual(accel.status(),('gpu','CUDA'))
            accel.set_preference('gpu')
            detect.return_value=None
            accel.configure(data)
            self.assertFalse(accel.gpu_selectable())
            self.assertEqual(accel.status(),('cpu',''))
            with self.assertRaises(ValueError):accel.set_preference('gpu')
            (data/'processing.txt').write_bytes(b'\xff')
            accel.configure(data)
            self.assertEqual(accel.preference(),'auto')

    def test_gpu_switch_window(self):
        import tempfile
        from unittest.mock import patch
        from app import desktop as ui,acceleration as accel
        device=accel.devices.Device('cuda13',0,'Test NVIDIA','13.3',4095)
        signal=np.sin(np.arange(48000)*.01).astype('float32')
        with tempfile.TemporaryDirectory() as d,patch.dict(vars(accel)), \
                patch.object(accel.devices,'detect',return_value=device), \
                patch.object(accel,'_available',return_value=True), \
                patch.object(accel,'_benchmark',return_value=(1.,.4)), \
                patch.object(accel,'_run_gpu',side_effect=MemoryError('VRAM')):
            app,w=ui.create(Path(d))
            try:
                self.assertEqual(w.processing.currentData(),'auto')
                self.assertEqual(w.gpu_name.text(),device.name)
                w.processing.setCurrentIndex(w.processing.findData('gpu'))
                w.language.setCurrentIndex(w.language.findData('pt'))
                self.assertEqual(w.processing.currentData(),'gpu')
                self.assertEqual(w.processing.currentText(),w.t['processor_gpu'])
                results=[]
                with patch.object(w,'device_notice') as notice:
                    w.background(lambda:accel.decode({},lambda:signal),results.append)
                    self.assertFalse(w.processing.isEnabled())
                    self.wait_save(w)
                    self.assertIs(results[0],signal)
                    w.refresh_acceleration()
                    notice.assert_called_once_with(w.t['gpu_fallback'],warning=True)
                    item=w.processing.model().item(w.processing.findData('gpu'))
                    self.assertFalse(item.isEnabled())
                    self.assertEqual(w.gpu_status.text(),w.t['gpu_failed'])
                    w.gpu_button.click()
                    self.wait_save(w)
                    self.assertTrue(item.isEnabled())
                    self.assertEqual(accel.status(),('gpu','CUDA'))
                    self.assertIn('0,40 s',notice.call_args.args[0])
                    w.processing.setCurrentIndex(w.processing.findData('cpu'))
                    self.assertEqual(w.gpu_status.text(),'CPU')
                    self.assertEqual(Path(d,'processing.txt').read_text(),'cpu')
            finally:w.close()

    def test_gpu_detection(self):
        import tempfile
        from unittest.mock import patch,Mock
        from app import acceleration as accel
        inputs={'speech_tokens':np.ones((1,150),dtype=np.int64)}
        samples=np.arange(48000,dtype=np.float32)*.00001
        cpu=Mock(return_value=samples)
        with tempfile.TemporaryDirectory() as d,patch.dict(vars(accel)), \
                patch.object(accel.devices,'detect',return_value=None) as detect, \
                patch.object(accel,'_available',return_value=False) as available, \
                patch.object(accel,'_benchmark') as benchmark,patch.object(accel,'_run_gpu') as run:
            data=Path(d)
            accel.configure(data)
            self.assertEqual(accel.status(),('cpu',''))
            np.testing.assert_array_equal(accel.decode(inputs,cpu),samples)
            cpu.assert_called_once_with()
            detect.return_value=accel.devices.Device('cuda13',0,'Test','13000',4096)
            accel.configure(data)
            self.assertEqual(accel.status(),('missing','CUDA'))
            available.return_value=True
            accel.configure(data)
            self.assertEqual(accel.status(),('pending','CUDA'))
            benchmark.assert_not_called()
            run.assert_not_called()

    def test_gpu_benchmark(self):
        import tempfile
        from unittest.mock import patch
        from app import acceleration as accel
        device=accel.devices.Device('cuda13',0,'Test','13000',4096)
        with tempfile.TemporaryDirectory() as d,patch.dict(vars(accel)), \
                patch.object(accel.devices,'detect',return_value=device), \
                patch.object(accel,'_available',return_value=True), \
                patch.object(accel,'_benchmark',side_effect=[(1.,.92),(1.,.85),RuntimeError('invalid audio')]) as bench:
            data=Path(d)
            accel.configure(data)
            accel.calibrate(force=True)
            self.assertEqual(accel.status(),('cpu','CUDA'))
            accel.calibrate(force=True)
            self.assertEqual(accel.status(),('gpu','CUDA'))
            accel.shutdown()
            accel.configure(data)
            self.assertEqual(accel.status(),('gpu','CUDA'))
            self.assertEqual(bench.call_count,2)
            accel.calibrate(force=True)
            self.assertEqual(accel.status(),('failed','CUDA'))
            self.assertEqual(bench.call_count,3)
            accel.configure(data)
            self.assertEqual(accel.status(),('pending','CUDA'))
            self.assertEqual(bench.call_count,3)

    def test_gpu_decode_fallback(self):
        import tempfile
        from unittest.mock import patch,Mock
        from app import acceleration as accel
        device=accel.devices.Device('cuda13',0,'Test','13000',4096)
        inputs={'speech_tokens':np.ones((1,150),dtype=np.int64)}
        original=np.arange(48000,dtype=np.float32)*.00001
        accelerated=original[::-1].copy()
        cpu=Mock(return_value=original)
        with tempfile.TemporaryDirectory() as d,patch.dict(vars(accel)), \
                patch.object(accel.devices,'detect',return_value=device), \
                patch.object(accel,'_available',return_value=True), \
                patch.object(accel,'_benchmark',return_value=(1.,.45)), \
                patch.object(accel,'_run_gpu',side_effect=[accelerated,RuntimeError('device lost')]) as run:
            accel.configure(Path(d))
            accel.calibrate(force=True)
            np.testing.assert_array_equal(accel.decode(inputs,cpu),accelerated)
            cpu.assert_not_called()
            run.assert_called_once_with(inputs)
            np.testing.assert_array_equal(accel.decode(inputs,cpu),original)
            self.assertEqual(accel.status(),('failed','CUDA'))
            cpu.assert_called_once_with()
            np.testing.assert_array_equal(accel.decode(inputs,cpu),original)
            self.assertEqual(run.call_count,2)
            self.assertEqual(cpu.call_count,2)
            # A temporary worker failure must not permanently disable CUDA.
            accel.configure(Path(d))
            self.assertEqual(accel.status(),('pending','CUDA'))
            accel.set_preference('cpu')
            accel.configure(Path(d))
            accel.decode(inputs,cpu)
            self.assertEqual(run.call_count,2)
            self.assertEqual(cpu.call_count,3)
            accel.set_preference('auto')
            run.side_effect=[accelerated]
            np.testing.assert_array_equal(accel.decode(inputs,cpu),accelerated)
            self.assertEqual(accel.status(),('gpu','CUDA'))
            self.assertEqual(run.call_count,3)
            self.assertEqual(cpu.call_count,3)

    def test_gpu_calibration_steps(self):
        import tempfile
        from app import acceleration as accel,chatter
        from app.progress import tracking
        from unittest.mock import patch,Mock
        encoder,decoder=Mock(),Mock()
        encoder.run.return_value=[None,np.ones((1,100)),np.zeros((1,192)),np.zeros((1,200,80))]
        tone=np.sin(np.arange(48000)*.03).astype('float32')
        decoder.run.return_value=[tone]
        progress=[]
        with tempfile.TemporaryDirectory() as d,patch.object(accel,'_data',Path(d)), \
                patch.object(accel.reference_models,'check'),patch.object(chatter,'_codec',return_value=(encoder,None)), \
                patch.object(chatter,'_cpu_decoder',return_value=decoder),patch.object(accel,'_run_gpu',return_value=tone), \
                tracking(lambda *event:progress.append(event)):
            accel._benchmark()
        self.assertEqual(progress,[('gpu_test',n,6) for n in range(1,7)])

    def test_gpu_provider_options(self):
        from app import gpu_worker
        from unittest.mock import Mock
        for kind,name in [('cuda13','CUDAExecutionProvider'),('cuda12','CUDAExecutionProvider'),
                          ('dml','DmlExecutionProvider'),('coreml','CoreMLExecutionProvider')]:
            ort=Mock()
            ort.get_available_providers.return_value=[name,'CPUExecutionProvider']
            net=ort.InferenceSession.return_value
            net.get_providers.return_value=[name,'CPUExecutionProvider']
            self.assertIs(gpu_worker.session(ort,'example',kind,2,1536),net)
            opts=ort.InferenceSession.call_args.kwargs
            provider,settings=opts['providers'][0]
            self.assertEqual(provider,name)
            if kind.startswith('cuda'):
                self.assertEqual(settings['gpu_mem_limit'],1536*1024**2)
                self.assertEqual(settings['device_id'],2)
                self.assertEqual(settings['use_tf32'],'0')
            elif kind=='dml':
                self.assertFalse(opts['sess_options'].enable_mem_pattern)
                self.assertEqual(settings['device_id'],2)
            else:self.assertEqual(settings['MLComputeUnits'],'CPUAndGPU')
            net.get_providers.return_value=['CPUExecutionProvider']
            with self.assertRaises(RuntimeError):gpu_worker.session(ort,'example',kind,2,1536)

    def test_gpu_bad_audio(self):
        from app import acceleration
        features=np.zeros((1,200,80),'float32')
        inputs={'speech_tokens':np.ones((1,150)), 'speaker_features':features}
        for signal in [np.full(48000,np.nan),np.zeros(48000),np.ones(30000),np.ones(48000)*50]:
            self.assertFalse(acceleration._valid(signal,inputs))
        self.assertTrue(acceleration._valid(np.sin(np.arange(48000)*.01),inputs))

    def test_gpu_step_progress(self):
        from app import chatter
        from app.progress import tracking,speech_line
        from unittest.mock import Mock,patch
        encoder,decoder=Mock(),Mock()
        encoder.run.return_value=[np.ones((1,50),'int64')]
        decoder.run.return_value=[np.full(48000,.2,'float32')]
        prompt=(None,np.zeros((1,1)),None,None)
        readings=[]
        with patch.object(chatter,'_codec',return_value=(encoder,decoder)), \
                patch.object(chatter,'_prompt',return_value=prompt), \
                tracking(lambda *event:readings.append(event)),speech_line(0,1):
            chatter.convert('.',np.ones(48000),24000,np.ones(96000),24000)
        self.assertEqual(readings,[('dubbing',step/5,1) for step in (1,2,3,4)])

    def test_progress_direction(self):
        from app import activity
        from unittest.mock import patch
        from PySide6.QtWidgets import QApplication,QLabel
        app=QApplication.instance() or QApplication([])
        bar=activity.ActivityBar(QLabel())
        bar.setFixedWidth(320)
        def filled():
            image=bar.grab().toImage()
            y=image.height()//2
            return [x/image.width() for x in range(image.width()) if image.pixelColor(x,y).green()<150]
        with patch.object(activity,'monotonic') as clock:
            try:
                for direction in (activity.Qt.LeftToRight,activity.Qt.RightToLeft):
                    bar.setLayoutDirection(direction)
                    clock.return_value=100.
                    bar.begin('Working')
                    app.processEvents()
                    centers=[]
                    for elapsed in (.1,.55,1.15,1.65,2.05):
                        clock.return_value=100.+elapsed
                        bar.tick()
                        stripe=filled()
                        self.assertTrue(stripe)
                        centers.append((stripe[0]+stripe[-1])/2)
                    self.assertTrue(all(x<y for x,y in zip(centers[:3],centers[1:4])))
                    self.assertGreater(centers[3],.90)
                    self.assertLess(centers[4],.15)
                    bar.advance('Rendering',1,4)
                    quarter=filled()
                    self.assertLess(quarter[0],.02)
                    self.assertAlmostEqual(quarter[-1],.25,delta=.01)
                    clock.return_value+=1.3
                    bar.tick()
                    bar.advance('Rendering',2,10)
                    bar.advance('Rendering')
                    self.assertEqual(filled(),quarter)
                    self.assertIn('25%',bar.status.text())
                    bar.advance('Rendering',3,4)
                    self.assertAlmostEqual(filled()[-1],.75,delta=.01)
                    bar.advance('Saving',1,10)
                    self.assertAlmostEqual(filled()[-1],.10,delta=.01)
                    bar.finish()
            finally:
                bar.finish()
                bar.close()

    def test_demo_progress(self):
        import time,tempfile
        from threading import Event
        from unittest.mock import patch
        from app import desktop as ui
        hold=Event()
        def demo(*args):
            hold.wait(6)
            return (np.ones(100),24000)
        with tempfile.TemporaryDirectory() as d,patch.object(engine,'preview_voice',side_effect=demo), \
                patch.object(ui.Window,'play') as play:
            app,w=ui.create(Path(d))
            try:
                w.voice_button.click()
                app.processEvents()
                v=w.picker
                v.demos[10].click()
                app.processEvents()
                self.assertTrue(v.bar.isVisible())
                self.assertTrue(v.bar.timer.isActive())
                self.assertEqual((v.bar.minimum(),v.bar.maximum()),(0,0))
                self.assertIn(v.t['busy'],v.notice.text())
                self.assertIn('Sara',v.notice.text())
                image=v.bar.grab().toImage()
                v.bar.started-=1.1
                v.bar.tick()
                app.processEvents()
                self.assertIn('00:01',v.notice.text())
                self.assertNotEqual(v.bar.grab().toImage(),image)
            finally:
                hold.set()
                until=time.monotonic()+6
                while v.worker and time.monotonic()<until:
                    app.processEvents()
                    time.sleep(.005)
                # Dismiss the modal picker before closing the test's main window.
                # Otherwise it can grab input from the next offscreen menu test.
                v.reject()
                w.close()
            self.assertIsNone(v.worker)
            self.assertFalse(v.bar.timer.isActive())
            self.assertTrue(v.bar.isHidden())
            self.assertEqual(v.notice.text(),'')
            play.assert_called_once()


    def test_long_capture_and_import(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.object(ui.miniaudio,'CaptureDevice') as mic:
            d=Path(tmp)
            app,w=ui.create(d)
            try:
                self.assertTrue(w.start_recording(('test',None,None)))
                stream=mic.return_value.start.call_args.args[0]
                block=np.full(16000,8192,dtype='<i2')
                for i in range(300):
                    stream.send(block)
                w.record_tick()
                self.assertIsNotNone(w.capture)
                stream.send(-block)
                w.record_tick()
                self.assertIn('5:01',w.filelabel.text())
                w.record.click()
                self.assertEqual(len(w.audio),301*16000)
                path=d/'long.wav'
                with patch.object(ui.QFileDialog,'getSaveFileName',return_value=(str(path),'wav')):
                    w.save_original.click()
                self.wait_save(w)
                with path.open('rb') as f:
                    decoded=engine.decode_file(f)
                self.assertEqual(len(decoded),301*16000)
                self.assertAlmostEqual(decoded[-1],-.25,places=4)
                self.assertAlmostEqual(decoded[0],.25,places=4)
            finally:
                w.close()

    def test_long_video_timeline(self):
        import av
        buf=io.BytesIO()
        with av.open(buf,'w',format='mp4') as container:
            video=container.add_stream('mpeg4',rate=1)
            video.width=video.height=64
            audio=container.add_stream('aac',rate=16000)
            audio.layout='mono'
            for i in (0,1199,1200):
                frame=av.VideoFrame.from_ndarray(np.zeros((64,64,3),dtype='uint8'),format='rgb24')
                frame.pts=i
                for packet in video.encode(frame):container.mux(packet)
            for packet in video.encode(None):container.mux(packet)
            signal=np.sin(np.arange(16000)*.17).astype('float32')
            sound=av.AudioFrame.from_ndarray(signal[None,:],format='flt',layout='mono')
            sound.sample_rate=16000
            sound.pts=1198*16000
            for packet in audio.encode(sound):container.mux(packet)
            for packet in audio.encode(None):container.mux(packet)
        samples=engine.decode(buf.getvalue())
        self.assertEqual(len(samples),1201*16000)
        self.assertTrue(np.all(samples[:1197*16000]==0))
        self.assertGreater(float(samples[1198*16000:1199*16000].max()),.5)
        self.assertTrue(np.all(samples[1200*16000:]==0))

    def test_long_subtitles(self):
        import tempfile
        from app import desktop,srt
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'long.srt'
            segments=[dict(start=i*10,end=i*10+2.25,translation='Hello') for i in range(401)]
            text=desktop.subtitles(segments)
            self.assertIn('01:00:00,000 --> 01:00:02,250',text)
            f.write_text(text,encoding='utf-8')
            cues=srt.read(f)
            self.assertEqual(len(cues),401)
            self.assertEqual(cues[-1]['end'],4002.25)
            job=srt.prepare([cues[31]],'en','pt')
            self.assertTrue(job['segments'][0]['translation'])
            lines=[SimpleNamespace(**g,voice=0) for g in job['segments']]
            data,_=engine.render(SimpleNamespace(duration=job['duration'],segments=lines,dst='pt'))
            with wave.open(io.BytesIO(data)) as wav:
                self.assertEqual(wav.getnframes(),round(312.25*engine.RATE))
                wav.setpos(310*engine.RATE)
                self.assertTrue(any(wav.readframes(2*engine.RATE)))

    def test_other_versions_menu(self):
        import tempfile
        from unittest.mock import patch
        from PySide6.QtTest import QTest
        from app import desktop as ui
        expected=[
            ('Linux','https://antoniofradique.net/voiceland-linux'),
            ('Windows Portable','https://antoniofradique.net/voiceland-windows-portable'),
            ('Mac Universal','https://antoniofradique.net/voiceland-mac-universal'),
            ('Windows','https://antoniofradique.net/voiceland-windows'),
        ]
        with tempfile.TemporaryDirectory() as d,patch.object(ui.QDesktopServices,'openUrl') as launch:
            app,w=ui.create(Path(d))
            try:
                w.resize(1140,660)
                for lang in ui.LANGUAGES:
                    w.language.setCurrentIndex(w.language.findData(lang))
                    app.processEvents()
                    self.assertEqual(w.versions.text(),w.t['other_versions'])
                    self.assertTrue(w.versions.isVisible())
                    self.assertLess(w.social[-1].mapTo(w,w.social[-1].rect().bottomRight()).y(),w.height())
                    menu=w.versions.menu()
                    self.assertEqual([a.text() for a in menu.actions()],[name for name,url in expected])
                    launch.assert_not_called()
                    for action,(_,url) in zip(menu.actions(),expected):
                        action.trigger()
                        launch.assert_called_once_with(ui.QUrl(url))
                        launch.reset_mock()
                    if lang=='pt':
                        self.assertEqual(w.versions.text(),'Outras versões')
                        def select_portable():
                            try:
                                # Send real movement events to the offscreen menu.
                                # Its platform cursor may stay on the last popup.
                                from PySide6.QtGui import QMouseEvent
                                from PySide6.QtCore import QEvent,QPointF,QPoint
                                pos=menu.actionGeometry(menu.actions()[1]).center()
                                for y in range(1,pos.y()+1,3):
                                    pt=QPoint(pos.x(),y)
                                    app.sendEvent(menu,QMouseEvent(QEvent.MouseMove,QPointF(pt),
                                        QPointF(menu.mapToGlobal(pt)),ui.Qt.NoButton,ui.Qt.NoButton,ui.Qt.NoModifier))
                                QTest.mouseClick(menu,ui.Qt.LeftButton,pos=pos)
                            finally:menu.close()
                        menu.aboutToShow.connect(lambda:ui.QTimer.singleShot(160,select_portable))
                        QTest.mouseClick(w.versions,ui.Qt.LeftButton)
                        QTest.qWait(400)
                        launch.assert_called_once_with(ui.QUrl(expected[1][1]))
                        launch.reset_mock()
            finally:w.close()

    def test_language_menus(self):
        import tempfile
        from app import desktop as ui
        from app.languages import LANGUAGES, AUDIO, TARGETS
        with tempfile.TemporaryDirectory() as temp:
            app,w=ui.create(Path(temp))
            try:
                self.assertEqual(w.language.currentText(),'English (EN)')
                self.assertEqual(w.source.currentText(),w.t['auto'])
                w.source.setCurrentIndex(w.source.findData('pt'))
                w.target.setCurrentIndex(w.target.findData('bn'))
                for lang in LANGUAGES:
                    w.language.setCurrentIndex(w.language.findData(lang))
                    app.processEvents()
                    self.assertEqual(w.lang,lang)
                    self.assertEqual(w.source.currentText(),'Português (PT)')
                    self.assertEqual(w.target.currentText(),'বাংলা (BD)')
                    self.assertEqual((w.src,w.dst),('pt','bn'))
                    self.assertEqual(w.source.itemText(0),w.t['auto'])
                    for menu,names in [(w.language,LANGUAGES),(w.source,AUDIO),(w.target,TARGETS)]:
                        for code,name in names.items():
                            suffix='BD' if code=='bn' else code.upper()
                            self.assertEqual(menu.itemText(menu.findData(code)),f'{name} ({suffix})')
                self.assertEqual(w.settings.read_text(),'id')
                w.cues=[{}]
                w.build()
                self.assertEqual(w.source.itemText(0),w.t['as_is'])
            finally:
                w.close()

    def test_dialogue(self):
        audio = engine.decode(Path("app/static/conversa.wav").read_bytes())
        result = engine.analyse(audio,"auto","en")
        self.assertEqual(result["src"],"pt")
        self.assertEqual([x["speaker"] for x in result["segments"]],[0,1,0,1])
        for x in result["segments"]:
            self.assertTrue(x["translation"])
            x["voice"] = x["speaker"]
        result_job = SimpleNamespace(duration=result['duration'],dst='en',segments=[SimpleNamespace(**g) for g in result['segments']])
        wav,_ = engine.render(result_job)
        with wave.open(io.BytesIO(wav)) as f:
            sr=f.getframerate()
            self.assertEqual(f.getnframes(),round(result["duration"]*sr))
            self.assertEqual((sr,f.getnchannels(),f.getsampwidth()),(48000,2,3))
            samples=unpack24(f.readframes(f.getnframes()))
        pos=0
        for line in result["segments"]:
            start,end=round(line["start"]*sr),round(line["end"]*sr)
            self.assertFalse(samples[pos:start].any())
            self.assertTrue(samples[start:end].any())
            pos=end
        self.assertFalse(samples[pos:].any())

    def test_greetings(self):
        from app import phrases
        self.assertEqual(list(engine.LANGS),phrases.LANGUAGES)
        for lang in engine.LANGS:
            result=engine.translate(['Hello, how are you?'],'en',lang)
            self.assertEqual(result,engine.translate(['Olá, como estás?'],'pt',lang))
            self.assertEqual(engine.translate(result,lang,'pt'),['Olá, como estás?'])
        self.assertEqual(engine.translate(['Hello!','Hi!'],'en','pt'),['Olá!','Olá!'])
        self.assertEqual(engine.translate(['Bom dia!','Olá!'],'pt','zh'),['早上好！','你好！'])
        self.assertEqual(engine.translate(['Good evening!','Good night!'],'en','zh'),['晚上好！','晚安！'])
        self.assertIsNone(phrases.equivalent('Olá, sou a Ana.','pt','en'))
        self.assertIsNone(phrases.equivalent('Olá, Luís!','pt','fr'))
        self.assertEqual(engine.translate(['Olé!'],'pt','pt'),['Olé!'])

    def test_accent_and_retry(self):
        from app import chatter
        from unittest.mock import patch
        class Codec:
            def encode(self,text):return SimpleNamespace(ids=list(text))
        def pieces(text):
            return [''.join(p) for p in chatter._phrases(text,'pt',None,Codec())]
        self.assertEqual(pieces('Olá!'),['[pt]ola\u0301!'])
        self.assertEqual(pieces('Olá!'),pieces('OLA\u0301!'))
        self.assertNotEqual(pieces('Olá!'),pieces('Olé!'))
        self.assertEqual(pieces("Olá, como estás?"),['[pt]ola\u0301, como esta\u0301s?'])
        self.assertTrue(all(len(p)<180 for p in pieces("Olá! "*100)))
        x=np.ones(24000*8,dtype='float32')
        with patch.object(chatter,'_load',return_value=(Codec(),)), \
                patch.object(chatter,'_prompt',return_value=True), \
                patch.object(chatter,'_line',side_effect=[chatter.Unfinished(),x]) as line:
            out,rate=chatter.speak('.', 'Olá!','pt',x,24000)
            self.assertEqual(rate,24000)
            self.assertEqual(line.call_count,2)
            self.assertEqual(len(x),len(out))

    def test_direct_voice(self):
        from unittest.mock import patch
        from app import voice_pack,reference_models,chatter
        v=voice_pack.Reference(Path('.'),'Sample','a.mp3',14,1.,1.,'a'*64)
        x=np.sin(np.arange(24000,dtype=np.float32)*.17)
        with patch.object(reference_models,'present',return_value=True), \
                patch.object(voice_pack.Reference,'original',return_value=(x,24000)), \
                patch.object(chatter,'speak',return_value=(x,24000)) as direct:
            self.assertTrue(engine.direct_voice('pt',v))
            self.assertFalse(engine.direct_voice('bn',v))
            self.assertFalse(engine.direct_voice('id',v))
            self.assertFalse(engine.direct_voice('pt',engine.quality_voice(v,False)))
            samples,ratio=engine.timed_voice('Olá','pt',v,32000)
            self.assertEqual(direct.call_count,1)
            self.assertLessEqual(len(samples),32000)
            self.assertAlmostEqual(ratio,1.5)

    def test_private_prompt(self):
        import tempfile
        from app import cloning
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            p=cloning.Profile('Test',np.zeros(256),1,'a'*32)
            cloning.save(folder,p)
            self.assertIsNone(cloning.load(folder)[p.key].prompt)
            p.prompt=bytes(150000)
            cloning.save(folder,p)
            self.assertEqual(cloning.load(folder)[p.key].prompt,p.prompt)

    def test_all_languages(self):
        for lang in engine.LANGS:
            with self.subTest(lang=lang):
                lines=engine.translate(["Good morning, how are you?"],"en",lang)
                self.assertTrue(lines[0])
                self.assertNotIn("▁",lines[0])
                self.assertTrue(engine.translate(lines,lang,"en")[0])
                for i in [0,1]:
                    signal,sr=engine.speak(lines[0],lang,i)
                    self.assertGreater(len(signal),sr*.2)
                    self.assertTrue(np.isfinite(signal).all())

    def test_invalid_audio(self):
        with self.assertRaises(engine.UserError):
            engine.decode(b"invalid")

    def test_installer_leaves_verified_model_untouched(self):
        import setup_models
        path = setup_models.BASE / 'segment.onnx'
        before = path.stat().st_mtime_ns
        setup_models.diarization(None)
        self.assertEqual(before,path.stat().st_mtime_ns)
        self.assertIsNotNone(engine.diarizer())

    def test_mp4_with_delayed_sound(self):
        import av
        buf=io.BytesIO()
        with av.open(buf,'w',format='mp4') as container:
            video=container.add_stream('mpeg4',rate=10)
            video.width=video.height=64
            audio=container.add_stream('aac',rate=16000)
            audio.layout='mono'
            for i in range(30):
                frame=av.VideoFrame.from_ndarray(np.zeros((64,64,3),dtype='uint8'),format='rgb24')
                frame.pts=i
                for packet in video.encode(frame): container.mux(packet)
            for packet in video.encode(None): container.mux(packet)
            signal=np.sin(np.arange(16000)*.17).astype('float32')
            sound=av.AudioFrame.from_ndarray(signal[None,:],format='flt',layout='mono')
            sound.sample_rate=16000
            sound.pts=16000
            for packet in audio.encode(sound):container.mux(packet)
            for packet in audio.encode(None):container.mux(packet)
        samples=engine.decode(buf.getvalue())
        self.assertEqual(len(samples),48000)
        self.assertLess(float(np.max(abs(samples[:14000]))),.01)
        self.assertGreater(float(np.max(abs(samples[17000:31000]))),.5)
        self.assertLess(float(np.max(abs(samples[34000:]))),.01)

    def test_concurrent_model_install(self):
        import setup_models, tempfile, subprocess, sys
        with tempfile.TemporaryDirectory() as folder:
            gate = Path(folder)
            with setup_models.installation_lock(gate):
                child = subprocess.Popen([sys.executable,'-u','-c',
                    'import setup_models as s,sys; from pathlib import Path; '
                    'lock=s.installation_lock(Path(sys.argv[1])); lock.__enter__(); '
                    'print("acquired"); lock.__exit__(None,None,None)',folder],
                    stdout=subprocess.PIPE,text=True)
                self.assertIn('Waiting',child.stdout.readline())
                self.assertIsNone(child.poll())
            out,_=child.communicate(timeout=10)
            self.assertEqual('acquired',out.strip())
            self.assertEqual(0,child.returncode)

    def test_application_update_banner(self):
        import time,tempfile
        from app import desktop as ui
        from unittest.mock import Mock,patch
        api=Mock(VERSION='1.2.23')
        api.probe_application.return_value=release=SimpleNamespace(version='1.2.24')
        api.probe_updates.side_effect=TimeoutError
        with tempfile.TemporaryDirectory() as d:
            app,w=ui.create(Path(d),api)
            try:
                # A language change or results page must not overwrite the queue.
                w.language.setCurrentIndex(w.language.findData('pt'))
                for _ in range(200):
                    app.processEvents()
                    if not w.probe_timer.isActive():break
                    time.sleep(.01)
                self.assertIs(w.release,release)
                self.assertTrue(w.notice.isVisible())
                self.assertEqual(w.update_button.text(),'Atualizar Voiceland')
                self.assertIn('1.2.24',w.update_label.text())
                api.apply_application.assert_not_called()
                with patch.object(w,'warn') as warn:
                    api.apply_application.side_effect=OSError()
                    w.update_button.click()
                    self.wait_save(w)
                    warn.assert_called_once()
                    self.assertIs(w.release,release)
                    api.apply_application.side_effect=None
                    w.update_button.click()
                    self.wait_save(w)
                    api.apply_application.assert_called_with(release)
                    self.assertTrue(w.updated)
                    self.assertEqual(w.update_button.text(),'Reiniciar agora')
                w.plain_text='Save this first'
                with patch.object(ui.QMessageBox,'question',return_value=ui.QMessageBox.StandardButton.No):
                    w.update_button.click()
                    self.assertFalse(w.restart_requested)
                w.plain_text=None
                w.update_button.click()
                self.assertTrue(w.restart_requested)
            finally:w.close()

    def test_application_defer_and_components(self):
        import time,tempfile
        from app import desktop as ui
        from unittest.mock import Mock
        api=Mock(VERSION='1.2.23')
        api.probe_application.return_value=SimpleNamespace(version='1.3.0')
        api.probe_updates.return_value=(None,None,None,['component'])
        with tempfile.TemporaryDirectory() as d:
            app,w=ui.create(Path(d),api)
            try:
                for _ in range(100):
                    app.processEvents()
                    if not w.probe_timer.isActive():break
                    time.sleep(.01)
                self.assertIsNotNone(w.release)
                w.defer_button.click()
                self.assertIsNone(w.release)
                self.assertEqual(w.change_list.currentText(),'component')
                w.defer_button.click()
                self.assertFalse(w.notice.isVisible())
                api.apply_application.assert_not_called()
                api.apply_updates.assert_not_called()
            finally:w.close()

    def test_application_manifest(self):
        from app import releases
        import json
        from unittest.mock import patch
        manifest=dict(format=1,version='1.10.0',commit='a'*40,sha256='b'*64,size=100)
        def probe(current,**kw):
            with patch.object(releases,'_get',return_value=io.BytesIO(json.dumps(manifest|kw).encode())):
                return releases.probe(current)
        self.assertEqual(probe('1.9.9').version,'1.10.0')
        self.assertIsNone(probe('1.10.0'))
        self.assertIsNone(probe('2.0.0'))
        for invalid in [dict(commit='../../bad'),dict(size=-1),dict(sha256=''),dict(version='2.0.0-beta')]:
            with self.assertRaises(ValueError):probe('1.0.0',**invalid)

    def test_application_staging(self):
        from app import releases
        from app.progress import tracking
        import tempfile,zipfile,hashlib
        from unittest.mock import patch,Mock
        def payload(extra=None):
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as archive:
                for name in releases.REQUIRED:
                    archive.writestr(name,"VERSION='1.2.24'" if name=='start.py' else '')
                if extra:archive.writestr(extra,'invalid')
            return buf.getvalue()
        with tempfile.TemporaryDirectory() as d:
            home=Path(d)
            root=home/'releases'
            root.mkdir()
            pointer=root/'current'
            pointer.write_text('1.2.22-previous')
            old=(home/'voice-profiles')
            old.mkdir()
            (old/'keep').write_text('recording')
            package=payload()
            release=releases.Release('1.2.24','f'*40,hashlib.sha256(package).hexdigest(),len(package))
            validation=Mock()
            def install(data):
                with patch.object(releases,'_get',return_value=io.BytesIO(data)):
                    releases.install(home,'1.2.23',release,validation)
            for bad in (package[:-1],b'x'+package[1:],package+b'x'):
                with self.assertRaises(ValueError):install(bad)
            validation.assert_not_called()
            for name in ('app/../../escape','/absolute','app/C:drive','app/CON.py','app/..\\escape','Data/active'):
                target=Path(tempfile.mkdtemp(dir=d))
                with self.assertRaises(ValueError):releases.unpack(payload(name),target,release.version)
            validation.side_effect=RuntimeError()
            with self.assertRaises(RuntimeError):install(package)
            self.assertEqual(pointer.read_text(),'1.2.22-previous')
            validation.side_effect=lambda root:(root/'active').write_text('packages')
            steps=[]
            with tracking(lambda stage,n,total:steps.append(n)):install(package)
            self.assertEqual(steps,sorted(steps))
            self.assertEqual(steps[-1],100)
            self.assertTrue((root/pointer.read_text()/'app/desktop.py').is_file())
            self.assertEqual((old/'keep').read_text(),'recording')
            install(package)
            self.assertEqual(validation.call_count,2)

    def test_update_prompt(self):
        import os, tempfile, time
        from unittest.mock import Mock
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app.desktop import create
        api=Mock()
        plan=(None,None,None,['sentencepiece 0.2.2 → 0.2.3'])
        api.probe_updates.return_value=plan
        def wait(app,window):
            for _ in range(500):
                app.processEvents()
                if not window.worker and not window.probe_timer.isActive():return
                time.sleep(.01)
            self.fail('Background operation timeout')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            app,w=create(root,api)
            wait(app,w)
            self.assertTrue(w.notice.isVisible())
            w.defer_button.click()
            api.apply_updates.assert_not_called()
            self.assertFalse(w.notice.isVisible())
            w.close()
            app,w=create(root,api)
            wait(app,w)
            self.assertTrue(w.notice.isVisible())
            w.update_button.click()
            wait(app,w)
            api.apply_updates.assert_called_once_with(plan)
            self.assertTrue(w.updated)
            w.close()
            api.probe_updates.side_effect=TimeoutError()
            app,w=create(root,api)
            wait(app,w)
            self.assertTrue(w.isEnabled())
            self.assertFalse(w.notice.isVisible())
            w.close()
    def test_microphone_workflow(self):
        import os, tempfile, time
        from unittest.mock import patch, Mock
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app import desktop as ui
        from array import array
        def wait(dialog):
            until = time.monotonic()+5
            while dialog.timer.isActive():
                self.assertLess(time.monotonic(),until)
                app.processEvents()
                time.sleep(.01)
            app.processEvents()
        with tempfile.TemporaryDirectory() as folder, patch.object(ui,'inputs',return_value=[]) as find, patch.object(ui.miniaudio,'CaptureDevice') as capture:
            app,w = ui.create(Path(folder))
            w.warn = Mock()
            w.audio = original = np.ones(16000,dtype=np.float32)
            w.record.click()
            dlg = w.input_dialog
            wait(dlg)
            self.assertEqual(dlg.message.text(),w.t['no_input'])
            self.assertFalse(dlg.start.isEnabled())
            capture.assert_not_called()
            self.assertTrue(w.pick.isEnabled())
            find.return_value = [('Mic A',1,None),('Mic B',2,ui.miniaudio.Backend.WASAPI)]
            dlg.refresh.click()
            wait(dlg)
            self.assertTrue(dlg.start.isEnabled())
            dlg.selector.setCurrentIndex(1)
            capture.side_effect = ui.miniaudio.MiniaudioError('failed to init device',-1)
            dlg.start.click()
            self.assertEqual(dlg.message.text(),w.t['input_error'])
            self.assertIsNone(w.capture)
            self.assertIs(w.audio,original)
            capture.side_effect = None
            capture.return_value.start.side_effect = RuntimeError('busy')
            dlg.start.click()
            capture.return_value.close.assert_called_once()
            self.assertIsNone(w.capture)
            capture.return_value.start.side_effect = None
            dlg.start.click()
            capture.assert_called_with(nchannels=1,sample_rate=16000,buffersize_msec=40,device_id=2,backends=[ui.miniaudio.Backend.WASAPI])
            self.assertFalse(w.pick.isEnabled())
            self.assertFalse(w.language.isEnabled())
            stream = capture.return_value.start.call_args.args[0]
            stream.send(array('h',[8192]*16000))
            w.record.click()
            self.assertTrue(w.pick.isEnabled())
            self.assertTrue(w.language.isEnabled())
            self.assertTrue(w.translate.isEnabled())
            self.assertTrue(np.all(w.audio == .25))
            w.warn.assert_not_called()
            good = w.audio
            w.start_recording(find.return_value[0])
            w.last_frame -= 5
            w.record_tick()
            self.assertIsNone(w.capture)
            w.warn.assert_called_with(w.t['lost'])
            self.assertIs(w.audio,good)
            w.start_recording(find.return_value[0])
            capture.return_value.start.call_args.args[0].send(array('h',[0]*16000))
            w.record.click()
            self.assertIs(w.audio,good)
            w.warn.assert_called_with(w.t['silent'])
            w.close()

    def test_capture_backend(self):
        from app import desktop as ui
        from unittest.mock import patch
        with patch.object(ui.sys,'platform','win32'), patch.object(ui.miniaudio,'Devices') as api:
            api.return_value.backend='WinMM'
            api.return_value.get_captures.side_effect = [[],[{'name':'USB','id':42}]]
            self.assertEqual(ui.inputs(),[('USB',42,ui.miniaudio.Backend.WINMM)])
            api.return_value.get_captures.side_effect = RuntimeError('denied')
            self.assertIsNone(ui.inputs())

    def test_media_folder(self):
        import tempfile
        from unittest.mock import patch, Mock
        from app import desktop as ui
        with tempfile.TemporaryDirectory() as d, \
                patch.object(ui.QFileDialog,'getSaveFileName') as save, \
                patch.object(ui.QFileDialog,'getOpenFileName',return_value=('','')) as opened, \
                patch.object(ui.QDesktopServices,'openUrl',return_value=True) as explore, \
                patch.object(ui.QStandardPaths,'writableLocation',return_value=str(Path(d)/'Música #1')):
            root=Path(d)/'Data'
            root.mkdir()
            (root/'last-audio-folder.txt').write_text(str(root),encoding='utf-8')
            media=Path(d)/'Música #1'/'Voiceland'
            app,w=ui.create(root)
            w.warn=Mock()
            w.pick.click()
            self.assertEqual(opened.call_args.args[2],str(w.uploads))
            self.assertIn('*.srt',opened.call_args.args[3])
            self.assertTrue(media.is_dir())
            w.folder_button.click()
            self.assertEqual(Path(explore.call_args.args[0].toLocalFile()),media)
            w.clone_button.click()
            w.voice_dialog.pick.click()
            self.assertEqual(opened.call_args.args[2],str(w.uploads))
            self.assertNotIn('*.srt',opened.call_args.args[3])
            w.voice_dialog.close()
            save.side_effect=lambda parent,title,suggested,formats:(suggested,'')
            w.recorded=True
            w.audio=np.full(16000,.25,dtype=np.float32)
            w.save_recording()
            self.wait_save(w)
            self.assertTrue((w.uploads/'Voiceland-original.wav').is_file())
            w.job=dict(src='pt',dst='en',duration=1,segments=[
                dict(start=0,end=1,speaker=0,text='Voz',translation='Voice')])
            w.voices=[0]
            w.rendered=(ui.ASSETS/'conversa.wav').read_bytes()
            w.build()
            w.savewav.click()
            self.wait_save(w)
            self.assertEqual((w.generated/'Voiceland-en.wav').read_bytes(),w.rendered)
            w.export('srt')
            self.wait_save(w)
            self.assertIn('Voice',(w.generated/'Voiceland-en.srt').read_text(encoding='utf-8'))
            w.export('srt')
            self.wait_save(w)
            self.assertTrue((w.generated/'Voiceland-en (2).srt').is_file())
            save.side_effect=None
            save.return_value=('','')
            w.savewav.click()
            self.wait_save(w)
            w.warn.assert_not_called()
            self.assertEqual(len(list(media.iterdir())),3)
            save.return_value=(str(root/'missing'/'failed.wav'),'')
            w.savewav.click()
            self.wait_save(w)
            w.warn.assert_called_once()
            w.back()
            w.pick.click()
            self.assertEqual(opened.call_args.args[2],str(w.uploads))
            w.close()
            media.rename(media.with_name('moved'))
            app,w=ui.create(root)
            w.pick.click()
            self.assertEqual(opened.call_args.args[2],str(w.uploads))
            self.assertTrue(media.is_dir())
            self.assertEqual(set(media.iterdir()),{w.uploads,w.generated,w.profiles_dir})
            w.close()

    def test_import_copies(self):
        import tempfile
        from app import desktop as ui
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(ui,'QLocale') as locale:
                locale.system.return_value.uiLanguages.return_value=['pt-PT']
                folder,other=ui.media_folders(root)
                self.assertEqual(folder.name,'Ficheiros importados')
                self.assertEqual(other.name,'Áudios gerados')
                locale.system.return_value.uiLanguages.return_value=['xx']
                self.assertEqual(ui.media_folders(root),(root/'Uploads',root/'Generated audio'))
                folder.mkdir()
                other.mkdir()
                self.assertEqual(ui.media_folders(root),(folder,other))
            path=root/'Diálogo.srt'
            first='1\n00:00:00,000 --> 00:00:02,000\nHello'
            path.write_text(first,encoding='utf-8')
            for source in (path,path,folder/path.name):
                values,name,ok,_=ui.read_import(source,folder,subtitle=True)
                self.assertTrue(ok)
                self.assertEqual(values[0]['text'],'Hello')
                self.assertEqual(name,path.name)
            self.assertEqual(len(list(folder.iterdir())),1)
            path.write_text(first+' again',encoding='utf-8')
            _,name,ok,_=ui.read_import(path,folder,subtitle=True)
            self.assertEqual(name,'Diálogo (2).srt')
            self.assertEqual((folder/path.name).read_text(encoding='utf-8'),first)
            self.assertEqual((folder/name).read_bytes(),path.read_bytes())
            with patch.object(ui,'copy_upload',side_effect=OSError('full')):
                path.write_text(first+' changed',encoding='utf-8')
                _,_,ok,_=ui.read_import(path,folder,subtitle=True)
                self.assertFalse(ok)
                self.assertEqual(len(list(folder.iterdir())),2)

    def test_transcript_and_playback(self):
        import tempfile,time
        from unittest.mock import patch
        from app import desktop as ui, transcript as tr
        from PySide6.QtTest import QTest
        from PySide6.QtCore import QPoint
        with tempfile.TemporaryDirectory() as d, \
                patch.object(ui.QStandardPaths,'writableLocation',return_value=d), \
                patch.object(ui.QFileDialog,'getSaveFileName',side_effect=lambda p,t,path,fmt:(path,'')), \
                patch.object(ui.miniaudio,'PlaybackDevice') as device:
            app,w=ui.create(Path(d))
            try:
                w.job=dict(src='en',dst='en',srt=True,duration=4,segments=[
                    dict(start=0,end=1,speaker=0,name='Ana',text='ABC',translation='Hi'),
                    dict(start=2,end=3,speaker=1,name='Joe',text='Hi',translation='Hello'),
                    dict(start=3,end=4,speaker=0,name='Ana',text='Hello!',translation='Goodbye')])
                w.voices=[0,1]
                w.build()
                w.table.item(0,5).setText('Olá & <texto>')
                w.text_menu.setCurrentIndex(w.text_menu.findData('srt'))
                w.view_text.click()
                app.processEvents()
                v=w.transcript_dialog
                self.assertIn('Olá & <texto>',v.view.toPlainText())
                self.assertEqual(v.format.currentData(),'srt')
                y=np.repeat(np.array([.25,0,-.25,.5],dtype=np.float32),engine.RATE)
                wav=engine.wav_bytes(np.column_stack((y,y)))
                def wait():
                    start=time.monotonic()
                    while w.worker and time.monotonic()-start<7:
                        app.processEvents()
                        time.sleep(.01)
                    app.processEvents()
                    self.assertIsNone(w.worker)
                def click_time(i):
                    block=v.view.document().findBlockByNumber(v.blocks[i])
                    rect=v.view.cursorRect(tr.QTextCursor(block))
                    point=rect.center()+QPoint(6,0)
                    self.assertIn('cue:',v.view.anchorAt(point))
                    QTest.mouseClick(v.view.viewport(),ui.Qt.MouseButton.LeftButton,pos=point)
                    app.processEvents()
                with patch.object(engine,'render',return_value=(wav,[])):
                    click_time(0)
                    wait()
                device.return_value.start.assert_called_once()
                stream=device.return_value.start.call_args.args[0]
                data=unpack24(stream.send(engine.RATE+5))[:,0]
                self.assertTrue(data[0]>0 and data[-1]<0)
                v.tick()
                self.assertEqual(v.index,1)
                click_time(2)
                self.assertEqual(v.index,2)
                self.assertGreater(unpack24(stream.send(5))[0,0],12000)
                v.previous.click()
                self.assertLess(unpack24(stream.send(5))[0,0],0)
                v.play.click()
                position=v.player.position
                self.assertFalse(any(stream.send(10)))
                self.assertEqual(v.player.position,position)
                v.play.click()
                v.previous.click()
                v.skip.setChecked(False)
                self.assertFalse(any(stream.send(engine.RATE+5)[-10:]))
                device.return_value.start.assert_called_once()
                device.return_value.close.assert_not_called()
                v.jump(2)
                self.assertTrue(any(stream.send(engine.RATE)))
                v.tick()
                device.return_value.close.assert_not_called()
                self.assertFalse(any(stream.send(960)))
                v.tick()
                device.return_value.close.assert_called_once()
                for ext in ('srt','txt','md','csv','pdf'):
                    v.format.setCurrentIndex(v.format.findData(ext))
                    app.processEvents()
                    v.save.click()
                    self.wait_save(w)
                    raw=(w.generated/('Voiceland-en.'+ext)).read_bytes()
                    if ext=='pdf':
                        self.assertTrue(raw.startswith(b'%PDF-'))
                        continue
                    text=raw.decode('utf-8-sig')
                    self.assertIn('Goodbye',text)
                    if ext=='txt':
                        self.assertEqual(text,'Olá & <texto>\nHello\nGoodbye\n')
                        self.assertNotIn('-->',text)
                    if ext=='srt':self.assertIn('00:00:02,000 --> 00:00:03,000',text)
                device.return_value.close.assert_called_once()
                v.reject()
                w.text_menu.setCurrentIndex(w.text_menu.findData('txt'))
                with patch.object(engine,'render',return_value=(wav,[])):
                    w.generate()
                    wait()
                self.assertEqual(w.transcript_dialog.format.currentData(),'txt')
                w.transcript_dialog.reject()
            finally:
                w.close()

    def test_srt_read_translate_and_synthesize(self):
        import tempfile
        from app import srt
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'dialogue.SRT'
            f.write_bytes(('1\r\n00:00:00,500 --> 00:00:03,000\r\nAna: <i>Bom</i>\r\ndia!\r\n\r\n'
                           '2\r\n00:00:03.250 --> 00:00:06,000\r\n[Rui] Olá!\r\n\r\n'
                           '3\r\n00:00:06,650 --> 00:00:08,800\r\nAna: Tudo bem?').encode('utf-8-sig'))
            cues=srt.read(f)
            self.assertEqual([x['speaker'] for x in cues],[0,1,0])
            self.assertEqual(cues[0]['text'],'Bom dia!')
            self.assertEqual(cues[1]['start'],3.25)
            self.assertIn('morning',srt.prepare(cues,'pt','en')['segments'][0]['translation'].lower())
            job=srt.prepare(cues,'auto','pt')
            self.assertEqual(job['segments'][1]['translation'],'Olá!')
            lines=[SimpleNamespace(**g,voice=10+g['speaker']) for g in job['segments']]
            data,_=engine.render(SimpleNamespace(duration=job['duration'],segments=lines,dst='pt'))
            y=unpack24(data[44:])
            self.assertEqual(len(y),round(8.8*engine.RATE))
            self.assertFalse(y[:engine.RATE//2].any())
            self.assertTrue(y[engine.RATE//2:3*engine.RATE].any())
            self.assertFalse(y[3*engine.RATE:round(3.25*engine.RATE)].any())
            self.assertTrue(y[round(3.25*engine.RATE):6*engine.RATE].any())
            f.write_text('1\n00:00:03,000 --> 00:00:02,000\nInvalid')
            with self.assertRaises(engine.UserError):srt.read(f)

    def test_recording_original_wav(self):
        import tempfile,os
        from unittest.mock import patch,Mock
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app import desktop as ui
        with tempfile.TemporaryDirectory() as tmp, patch.object(ui.miniaudio,'CaptureDevice') as mic:
            d=Path(tmp)
            app,w=ui.create(d)
            w.start_recording(('test',None,None))
            original=np.array([100,-246,32767,-32768]*4000,dtype='<i2')
            mic.return_value.start.call_args.args[0].send(original)
            w.finish_recording()
            app.processEvents()
            self.assertTrue(w.save_original.isVisible())
            with patch.object(ui.QFileDialog,'getSaveFileName',return_value=(str(d/'Recorded'),'wav')):
                w.save_original.click()
            self.wait_save(w)
            with wave.open(str(d/'Recorded.wav')) as saved:
                self.assertEqual(saved.getframerate(),16000)
                self.assertEqual(saved.readframes(16000),original.tobytes())
            w.close()

    def test_device_seek(self):
        import miniaudio,time
        from app.transcript import CueStream
        sr=engine.RATE
        tone=np.sin(2*np.pi*440*np.arange(sr*4)/sr).astype('float32')
        p=CueStream(engine.wav_bytes(tone),[dict(start=0,end=.2),dict(start=1,end=2),dict(start=3,end=4)])
        with miniaudio.PlaybackDevice(nchannels=p.channels,output_format=p.format,sample_rate=p.rate,backends=[miniaudio.Backend.NULL],buffersize_msec=40) as d:
            g=p.frames()
            next(g)
            d.start(g)
            for i in [0,2,1,2]:
                start=time.monotonic()
                p.seek(i)
                while p.position==p.starts[i] and time.monotonic()-start<1:time.sleep(.002)
                self.assertTrue(d.running)
                self.assertGreater(p.position,p.starts[i])
                print('Seek',i,'ms',round(1000*(time.monotonic()-start)))
            while not p.drained and time.monotonic()-start<3:time.sleep(.01)
            self.assertTrue(p.drained)
            self.assertEqual(p.position,p.length)


    def test_hq_source_clock(self):
        from unittest.mock import patch
        source=io.BytesIO()
        count=44100*7+10
        with wave.open(source,'wb') as out:
            out.setparams((1,2,44100,count,'NONE','NONE'))
            out.writeframes((10000*np.sin(np.arange(count)*.1)).astype("<i2").tobytes())
        x,duration=engine.decode_file(source,with_duration=True)
        self.assertEqual(round(duration*48000),round(count*48000/44100))
        self.assertNotEqual(len(x)*3,round(duration*48000))
        times=[(.145,1.012),(4.516,5.712),(4.997,5.005),(6.1,6.85)]
        lines=[SimpleNamespace(start=a,end=b,translation='test',voice=23,speaker=i%2)
               for i,(a,b) in enumerate(times)]
        def tone(text,lang,voice,size,*,cache=None):
            return .1+.05*np.sin(np.arange(size)*.025).astype('float32'),1.
        with patch.object(engine,'timed_voice',side_effect=tone):
            wav,_=engine.render(SimpleNamespace(duration=duration,dst='pt',segments=lines))
        with wave.open(io.BytesIO(wav)) as f:
            self.assertEqual((f.getframerate(),f.getnchannels(),f.getsampwidth()),(48000,2,3))
            self.assertEqual(f.getnframes(),round(duration*48000))
            y=unpack24(f.readframes(f.getnframes()))
        self.assertTrue((y[:,0]!=y[:,1]).any())
        mask=np.zeros(len(y),bool)
        for a,b in times:mask[round(a*48000):round(b*48000)]=True
        np.testing.assert_array_equal(mask,(y!=0).any(axis=1))

    def test_portuguese_regions(self):
        from app import srt,cloning
        from app.languages import TARGETS,PREVIEW,spoken_preview
        from unittest.mock import patch
        self.assertIn('pt-PT',TARGETS)
        self.assertIn('pt-BR',TARGETS)
        self.assertNotIn('pt',TARGETS)
        self.assertTrue(all('Voiceland' in PREVIEW[k] for k in TARGETS))
        self.assertIn('usar a minha voz no Voiceland',PREVIEW['pt-PT'])
        prompt=cloning.Profile('Test',np.zeros(256),0,'0'*32,bytes(96000))
        x=np.sin(np.arange(24000,dtype=np.float32)*.1)
        with patch.object(engine.reference_models,'present',return_value=True), \
                patch.object(engine.chatter,'speak',return_value=(x,24000)) as direct:
            self.assertFalse(engine.direct_voice('pt-PT',prompt))
            engine.speak('Olá!','pt-BR',prompt)
            self.assertEqual(direct.call_args.args[2],'pt')
        cue=dict(text='Hello!',speaker=0,start=.528,end=3.1,name='')
        for variant in ('pt-PT','pt-BR'):
            job=srt.prepare([cue],'en',variant)
            self.assertEqual(job['dst'],variant)
            segment=job['segments'][0]
            self.assertEqual((segment['translation'],segment['start'],segment['end']),('Olá!',.528,3.1))
            self.assertEqual(engine.translate(['Olá!'],'pt',variant),['Olá!'])
            self.assertEqual(engine.translate(['Bom dia!'],variant,'en'),['Good morning!'])
        engine.demo.cache_clear()
        self.addCleanup(engine.demo.cache_clear)
        with patch.object(engine,'speak',return_value=(x,24000)) as synth:
            for variant in ('pt-PT','pt-BR'):
                for voice in (10,11,prompt):
                    engine.preview_voice(variant,voice)
                    synth.assert_called_with(spoken_preview(variant),variant,voice)
            self.assertEqual(synth.call_count,6)
            self.assertEqual(engine.demo.cache_info().currsize,4)

    def test_european_r_clusters(self):
        from app.european import dii_clusters
        for consonant in 'pbtdkɡgf':
            for stress in ('','ˈ','ˌ'):
                phones=list(consonant+'ɾ'+stress+'ɐ')
                self.assertEqual(dii_clusters(phones),list(consonant+'ɹ'+stress+'ɐ'))
                self.assertEqual(phones[1],'ɾ')
        for other in ('kˈaɾʊ','kˈaʁʊ','ʁˈuɐ','mˈaɾ','tˈɛʁɐ','ɾ','ɡɾ','bɾˈ','k ɾa','pɾ.'):
            self.assertEqual(dii_clusters(list(other)),list(other))
        # A multi-codepoint phone must remain one unit.
        self.assertEqual(dii_clusters(['eɪ','ɾ','ʊ']),['eɪ','ɾ','ʊ'])

    def test_european_r_models(self):
        phrase='O primeiro fotograma. Três grupos de crianças a brincar na praça.'
        dii=engine.load_voice('pt2')
        tugao=engine.load_voice('pt')
        def phones(voice):
            return ' '.join(''.join(line) for line in voice.phonemize(phrase))
        for onset in ('ɡ','p','t','k','b'):
            self.assertIn(onset+'ɹ',phones(dii))
            self.assertIn(onset+'ɾ',phones(tugao))
        self.assertEqual(dii.phonemize('[[ɡɾˈɐ]]'),[list('ɡɾˈɐ')])
        self.assertNotIsInstance(engine.load_voice('en'),engine._DiiVoice)

    def test_regional_audio(self):
        from unittest.mock import patch
        for variant,slots in [('pt-PT',(12,13)),('pt-BR',(14,15))]:
            with patch.object(engine,'load_voice',wraps=engine.load_voice) as piper, \
                    patch.object(engine.natural,'speak',wraps=engine.natural.speak) as kokoro:
                for key in slots:
                    signal,rate=engine.speak('Olá!',variant,key)
                    self.assertTrue(len(signal)>rate*.12 and np.isfinite(signal).all())
                if variant=='pt-PT':
                    self.assertEqual([call.args[0] for call in piper.call_args_list],['pt2','pt'])
                    kokoro.assert_not_called()
                else:
                    self.assertEqual([call.args[2:4] for call in kokoro.call_args_list],[('pt',4),('pt',5)])
                    piper.assert_not_called()

    def test_high_fidelity_languages(self):
        from app import chatter,voice_pack,cloning
        from app.languages import TARGETS,spoken_preview
        from unittest.mock import patch
        ref=voice_pack.Reference(Path('.'),'Sample','a.mp3',17,1.,1.,'a'*64)
        custom=cloning.Profile('Test',np.zeros(256),0,'0'*32,bytes(96000))
        example=(np.sin(np.arange(24000,dtype=np.float32)*.1),24000)
        with patch.object(engine.reference_models,'present',return_value=True), \
                patch.object(engine,'_voice_prompt',return_value=example), \
                patch.object(chatter,'speak',return_value=example) as speech, \
                patch.object(chatter,'convert',return_value=example) as convert:
            for lang in TARGETS:
                for v in (ref,custom,10):
                    voice=engine.quality_voice(v,True)
                    via_codec=lang in ('pt-PT','bn','id')
                    self.assertEqual(engine.direct_voice(lang,voice),not via_codec)
                    self.assertEqual(engine.codec_voice(lang,voice),via_codec)
                    self.assertFalse(engine.has_reference(engine.quality_voice(v,False)))
                convert.reset_mock()
                speech.reset_mock()
                result=engine.speak(spoken_preview(lang),lang,ref)
                self.assertIs(result,example)
                if via_codec:
                    convert.assert_called_once()
                    self.assertGreater(len(convert.call_args.args[1]),16000)
                    speech.assert_not_called()
                else:
                    convert.assert_not_called()
                    speech.assert_called_once()
                    self.assertEqual(speech.call_args.args[2],engine.chatter_language(lang))

    def test_conversion_continuity(self):
        from app import chatter
        from unittest.mock import Mock,patch
        # An identity codec makes a missing frame or a repeated join measurable.
        encoder,decoder=Mock(),Mock()
        frame=chatter.RATE//25
        def encode(keys,inputs,options):
            self.assertEqual(keys,['audio_tokens'])
            self.assertTrue(options.only_execute_path_to_fetches)
            block=inputs['audio_values']
            self.assertLessEqual(block.shape[1],5*chatter.RATE)
            return [block[:,::frame]]
        encoder.run.side_effect=encode
        decoder.run.side_effect=lambda _,values:[values['speech_tokens'][:,1:].repeat(frame,axis=1)]
        prompt=(None,np.zeros((1,1)),None,None)
        with patch.object(chatter,'_codec',return_value=(encoder,decoder)), \
                patch.object(chatter,'_prompt',return_value=prompt):
            for n in (1127,frame*125,frame*125+13,frame*418+121):
                source=np.random.default_rng(42).uniform(-1,1,n//frame+1).repeat(frame)[:n].astype('float32')
                out,rate=chatter.convert('.',source,24000,np.ones(24000*7),24000)
                self.assertEqual(rate,24000)
                self.assertEqual(len(out),n)
                np.testing.assert_allclose(out,.9*source/abs(source).max(),atol=2e-6)
            encoder.run.return_value=[np.zeros((1,0))]
            encoder.run.side_effect=None
            with self.assertRaises(chatter.Unfinished):
                chatter.convert('.',source,24000,np.ones(24000),24000)

    def test_extended_library(self):
        import tempfile,zipfile,hashlib,json
        from app import desktop as ui,voice_pack,srt
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for pack,n in [('F-Extra',2),('M-Extra',15),('F-Extra2',13)]:
                entries=[]
                with zipfile.ZipFile(root/f'Voiceland-{pack}.zip','w') as archive:
                    for j in range(n):
                        name=pack+str(j)
                        content=name.encode()
                        archive.writestr(name+'.mp3',content)
                        entries.append(dict(name=name,file=name+'.mp3',base=10,pitch=1.,pace=1.,
                                            sha256=hashlib.sha256(content).hexdigest()))
                    archive.writestr('voices.json',json.dumps(entries))
                if pack=='M-Extra':
                    self.assertEqual(set(voice_pack.load(root)),{30,32,*range(31,60,2)})
            extra=voice_pack.load(root)
            self.assertEqual(set(extra),set(range(30,60)))
            f=root/'dialogue.srt'
            f.write_text('\n'.join(f'{i+1}\n00:00:{i:02d},000 --> 00:00:{i:02d},900\n[P{i}] Hello!\n'
                                    for i in range(50)),encoding='utf-8')
            self.assertEqual([g['speaker'] for g in srt.read(f)],list(range(50)))
            app,w=ui.create(root)
            try:
                w.references=extra
                voices=w.assign_voices(53)
                self.assertEqual(voices[:50],list(range(10,60)))
                self.assertEqual(voices[50:],[10,11,12])
                w.primary_voice=59
                w.voice_button.click()
                app.processEvents()
                v=w.picker
                self.assertEqual(set(v.demos),set(range(10,60)))
                self.assertEqual(v.tabs.count(),5)
                self.assertTrue(v.buttons[59].isVisible())
                v.buttons[58].click()
                v.apply.click()
                self.assertEqual(w.primary_voice,58)
                self.assertEqual(w.assign_voices(2),[58,10])
            finally:w.close()

    def test_film_least_used(self):
        from app import casting
        def line(i,seconds):return dict(speaker=i,start=0.,end=seconds)
        # A returning lead initially has just half a second on screen.
        segments=[line(0,.5),line(1,3),line(2,1),line(3,4),line(4,4),
                  line(5,2),line(0,300)]
        scores=np.zeros((6,3))
        scores[:3]=np.eye(3)
        scores[3:,0]=1.  # Every additional part matches a female reference.
        self.assertEqual(casting.distribute(segments,[10,11,12],scores=scores),
                         [10,11,12,12,12,12])
        self.assertEqual(casting.distribute(segments,[10,11,12],10),
                         [10,11,12,12,11,12])
        # Break equal-duration ties by turn count, then by timbre.
        tied=[line(0,1),line(1,2),line(2,2),line(3,1),line(0,1)]
        scores[3,2]=.75
        self.assertEqual(casting.distribute(tied,[10,12,14],scores=scores),[10,12,14,14])
        pool=list(range(10,60))
        lines=[line(i,100-i) for i in range(50)]+[line(i,2) for i in range(50,56)]
        choices=casting.distribute(lines,pool)
        self.assertEqual(choices[:50],pool)
        self.assertEqual(choices[50:52],[59,58])
        self.assertTrue(all(k>=56 for k in choices[50:]))
        for i,k in enumerate(choices[50:],50):
            used={v:sum(g['end'] for g in lines if g['speaker']<i and choices[g['speaker']]==v) for v in pool}
            self.assertEqual(used[k],min(used.values()))

    def test_child_library(self):
        import tempfile,zipfile,hashlib,json
        from app import desktop as ui,voice_pack
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            with zipfile.ZipFile(folder/'Voiceland-Child.zip','w') as archive:
                entries=[]
                for i in range(5):
                    raw=bytes([i])
                    name=f'Style {i}'
                    archive.writestr(name+'.mp3',raw)
                    entries.append(dict(name=name,file=name+'.mp3',base=20,pitch=1.,pace=1.,
                                        sha256=hashlib.sha256(raw).hexdigest()))
                archive.writestr('voices.json',json.dumps(entries))
            app,w=ui.create(folder)
            try:
                w.lang='pt'
                w.references=voice_pack.load(folder)
                self.assertEqual(list(w.references),list(range(60,65)))
                w.build()
                self.assertFalse(set(w.assign_voices(24))&set(range(60,65)))
                w.voice_button.click()
                app.processEvents()
                picker=w.picker
                self.assertEqual(picker.tabs.tabText(2),'Infantil')
                self.assertEqual(len(picker.demos),25)
                for k,ref in w.references.items():
                    self.assertEqual(ref.raw(),bytes([k-60]))
                    self.assertIn('Infantil',w.voice_label(k))
                    self.assertEqual(picker.buttons[k].accessibleName(),w.voice_label(k))
                picker.tabs.setCurrentIndex(2)
                picker.buttons[61].click()
                picker.apply.click()
                self.assertEqual(w.primary_voice,61)
                self.assertEqual(w.assign_voices(2),[61,10])
            finally:w.close()

    def test_child_reuse(self):
        from app import casting
        # Both adults have fewer seconds than any childlike voice.
        # The next three characters must stay in the same child group.
        pool=[10,11,60,61,62,63,64]
        durations=[1,2,20,10,8,7,5,4,10,1,1]
        rows=[dict(start=0.,end=s,speaker=i) for i,s in enumerate(durations)]
        scores=np.zeros((len(rows),len(pool)))
        scores[:7]=np.eye(7)
        scores[7:10,2]=1.
        scores[10,0]=1.
        self.assertEqual(casting.distribute(rows,pool,scores=scores),
                         [10,11,60,61,62,63,64,64,63,62,10])
        # Do not silently use a child voice for an unmatched adult.
        self.assertEqual(casting.distribute(rows[:3],pool,scores=np.vstack((scores[:2],np.zeros(7)))),
                         [10,11,None])

    def test_gender_early_reuse(self):
        from app import casting
        # Two compatible voices and three unused voices of the other category.
        # The opening pair both prefer k. Joint matching should reserve it for 1.
        for k in (10,11):
            with self.subTest(key=k):
                pool=[k+1,k+2,k,k+3,k+5]
                scores=np.array([[.89,.8,.90,.2,.1],
                                 [.95,.1,.99,.3,.2],
                                 [.96,.99,.10,.2,.1],
                                 [.98,.90,.20,.3,.1]])
                segments=[dict(speaker=i,start=0.,end=s)
                          for i,s in [(0,.25),(1,3),(2,2),(3,2),(0,600)]]
                self.assertEqual(casting.distribute(segments,pool,scores=scores),
                                 [k+2,k,k,k+1])

    def test_gender_full_cast(self):
        from app import casting
        pool=list(range(10,60))
        # Return to both leads late in the film. Extras favour the leads by
        # timbre, so any lead reuse here would ignore the full speaking time.
        extra=[0,0,1,1,0,1,1,0,0,1,0,1]
        scores=np.zeros((len(pool)+len(extra),len(pool)))
        scores[:50]=np.eye(50)
        for i,category in enumerate(extra,50):scores[i,category]=1.
        parts=[(i,i+1) for i in range(len(pool))]+[(i,4) for i in range(50,len(scores))]
        parts.extend([(0,400),(1,600)])
        segments=[dict(speaker=i,start=0.,end=s) for i,s in parts]
        selected=casting.distribute(segments,pool,scores=scores)
        self.assertEqual(selected[:50],pool)
        for i,category in enumerate(extra,50):
            self.assertEqual(selected[i]%2,category)
            self.assertNotIn(selected[i],pool[:2])
            used={v:sum(s for role,s in parts if role<i and selected[role]==v)
                  for v in pool if v%2==category}
            self.assertEqual(used[selected[i]],min(used.values()))

    def test_gender_pinned_match(self):
        from app import casting
        from unittest.mock import patch
        # Even with its closest reference pinned, the next part must be matched
        # to an unused voice of the same category before any reuse.
        for k in (10,11):
            with self.subTest(key=k):
                refs={k:0,k+1:1,k+2:2,k+3:3}
                features=[(x,None) for x in np.eye(4)]
                like_pinned=(np.array([.8,.5,.1,.2]),None)
                audio=np.ones(6*16000,dtype='float32')
                segments=[dict(speaker=i,start=i,end=i+1.) for i in range(4)]
                segments.append(dict(speaker=0,start=4.,end=6.))
                with patch.object(casting,'_reference',side_effect=lambda _,v:features[v]), \
                        patch.object(casting,'_features',side_effect=[like_pinned,like_pinned,features[1]]):
                    self.assertEqual(casting.match(audio,segments,refs,engine.ROOT,pinned=k),
                                     [k,k+2,k+2,k+1])

    def test_gender_unmatched(self):
        from app import casting,desktop as ui
        from unittest.mock import patch
        import tempfile
        rows=[dict(start=i,end=i+1.,speaker=i,text='Hi',translation='Olá!') for i in range(3)]
        self.assertEqual(casting.distribute(rows,[10,11],automatic=True),[10,11,None])
        self.assertEqual(casting.distribute(rows,[10,11],scores=np.array([[1.,0.],[0.,1.],[.6,.6]])),
                         [10,11,None])
        self.assertEqual(casting.distribute(rows,[10,11],scores=np.array([[1.,0.],[0.,1.],[0.,0.]])),
                         [10,11,None])
        with tempfile.TemporaryDirectory() as d,patch.object(ui.Window,'warn') as warn:
            app,w=ui.create(Path(d))
            try:
                w.job=dict(src='en',dst='pt',duration=3.,segments=rows)
                w.voices=[10,11,None]
                w.build()
                app.processEvents()
                w.generate()
                self.assertIsNone(w.worker)
                self.assertIn(w.t['choose_unmatched'],warn.call_args.args[0])
                self.assertEqual(w.voice_buttons[2].text(),w.t['pick_voice'])
                w.voice_buttons[2].click()
                app.processEvents()
                self.assertFalse(w.picker.apply.isEnabled())
                w.picker.buttons[11].click()
                w.picker.apply.click()
                app.processEvents()
                self.assertEqual(w.voices,[10,11,11])
                self.assertTrue(w.voices_ready(rows))
            finally:w.close()

    def test_auto_cast(self):
        from app import casting,desktop as ui
        import tempfile,time
        from unittest.mock import patch
        def finish():
            end=time.monotonic()+8
            while w.worker and time.monotonic()<end:
                app.processEvents()
                time.sleep(.005)
            self.assertIsNone(w.worker)
        with tempfile.TemporaryDirectory() as d:
            app,w=ui.create(Path(d))
            try:
                w.audio=np.ones(48000,dtype=np.float32)
                w.references={k:SimpleNamespace(name=str(k)) for k in (10,11,59)}
                w.build()
                self.assertTrue(w.match_voices.isChecked())
                def job(*args):
                    return dict(duration=3.,src='pt',dst='en',segments=[
                        dict(start=i,end=i+.8,text='Olá!',translation='Hello!',speaker=i%2)
                        for i in range(3)])
                with patch.object(engine,'analyse',side_effect=job), \
                        patch.object(casting,'match',return_value=[59,11]) as choose:
                    w.analyse()
                    finish()
                    self.assertIsNone(choose.call_args.args[-1])
                    self.assertEqual(w.voices,[59,11])
                    self.assertEqual([w.voices[g['speaker']] for g in w.job['segments']],[59,11,59])
                    w.back()
                    w.match_voices.click()
                    w.analyse()
                    finish()
                    self.assertEqual(choose.call_count,1)
                    self.assertEqual(w.voices,[10,11])
                    w.back()
                    w.match_voices.click()
                    w.primary_voice=59
                    w.first_selected=True
                    w.analyse()
                    finish()
                    self.assertEqual(choose.call_args.args[-1],59)
            finally:w.close()

    def test_cast_similarity(self):
        from app import casting
        from unittest.mock import patch
        self.assertEqual(list(casting._assign(np.array([[.9,.8],[.88,.1]]))),[1,0])
        refs={10:'a',31:'b',59:'c'}
        features=[(x,None) for x in np.eye(3)]
        audio=np.repeat([0.,1.,2.,0.],16000).astype('float32')
        segments=[dict(speaker=i%3,start=i,end=i+1.) for i in range(4)]
        with patch.object(casting,'_reference',side_effect=lambda _,v:features['cab'.index(v)]), \
                patch.object(casting,'_features',side_effect=lambda _,x:features[round(float(x[0]))]):
            self.assertEqual(casting.match(audio,segments,refs,engine.ROOT),[59,10,31])
            pinned=casting.match(audio,segments,refs,engine.ROOT,10)
            self.assertEqual(pinned,[10,10,31])

    def test_voice_packs(self):
        import json,hashlib,tempfile,zipfile
        from app import desktop as ui,voice_pack
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.object(ui.QStandardPaths,'writableLocation',return_value=d):
            folder=ui.media_folders(Path(d)/'Voiceland')[0]
            folder.mkdir(parents=True)
            pack=folder/'Voiceland-M.zip'
            pack.write_bytes(b'bad zip')
            self.assertFalse(voice_pack.load(folder))
            for parity,code in enumerate(('F','M')):
                with zipfile.ZipFile(folder/('Voiceland-'+code+'.zip'),'w') as archive:
                    entries=[]
                    for i in range(10):
                        name=code+str(i)
                        body=name.encode()
                        archive.writestr(name+'.mp3',body)
                        entries.append(dict(name=name,file=name+'.mp3',sha256=hashlib.sha256(body).hexdigest(),
                                            base=10+parity,pitch=1.,pace=1.))
                    archive.writestr('voices.json',json.dumps(entries))
            app,w=ui.create(Path(d))
            try:
                self.assertEqual(len(w.references),20)
                w.voice_button.click()
                app.processEvents()
                v=w.picker
                self.assertEqual(set(v.demos),set(w.references))
                self.assertFalse(any(v.t['original'] in b.text() for b in v.findChildren(ui.QPushButton)))
                from app.languages import TARGETS
                v.quality.setChecked(True)
                for lang in TARGETS:
                    v.target.setCurrentIndex(v.target.findData(lang))
                    self.assertEqual(v.phrase.text(),engine.PREVIEW[lang])
                    self.assertFalse(v.quality.isHidden())
                    self.assertTrue(v.quality.isChecked())
                    self.assertEqual(v.quality.isEnabled(),engine.reference_models.present(engine.ROOT))
                for k,ref in w.references.items():
                    self.assertEqual(ref.raw(),ref.name.encode())
                    self.assertEqual(v.buttons[k].text(),ref.name)
                    self.assertNotIn(ref.file,v.buttons[k].toolTip())
                v.tabs.setCurrentIndex(1)
                v.buttons[23].click()
                v.apply.click()
                app.processEvents()
                w.voices=[w.primary_voice]
                self.assertEqual(w.chosen(0).name,'M6')
                self.assertIn('M6',w.voice_button.text())
                self.assertEqual(w.primary_voice,23)
            finally:w.close()

    def test_voice_picker(self):
        import tempfile,time
        from app import desktop as ui
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, \
                patch.object(engine,'preview_voice',return_value=(np.ones(100),24000)) as demo, \
                patch.object(ui.Window,'play') as play:
            app,w=ui.create(Path(d))
            try:
                w.voice_button.click()
                app.processEvents()
                v=w.picker
                self.assertEqual(len(v.buttons),20)
                self.assertEqual(set(v.demos),set(range(10,30)))
                self.assertEqual(len({b.text() for b in v.buttons.values()}),20)
                for key in range(10,30):
                    v.tabs.setCurrentIndex(int(key>=20))
                    v.demos[key].click()
                    start=time.monotonic()
                    while v.worker and time.monotonic()-start<5:
                        app.processEvents()
                        time.sleep(.005)
                    self.assertFalse(v.worker)
                    demo.assert_called_with('en',key)
                self.assertEqual(play.call_count,20)
                v.tabs.setCurrentIndex(0)
                v.buttons[15].click()
                v.target.setCurrentIndex(v.target.findData('pt-PT'))
                v.apply.click()
                app.processEvents()
                self.assertEqual(w.primary_voice,15)
                self.assertEqual(w.target.currentData(),'pt-PT')
                self.assertIn('Alex',w.voice_button.text())
                w.cues=[dict(start=0,end=2,text='Bom dia!',name='a',speaker=0),
                        dict(start=2,end=4,text='Olá!',name='b',speaker=1)]
                w.analyse()
                start=time.monotonic()
                while w.worker and time.monotonic()-start<5:
                    app.processEvents()
                    time.sleep(.01)
                self.assertEqual(w.voices[0],15)
                self.assertNotEqual(w.voices[0],w.voices[1])
                w.actions['edit'].click()
                w.voice_buttons[1].click()
                w.picker.buttons[12].click()
                w.picker.apply.click()
                app.processEvents()
                self.assertEqual(w.voices,[15,12])
            finally:
                w.close()

    def test_voice_quality_and_timing(self):
        from unittest.mock import patch
        from app.languages import PREVIEW
        sr=engine.RATE
        tone=np.sin(2*np.pi*440*np.arange(sr)/sr).astype('float32')
        samples=[engine.finish_voice(tone*v,sr) for v in (.2,.9)]
        self.assertAlmostEqual(float(np.std(samples[0])),float(np.std(samples[1])),places=3)
        with patch.object(engine,'speak',side_effect=[(tone,sr),(tone[:18000],sr)]) as speak:
            sound,ratio=engine.timed_voice('Test','en',10,18000)
            self.assertEqual(speak.call_count,2)
            self.assertLess(speak.call_args.kwargs['length_scale'],1.)
            self.assertLessEqual(len(sound),18000)
            self.assertTrue(abs(sound).max()<1)
            self.assertEqual((sound[0],sound[-1]),(0,0))
        self.assertEqual(engine.preset_tones().shape,(20,256))
        for lang,key in [('pt',12),('pt',13),('de',15)]:
            if lang=='de' and not (engine.ROOT/'openvoice'/'tone_color.onnx').exists():continue
            y,rate=engine.preview_voice(lang,key)
            self.assertTrue(np.isfinite(y).all() and len(y)>rate*.3)
            self.assertLessEqual(abs(y).max(),.94)

    def test_curated_voices(self):
        from app import natural
        for profiles in natural.VOICES.values():
            self.assertEqual(len(profiles),20)
            self.assertEqual(len({p[1] for p in profiles}),20)
            for gender in ('female','male'):
                self.assertEqual(sum(p[2]==gender for p in profiles),10)
        for lang in engine.LANGS:
            self.assertEqual(engine.default_voices(lang,20),list(range(10,30)))

    def test_voice_sample_limits(self):
        from app import cloning
        for y in (np.zeros(16000*6,dtype='float32'),np.ones(10000,dtype='float32')):
            with self.assertRaises(cloning.SampleError):
                cloning.profile(engine.ROOT,y,'Sample')

    def test_voice_profile_local_roundtrip(self):
        import tempfile,os,time
        from unittest.mock import patch,Mock
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app import desktop as ui,cloning
        def wait(dlg):
            end=time.monotonic()+120
            while dlg.worker and time.monotonic()<end:
                app.processEvents()
                time.sleep(.025)
            for _ in range(3):app.processEvents()
            self.assertFalse(dlg.worker)
            self.assertFalse(errors,errors)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            app,w=ui.create(root)
            errors=[]
            w.warn=errors.append
            w.clone_button.click()
            dlg=w.voice_dialog
            dlg.warn=errors.append
            with patch.object(ui.miniaudio,'CaptureDevice') as mic:
                self.assertTrue(dlg.start_recording(('test',None,None)))
                stream=mic.return_value.start.call_args.args[0]
                stream.send(np.array([90,-90]*35000,dtype='<i2'))
                dlg.record.click()
                self.assertEqual(len(dlg.sample),70000)
                self.assertIsNone(w.audio)
                self.assertIsNone(dlg.capture)
            if not all((engine.ROOT/'openvoice'/f).exists() for f in cloning.FILES):
                dlg.close()
                w.close()
                self.skipTest('Download the optional OpenVoice models first')
            sound,sr=engine.speak('Olá! Bom dia. Está uma bela manhã. Como correu a viagem até Lisboa?', 'pt',10)
            sample=root/'ref.wav'
            sample.write_bytes(engine.wav_bytes(sound,sr))
            dlg.load(sample)
            wait(dlg)
            dlg.name.setText('Teste local')
            self.assertFalse(dlg.create.isEnabled())
            dlg.consent.click()
            self.assertTrue(dlg.create.isEnabled())
            dlg.create.click()
            wait(dlg)
            self.assertEqual(len(w.profiles),1)
            key=dlg.menu.currentData()
            self.assertTrue(key in w.profiles)
            self.assertIsNone(dlg.sample)
            dlg.back.click()
            w.close()
            app,w=ui.create(root)
            self.assertEqual(w.profiles[key].name,'Teste local')
            voice=w.profiles[key]
            self.assertEqual(voice.tone.shape,(256,))
            self.assertEqual([p.suffix for p in w.profiles_dir.iterdir()],['.json'])
            sample.unlink()
            f=root/'test.srt'
            f.write_text('1\n00:00:00,500 --> 00:00:05,000\nHoje temos uma nova voz.',encoding='utf-8')
            w.warn=errors.append
            w.dst='pt'
            w.load(f)
            wait(w)
            w.translate.click()
            wait(w)
            w.actions['edit'].click()
            w.voice_buttons[0].click()
            selector=w.picker.custom
            selector.setCurrentIndex(selector.findData(key))
            w.picker.apply.click()
            app.processEvents()
            self.assertIs(w.chosen(0),voice)
            w.generate()
            wait(w)
            audio=unpack24(w.rendered[44:])
            self.assertEqual(len(audio),5*engine.RATE)
            self.assertFalse(audio[:engine.RATE//2].any())
            self.assertTrue(audio[engine.RATE//2:].any())
            w.clone_button.click()
            dlg=w.voice_dialog
            with patch.object(ui.QMessageBox,'question',return_value=ui.QMessageBox.StandardButton.Yes):
                dlg.remove.click()
            dlg.back.click()
            self.assertFalse(w.profiles)
            self.assertFalse(cloning.load(w.profiles_dir))
            self.assertIsInstance(w.chosen(0),int)
            self.assertFalse(w.rendered)
            w.close()

    def test_large_media_import_and_reference(self):
        import os, tempfile, time
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from app import desktop as ui
        import av
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            app,w=ui.create(root)
            errors=[]
            w.warn=errors.append
            def wait(obj):
                deadline=time.monotonic()+90
                while obj.worker and time.monotonic()<deadline:
                    app.processEvents()
                    time.sleep(.015)
                self.assertFalse(obj.worker)
                self.assertFalse(errors,errors)
            # 144 s of real 192 kHz stereo PCM, written a second at a time.
            path=root/'Áudio 192 kHz.wav'
            rate=192000
            tone=(np.sin(np.arange(rate)*2*np.pi*440/rate)*2**28).astype('<i4')
            block=np.repeat(tone,2).tobytes()
            with wave.open(str(path),'wb') as f:
                f.setparams((2,4,rate,0,'NONE','NONE'))
                for _ in range(144):f.writeframesraw(block)
            self.assertGreater(path.stat().st_size,200*1024**2)
            w.load(path)
            wait(w)
            self.assertEqual(len(w.audio),144*16000)
            self.assertGreater(float(abs(w.audio[-16000:]).max()),.01)
            w.clone_button.click()
            dlg=w.voice_dialog
            dlg.warn=errors.append
            dlg.load(path)
            wait(dlg)
            self.assertTrue(np.array_equal(w.audio,dlg.sample))
            print('PASS WAV',path.stat().st_size,'bytes, 144s, import and cloning',flush=True)
            path.unlink()
            # A legal MP4 free box lets us test a large container without
            # requiring video hardware or a large encoded test asset.
            path=root/'Vídeo com som.mp4'
            with av.open(str(path),mode='w',format='mp4') as container:
                video=container.add_stream('mpeg4',rate=5)
                video.width=video.height=64
                stream=container.add_stream('aac',rate=16000)
                stream.layout='mono'
                for i in range(25):
                    frame=av.VideoFrame.from_ndarray(np.zeros((64,64,3),dtype='uint8'),format='rgb24')
                    frame.pts=i
                    for packet in video.encode(frame): container.mux(packet)
                for packet in video.encode(None):container.mux(packet)
                signal=np.sin(np.arange(80000)*.17).astype('float32')
                audio=av.AudioFrame.from_ndarray(signal[None,:],format='flt',layout='mono')
                audio.sample_rate=16000
                audio.pts=0
                for packet in stream.encode(audio):container.mux(packet)
                for packet in stream.encode(None):container.mux(packet)
            with path.open('r+b') as f:
                f.seek(0,2)
                size=256*1024**2
                f.write(size.to_bytes(4,'big')+b'free')
                f.seek(size-9,1)
                f.write(b'\x00')
            dlg.load(path)
            wait(dlg)
            self.assertEqual(len(dlg.sample),80000)
            self.assertGreater(float(abs(dlg.sample).max()),.1)
            dlg.back.click()
            w.load(path)
            wait(w)
            self.assertEqual(len(w.audio),80000)
            self.assertGreater(float(abs(w.audio).max()),.1)
            print('PASS MP4',path.stat().st_size,'bytes, 5s, import and cloning',flush=True)
            w.close()

    def test_seek_bar_and_theme(self):
        import tempfile
        from unittest.mock import patch
        from PySide6.QtCore import QPoint,Qt
        from PySide6.QtTest import QTest
        from app import desktop as ui
        from app.transcript import PCMStream
        with tempfile.TemporaryDirectory() as d,patch.object(ui.miniaudio,'PlaybackDevice') as dev:
            data=Path(d)
            app,w=ui.create(data)
            try:
                w.lang='pt'
                w.audio=np.linspace(-.2,.2,16000*20,dtype=np.float32)
                w.build()
                w.listen.click()
                app.processEvents()
                a=w.playback
                bar=w.bar
                self.assertIs(bar.stream,a)
                start=QPoint(round(bar.width()*.75),bar.height()//2)
                end=QPoint(round(bar.width()*.25),bar.height()//2)
                QTest.mouseClick(bar,Qt.LeftButton,pos=start)
                self.assertAlmostEqual(a.position/a.rate,15,delta=.45)
                w.listen.click()
                QTest.mousePress(bar,Qt.LeftButton,pos=start)
                QTest.mouseMove(bar,end)
                QTest.mouseRelease(bar,Qt.LeftButton,pos=end)
                self.assertTrue(a.paused)
                self.assertAlmostEqual(a.position/a.rate,5,delta=.45)
                pos=a.position
                QTest.keyClick(bar,Qt.Key_Right)
                self.assertEqual(a.position,pos+5*a.rate)
                QTest.keyClick(bar,Qt.Key_Left)
                self.assertEqual(a.position,pos)
                w.theme_button.click()
                self.assertTrue(w.dark)
                self.assertIs(a,w.playback)
                w.listen.click()
                stream=dev.return_value.start.call_args.args[0]
                self.assertEqual(stream.send(31),w.audio[pos:pos+31].tobytes())
                self.assertEqual(dev.call_count,1)
                w.stop()
                self.assertIsNone(bar.stream)
                bar.begin('Test')
                self.assertIsNone(bar.stream)
                bar.finish()
                clip=PCMStream(bytes(2000),100,1,2,[dict(start=0,end=2),dict(start=5,end=7)])
                clip.seek_frame(300)
                self.assertEqual(clip.position,500)
                clip.skip=False
                clip.seek_frame(300)
                self.assertEqual(clip.position,300)
            finally:w.close()
            app,w=ui.create(data)
            try:
                self.assertTrue(w.dark)
                w.theme_button.click()
                self.assertFalse(w.dark)
                w.dst='bn'
                self.assertEqual(w.export_stem(),'Voiceland-BD')
                w.cues=[{}]
                w.build()
                self.assertEqual(w.translate.text(),w.t['srt_actions'])
            finally:w.close()

    def test_clone_library_cleanup(self):
        import tempfile
        from app import desktop as ui,cloning,library
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            data=Path(d)
            profile=cloning.Profile('Test',np.zeros(256),0,'7'*32)
            cloning.save(data/'voice-profiles',profile)
            app,w=ui.create(data)
            self.assertTrue(w.ensure_folder())
            self.assertIn(profile.key,cloning.load(w.profiles_dir))
            src=data/'outside.srt'
            src.write_bytes(b'original')
            dup=ui.store_upload(src,w.uploads,w.work_files)
            keep=w.uploads/'old.mp3'
            keep.write_bytes(b'keep')
            pack=w.uploads/'Voiceland-Child.zip'
            pack.write_bytes(b'keep')
            saved=w.generated/'saved.wav'
            saved.write_bytes(b'keep')
            other=data/'other.txt'
            other.write_bytes(b'old')
            changed=ui.store_upload(other,w.uploads,w.work_files)
            changed.write_bytes(b'new contents')
            w.close()
            self.assertFalse(dup.exists())
            self.assertTrue(all(f.exists() for f in (src,keep,pack,saved,changed)))
            work=library.WorkFiles(data,w.uploads,w.generated)
            work.change(True)
            with patch.object(library,'QFile') as qt:
                work.close()
                work.close()
                self.assertEqual({Path(c.args[0]) for c in qt.moveToTrash.call_args_list},{keep,saved,changed})
            self.assertIn(profile.key,cloning.load(w.profiles_dir))

    def test_utterance_numbers(self):
        from app.spoken_numbers import spoken
        from app.languages import TARGETS
        from unittest.mock import patch
        self.assertEqual(spoken('10 idiomas. Versão 1.2.21.','pt-PT'),'dez idiomas. Versão um ponto dois ponto vinte e um.')
        self.assertEqual(spoken('16','pt-BR'),'dezesseis')
        self.assertEqual(spoken('16','pt-PT'),'dezasseis')
        self.assertEqual(spoken('-12,05%','pt-PT'),'menos doze vírgula zero cinco por cento')
        self.assertEqual(spoken('1.234,56','pt-PT'),'mil duzentos e trinta e quatro vírgula cinco seis')
        self.assertEqual(spoken('১.২.২১','bn'),'এক পয়েন্ট দুই পয়েন্ট একুশ')
        self.assertEqual(spoken('2026','ru'),'две тысячи двадцать шесть')
        for lang in TARGETS:
            text=spoken('10. VoiceLand 1.2.21. 007 ٢٥٪',lang)
            self.assertFalse(any(c.isdecimal() for c in text))
            self.assertEqual(spoken(text,lang),text)
        with patch.object(engine,'direct_voice',return_value=True),patch.object(engine,'_voice_prompt',return_value=(None,0)),patch.object(engine.chatter,'speak') as say:
            engine.speak('1.2.21','en',10)
            self.assertEqual(say.call_args.args[1],'one point two point twenty-one')

    def test_european_reading(self):
        from app.european import reading
        from app.spoken_numbers import spoken
        self.assertEqual(reading('Mac e Linux.'),'Méque, e Línux.')
        self.assertEqual(reading('macaco'), 'macaco')
        self.assertEqual(reading('áudio em MP3'), 'áudio em éme pê três')
        self.assertEqual(spoken(reading('VoiceLand 1. 2. 21.'),'pt-PT'),'Vóiss Lande um ponto dois ponto vinte e um.')

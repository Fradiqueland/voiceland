"""Local speech recognition, diarization, translation and timed voice rendering."""
from collections import OrderedDict
from functools import lru_cache
from math import ceil
import io
import re
import json
from pathlib import Path
import av
from fractions import Fraction
import os
import stat
import tempfile
import textwrap
import wave

import ctranslate2
from faster_whisper import WhisperModel
import numpy as np
import onnxruntime as ort
from piper_tts import PiperConfig, PiperVoice, SynthesisConfig
import sentencepiece as spm
import sherpa_onnx as sh

ROOT = Path(os.environ.get('VOICELAND_MODELS', Path(__file__).resolve().parents[1] / 'models'))
from .languages import AUDIO, AUDIO_NAMES, PREVIEW, base_language, spoken_preview
from .progress import report,speech_line
from . import european, natural, cloning, voice_pack, reference_models, chatter, phrases
from dataclasses import dataclass, replace
LANGS = tuple(AUDIO)
RATE = 48000

class UserError(Exception):
    pass

def decode(data):
    return decode_file(io.BytesIO(data))

def decode_file(f,*,with_duration=False):
    # Read a local seekable stream. MP4 and M4A may keep the index at the end.
    f.seek(0)
    rate = 16000
    # Spill larger timelines to a temporary file. This is a RAM threshold,
    # not a limit on the amount of audio that can be decoded.
    memory = 64 * 1024**2
    options = {'protocol_whitelist':'pipe',
               'format_whitelist':'wav,mp3,ogg,flac,mov,matroska,webm,aac,mov,mp4,m4a,3gp,3g2,mj2'}
    try:
        with av.open(f, options=options) as media, tempfile.SpooledTemporaryFile(max_size=memory) as pcm:
            if not media.streams.audio:
                raise UserError('O ficheiro não tem faixa de áudio. Escolhe um vídeo com som ou um ficheiro de áudio.')
            video = any(not (s.disposition & s.disposition.attached_pic) for s in media.streams.video)
            stream=media.streams.audio[0]
            duration = (media.duration or 0) / av.time_base if video else 0
            origin = (media.start_time or 0) / av.time_base
            resample = av.AudioResampler(format='flt', layout='mono', rate=rate)
            position = 0
            # Retain the source clock before downsampling to 16 kHz for ASR.
            native_frames={}

            def frames():
                for frame in media.decode(audio=0):
                    hz=frame.sample_rate
                    native_frames[hz]=native_frames.get(hz,0)+frame.samples
                    yield from resample.resample(frame)
                yield from resample.resample(None)

            for frame in frames():
                # Keep the video's leading silence, timestamp gaps and trailing silence.
                start = position
                if video and frame.time is not None:
                    start = round((frame.time - origin) * rate)
                end = start + frame.samples
                if end <= 0:
                    continue
                if start != position:
                    if start * 4 > memory:
                        pcm.rollover()
                    pcm.seek(max(0,start)*4)
                pcm.write(frame.to_ndarray().ravel()[max(0,-start):])
                position = max(position,end)
                if end < position:
                    pcm.seek(position*4)
            if not video:
                duration=sum(samples/hz for hz,samples in native_frames.items())
                # MP4 edit lists can trim part of the final decoded AAC packet.
                if stream.duration and stream.codec_context.name=='aac':
                    declared=float(stream.duration*stream.time_base)
                    if 0<declared<=duration and duration-declared<.1:
                        duration=declared
            # Trim encoder padding but keep real audio beyond stale video metadata.
            length = round(duration*rate)
            if not length or position > length + rate//10:
                length = position
                duration = position/rate
            if length < rate//2 or not position:
                raise UserError('Não há som suficiente. Experimenta outra gravação.')
            if length > position:
                if length*4 > memory:
                    pcm.rollover()
                pcm.seek(length*4-1)
                pcm.write(b'\0')
            if max(position,length)*4 > memory:
                audio = np.memmap(pcm,mode='r',dtype='float32',shape=(length,))
            else:
                pcm.seek(0)
                audio = np.frombuffer(pcm.read(length*4),dtype='float32')
    except (av.error.FFmpegError, ValueError, EOFError):
        raise UserError('Não foi possível ler o ficheiro. Verifica o formato e se contém áudio.')
    low,high=audio.min(),audio.max()
    if not np.isfinite(low) or not np.isfinite(high) or max(-low,high) < .001:
        raise UserError('Não há som suficiente. Experimenta outra gravação.')
    return (audio,duration) if with_duration else audio

@lru_cache(maxsize=1)
def recognizer():
    return WhisperModel(str(ROOT/'whisper'), device='cpu', compute_type='int8', cpu_threads=4, local_files_only=True)

@lru_cache(maxsize=1)
def diarizer():
    cfg = sh.OfflineSpeakerDiarizationConfig(
        segmentation=sh.OfflineSpeakerSegmentationModelConfig(
            pyannote=sh.OfflineSpeakerSegmentationPyannoteModelConfig(model=str(ROOT/'segment.onnx'),window_shift_ratio=.1)),
        embedding=sh.SpeakerEmbeddingExtractorConfig(model=str(ROOT/'embedding.onnx')),
        clustering=sh.FastClusteringConfig(num_clusters=-1, threshold=.54),
        min_duration_on=.18, min_duration_off=.29)
    if not cfg.validate():
        raise RuntimeError('Modelos de diálogo em falta.')
    return sh.OfflineSpeakerDiarization(cfg)

def group_words(words, turns, duration):
    # Assign words by overlap, breaking ties by proximity to the turn centre.
    groups, ids = [], {}
    for w in words:
        if not w.word.strip():
            continue
        def score(t):
            overlap = min(w.end,t.end)-max(w.start,t.start)
            return overlap, -abs(w.start+w.end-t.start-t.end)
        turn = max(turns, key=score, default=None)
        key = turn.speaker if turn else 0
        speaker = ids.setdefault(key, len(ids))
        prev = groups[-1] if groups else None
        if (prev and speaker == prev['speaker'] and w.start-prev['end']<(.85 if prev['text'].endswith(',') else .55) and
            w.end-prev['start']<16 and not (w.end-prev['start']>7 and prev['text'].endswith(('.','?','!')))):
            prev['end'] = w.end
            prev['text'] += w.word
            prev['last'] = turn
        else:
            groups.append(dict(start=w.start,end=w.end,text=w.word.strip(),speaker=speaker,first=turn,last=turn))
    for i,g in enumerate(groups):
        first,last = g.pop('first'),g.pop('last')
        if first and abs(first.start-g['start'])<.7 and (not i or groups[i-1]['end']<=first.start):
            g['start']=first.start
        if last and abs(last.end-g['end'])<.55:
            g['end']=last.end
        limit = groups[i+1]['start'] if i+1<len(groups) else duration
        g['start'] = round(max(0,min(g['start'],duration-.05)),3)
        g['end'] = min(duration,round(max(g['start']+.051,min(limit,g['end'])),3))
    return groups

@lru_cache(maxsize=4)
def translator(pair):
    folder = ROOT / pair
    model = ctranslate2.Translator(str(folder/'model'), device='cpu', compute_type='int8', intra_threads=4)
    if (folder/'bpe.model').exists():
        from subword_nmt.apply_bpe import BPE
        from sacremoses import MosesTokenizer, MosesDetokenizer, MosesPunctNormalizer
        with (folder/'bpe.model').open() as f:
            bpe = BPE(f)
        src, dst = pair.split('_')
        norm, tok, detok = MosesPunctNormalizer(lang=src), MosesTokenizer(lang=src), MosesDetokenizer(lang=dst)
        def encode(t):
            return bpe.segment_tokens(tok.tokenize(norm.normalize(t)))
        def decode_tokens(t):
            return detok.detokenize(' '.join(t).replace('@@ ', '').split())
    else:
        codec = spm.SentencePieceProcessor(model_file=str(folder/'sentencepiece.model'))
        def encode(t):
            return codec.encode(t, out_type=str)
        decode_tokens = codec.decode_pieces
    return model, encode, decode_tokens

def translate(lines, src, dst):
    src,dst=base_language(src),base_language(dst)
    if src==dst:
        return lines
    report('translating')
    translated=[phrases.equivalent(line,src,dst) for line in lines]
    unknown=[i for i,t in enumerate(translated) if t is None]
    if unknown:
        rest=[lines[i] for i in unknown]
        if 'en' not in (src,dst):
            rest=[phrases.english_pivot(line) for line in _translate_batch(rest,src,'en')]
            src='en'
        for i,value in zip(unknown,_translate_batch(rest,src,dst),strict=True):
            translated[i]=value
    return translated

def _translate_batch(lines,src,dst):
    if src=='en' and dst=='hi':
        # In a timetable "leaves" means departure, not leaving an object behind.
        departure=r"\b((?:train|bus|flight|ferry) )leaves(?= at )"
        future=r"\b((?:train|bus|flight|ferry) will )leave(?= at )"
        hour=r"\b(departs?) at (one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?= in the (?:morning|afternoon|evening)\b)"
        lines=[re.sub(departure,r"\1departs",line,flags=re.I) for line in lines]
        lines=[re.sub(hour,r"\1 at \2 o’clock",re.sub(future,r"\1depart",line,flags=re.I),flags=re.I) for line in lines]
    model, encode, detok = translator(src+'_'+dst)
    results = model.translate_batch([encode(t) for t in lines],beam_size=4,max_batch_size=10,
                                    repetition_penalty=1.04,num_hypotheses=3)
    output=[]
    for text,result in zip(lines,results,strict=True):
        candidates=[detok(tokens).replace('▁',' ').strip() for tokens in result.hypotheses]
        def usable(candidate):
            if not candidate or re.search(r'[\ue000-\uf8ff\ufffd]',candidate):return False
            # Only reject loops absent from the source. Repeated song lyrics are valid.
            if len(candidate)>max(12,2*len(text)) and re.search(r'(.{1,20}?)\1{4,}',candidate) and not re.search(r'(.{1,20}?)\1{4,}',text):
                return False
            return True
        options=[line for line in candidates if usable(line)]
        if not options:
            retry=model.translate_batch([encode(text)],beam_size=5,no_repeat_ngram_size=3,repetition_penalty=1.15)[0]
            line=detok(retry.hypotheses[0]).replace('▁',' ').strip()
            if not usable(line):
                raise UserError('Tradução inconclusiva. Revê o texto da fala.')
            options=[line]
        # Prefer translations that retain explicit clock times including minutes.
        times=re.findall(r'(?<!\d)\d{1,2}:\d{2}(?!\d)',text)
        if times:
            options.sort(key=lambda t:sum(t.count(v)<times.count(v) for v in times))
        value=phrases.english_result(text,src,options) if dst=='en' else options[0]
        output.append(value)
    return output

def analyse(audio, src, dst, duration=None):
    if duration is None:duration=len(audio)/16000
    def chunks(done,total):
        report('detect_speakers',done,total)
        return 0  # Continue diarization.
    report('detect_speakers')
    turns = diarizer().process(audio,callback=chunks).sort_by_start_time()
    seconds=max(1,ceil(duration))
    report('transcribing_seconds',0,seconds)
    segments, info = recognizer().transcribe(audio,language=base_language(src) if src!='auto' else None,
        beam_size=3, word_timestamps=True, condition_on_previous_text=False, vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=550, speech_pad_ms=250))
    if info.language not in LANGS:
        raise UserError('Idioma não reconhecido. Seleciona o idioma de origem e tenta novamente.')
    # Whisper yields segments on the original timeline, including gaps skipped by VAD.
    words=[]
    done=0
    for segment in segments:
        words.extend(w for w in segment.words if w.end>w.start or w.word.strip())
        position=min(seconds-1,int(segment.end))
        if position>done:
            done=position
            report('transcribing_seconds',done,seconds)
    groups = group_words(words, turns, duration)
    if not groups:
        raise UserError('Não foi possível detetar fala. Tenta uma gravação com menos ruído.')
    report('transcribing_seconds',seconds,seconds)
    sentences = [re.split(r'(?<=[.!?])\s+', g['text']) for g in groups]
    lines = [text for parts in sentences for text in parts]
    translated = iter(translate(lines, info.language, dst))
    for g,parts in zip(groups,sentences):
        g['translation']=' '.join(next(translated) for _ in parts)
    return dict(duration=duration,src=info.language,dst=dst,segments=groups)

class _DiiVoice(PiperVoice):
    def phonemize(self,text):
        sentences=super().phonemize(text)
        if not (self.config.phoneme_id_map or {}).get('ɹ') or '[[' in text:
            return sentences
        return [european.dii_clusters(phones) for phones in sentences]

@lru_cache(maxsize=4)
def load_voice(key):
    path = ROOT/'voices'/f'{key}.onnx'
    opts = ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    config = PiperConfig.from_dict(json.loads(Path(str(path)+'.json').read_text()))
    voice_type=_DiiVoice if key=='pt2' else PiperVoice
    return voice_type(session=ort.InferenceSession(str(path),sess_options=opts,providers=['CPUExecutionProvider']),config=config)

def natural_voices(lang):
    # A regional choice always starts with its native pair, never a mixed
    # Kokoro cast. References and profiles need only a single timbre transfer.
    if lang in ('pt-PT','pt-BR'):return []
    folder=ROOT/natural.PACK
    if all((folder/f).is_file() for f in ('model.int8.onnx','voices.bin','tokens.txt')):
        return natural.VOICES.get(lang,[])
    return []

def default_voices(lang,count):
    return [10+i%len(natural.CAST) for i in range(count)]

def voice_name(key):
    return natural.CAST[key-10 if key>=10 else key][1]

@lru_cache(maxsize=1)
def preset_tones():
    values=np.load(Path(__file__).parent/'static'/'timbres.npy',allow_pickle=False)
    if values.shape!=(len(natural.CAST),256) or not np.isfinite(values).all():raise ValueError('Invalid voice data')
    return values

@lru_cache(maxsize=1)
def prepare_converter():
    cloning.install(ROOT)

@dataclass(frozen=True)
class Preset:
    key:int
    @property
    def name(self):
        return voice_name(self.key)

def quality_voice(voice,fidelity):
    if isinstance(voice,int) and voice>=10 and fidelity:
        return Preset(voice)
    if isinstance(voice,cloning.Profile) and not voice.prompt:return voice
    if isinstance(voice,(voice_pack.Reference,cloning.Profile)):
        return voice if voice.fast!=fidelity else replace(voice,fast=not fidelity)
    return voice

# Chatterbox supports one Portuguese text token. For European Portuguese
# and languages without a text token use its speech encoder instead.
CODEC_LANGS=frozenset(('pt-PT','bn','id'))

def chatter_language(lang):
    return 'pt' if lang=='pt-BR' else lang

def has_reference(voice):
    if isinstance(voice,Preset):return True
    if isinstance(voice,voice_pack.Reference):return not voice.fast
    return isinstance(voice,cloning.Profile) and bool(voice.prompt) and not voice.fast

def direct_voice(lang,voice):
    return has_reference(voice) and chatter_language(lang) in chatter.LANGS and reference_models.present(ROOT)

def codec_voice(lang,voice):
    return lang in CODEC_LANGS and has_reference(voice) and reference_models.present(ROOT)

@lru_cache(maxsize=20)
def _preset_sample(root,key):
    # Generate a local conditioning sample from the built-in voice itself.
    # It never needs a recording, a file in the user's library, or the network.
    if key in (12,13,14,15):
        return speak('A manhã está tranquila. Vamos dar um passeio à beira do mar.','pt',key)
    return speak('The morning is quiet. Let us go for a walk along the shore.','en',key)

def _voice_prompt(voice):
    if isinstance(voice,Preset):return _preset_sample(ROOT,voice.key)
    if isinstance(voice,voice_pack.Reference):return voice.original()
    return np.frombuffer(voice.prompt,dtype='<i2').astype('float32')/32768.,16000

@lru_cache(maxsize=24)
def demo(lang,voice):
    # Session only. Replaying a demo never requires a temporary audio file.
    with speech_line(0,1):
        signal,sr=speak(spoken_preview(lang),lang,voice)
    mono,_=fit(signal,sr,round(len(signal)*RATE/sr)+RATE)
    return stereo_image(mono),RATE

def clear_preview_cache(data):
    """Release session audio and remove only legacy Voiceland demo files."""
    demo.cache_clear()
    _preset_sample.cache_clear()
    chatter._prompt.cache_clear()
    voice_pack.Reference.profile.cache_clear()
    directory=Path(data)/'cache'/'voice-previews'
    try:
        # Never follow symlinks or Windows junctions into another folder.
        for folder in (directory.parent.parent,directory.parent,directory):
            info=folder.lstat()
            if not stat.S_ISDIR(info.st_mode) or getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return
        for path in directory.iterdir():
            if not re.fullmatch(r'[0-9a-f]{64}\.pcm',path.name):continue
            try:
                info=path.lstat()
                if stat.S_ISREG(info.st_mode) and not getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    path.unlink()
            except OSError:
                # Another instance can be finishing a preview on Windows.
                continue
    except OSError:
        # Absent or read-only cache directories must never block shutdown.
        return

def preview_voice(lang,voice):
    if isinstance(voice,cloning.Profile):
        return demo.__wrapped__(lang,voice)
    return demo(lang,voice)

def speak(text, lang, voice, length_scale=None):
    from .spoken_numbers import spoken
    if lang=='pt-PT':text=european.reading(text)
    text=spoken(text,lang)
    if direct_voice(lang,voice):
        return chatter.speak(ROOT/reference_models.PACK,text,chatter_language(lang),*_voice_prompt(voice))
    if codec_voice(lang,voice):
        base=voice.key if isinstance(voice,Preset) else voice.base
        # A clear native reading provides pronunciation. The decoder takes
        # the speaker identity from the reference, independently of this reader.
        source,rate=speak(text,lang,0 if lang=='pt-PT' else base%2,length_scale)
        return chatter.convert(ROOT/reference_models.PACK,source,rate,*_voice_prompt(voice))
    if isinstance(voice,Preset):voice=voice.key
    if isinstance(voice,voice_pack.Reference):
        profile=voice.profile(ROOT)
        base=voice.base if natural_voices(lang) else voice.base%2
        scale=(length_scale or 1.)*voice.pitch*voice.pace
        samples,sr=_profile_source(text,lang,base,scale)
        y,rate=cloning.convert(ROOT,samples,sr,profile)
        return y,round(rate*voice.pitch)
    if isinstance(voice,cloning.Profile):
        sound,rate=_profile_source(text,lang,voice.base,length_scale)
        return cloning.convert(ROOT,sound,rate,voice)
    # Use the same native source for regular, cloned and character voices.
    # The native slots themselves need no conversion. Other slots enter
    # the existing timbre path below, which calls back with 0 or 1.
    if lang=='pt-PT' and (voice<10 or voice in (12,13)):
        return speak(text,'pt',voice%2,length_scale)  # Dii / Tugão
    if lang=='pt-BR' and (voice<10 or voice in (14,15)):
        if not natural_voices('pt'):
            raise UserError('Falta o modelo de português do Brasil. Executa a atualização para instalar o Kokoro.')
        return speak(text,'pt',14+voice%2,length_scale)  # Dora / Alex, pt-br
    if voice>=10:
        slot=voice-10
        sid,name=natural.CAST[slot]
        if slot>=10:
            pitch=natural.PITCH[slot-10]
            pacing={'child':.98,'senior':1.08,'soft':1.04}.get(natural.STYLES[slot-10],1.)
            length_scale=(length_scale or 1.)*pitch*pacing
        if sid<0 and lang=='pt':
            return speak(text,lang,slot%2,length_scale)
        if sid<0 or not natural_voices(lang):
            # For languages without a native model for this speaker, transfer
            # the selected synthetic timbre onto local speech in that language.
            prepare_converter()
            profile=cloning.Profile(name,preset_tones()[slot],slot%2,str(voice))
            sound,rate=_profile_source(text,lang,slot%2,length_scale)
            return natural.character(*cloning.convert(ROOT,sound,rate,profile),slot)
        parts,rate=natural.speak(ROOT/natural.PACK,text,lang,slot,speed=1/(length_scale or 1.))
    else:
        female=voice%2==0
        key=lang+('2' if female==(lang in ('pt','es','de')) else '')
        if lang in ('id','bn','zh'):key=lang
        model=load_voice(key)
        scale=model.config.length_scale*(length_scale or 1.)
        config=SynthesisConfig(length_scale=scale, speaker_id=(15 if female else 9) if lang=='bn' else (1 if key=='es2' else None))
        if key=='pt2':
            # Give short consonants room before the 40 ms voice conversion step.
            config=SynthesisConfig(length_scale=scale*1.14,noise_scale=.46,noise_w_scale=.12)
        elif key=='pt':
            config=SynthesisConfig(length_scale=scale*1.16,noise_scale=.43,noise_w_scale=.22)
        parts=[c.audio_float_array for line in textwrap.wrap(text,210) for c in model.synthesize(line,config)]
        pitch=1.
        if lang in ('id','zh') and not female:pitch=.81
        if lang=='ar' and female:pitch=1.27
        rate=round(model.config.sample_rate*pitch)
    # Keep breaths around words, give sentences room and taper abrupt edges.
    chunks=[]
    for part in parts:
        indices=np.flatnonzero(abs(part)>.006)
        if not len(indices):continue
        clip=part[max(0,indices[0]-rate//40):indices[-1]+rate//25].copy()
        n=min(len(clip)//2,rate//200)
        if n:
            ramp=np.linspace(0,1,n,dtype=np.float32)
            clip[:n]*=ramp
            clip[-n:]*=ramp[::-1]
        if chunks:chunks.append(np.zeros(round(.15*rate),dtype=np.float32))
        chunks.append(clip)
    if not chunks:raise UserError('Não foi possível ler uma das falas. Revê o texto.')
    signal=np.concatenate(chunks)
    # Match the perceived levels of voices from different model families.
    active=signal[abs(signal)>.01]
    if len(active):
        signal*=min(.94/max(.01,float(abs(signal).max())),.15/np.sqrt(np.mean(active**2)))
    return natural.character(signal,rate,voice-10) if voice>=20 else (signal,rate)

def _profile_source(text,lang,base,scale):
    # Keep Dii's more precise consonants for timbre transfer. Let the
    # reference, not a resampled and artificially sped-up recording, set the voice.
    return speak(text,lang,0 if lang=='pt-PT' else base,scale)

def finish_voice(samples,rate):
    # Match the energy of active 50 ms windows without amplifying pauses.
    y=np.asarray(samples,dtype=np.float32).copy()
    if not len(y) or not np.isfinite(y).all():
        raise UserError('Não foi possível gerar uma das falas.')
    window=min(len(y),rate//20)
    frames=y[:len(y)//window*window].reshape(-1,window)
    energy=(frames**2).mean(axis=1)
    active=energy[energy>energy.max()*.01]
    if active.size:
        y*=min(2.,.13/np.sqrt(active.mean()))
    # Soft knee only on the loudest peaks. Avoid a hard edge at a cue boundary.
    peaks=abs(y)>.74
    y[peaks]=np.sign(y[peaks])*(.74+.19*np.tanh((abs(y[peaks])-.74)/.19))
    n=min(len(y)//2,rate//200)
    if n:
        ramp=np.sin(np.linspace(0,np.pi/2,n,dtype=np.float32))**2
        y[:n]*=ramp
        y[-n:]*=ramp[::-1]
    return y

def fit(signal, sample_rate, size,*,sync=False):
    # FFmpeg's WSOLA tempo filter keeps pitch independent of the target duration.
    ratio=len(signal)*RATE/(size*sample_rate)
    speed=max(.78 if sync else 1.,ratio)
    graph=av.filter.Graph()
    node=graph.add_abuffer(sample_rate=sample_rate,format='flt',layout='mono',time_base=Fraction(1,sample_rate))
    # Remove sub-bass rumble and gently bring out consonants.
    for kind,params in [('highpass','f=55:p=2'),('equalizer','f=2800:t=q:w=0.85:g=1.25')]:
        stage=graph.add(kind,params)
        node.link_to(stage)
        node=stage
    while speed>2:
        stage=graph.add('atempo','2')
        node.link_to(stage)
        node=stage
        speed/=2
    if abs(speed-1)>.0001:
        node.link_to(stage:=graph.add('atempo',f'{speed:.6f}'))
        node=stage
    node.link_to(output:=graph.add('aresample',f'{RATE}:filter_size=64:kaiser_beta=11'))
    output.link_to(graph.add('abuffersink'))
    graph.configure()
    frame=av.AudioFrame.from_ndarray(signal.astype('float32')[None,:], format='flt',layout='mono')
    frame.sample_rate=sample_rate
    frame.pts=0
    graph.push(frame)
    graph.push(None)
    chunks=[]
    while True:
        try:
            chunks.append(graph.pull().to_ndarray().ravel())
        except av.error.EOFError:
            break
    out=np.concatenate(chunks) if chunks else []
    if not len(out) or ratio>3.5:
        raise UserError('Uma fala é demasiado longa para o tempo disponível. Encurta o texto ou ajusta os tempos.')
    if len(out)>size or (sync and .78<=ratio and abs(len(out)-size)<RATE*.045):
        out=np.interp(np.linspace(0,len(out)-1,size),np.arange(len(out)),out)
    return finish_voice(out,RATE), ratio

class SpeechCache:
    """Keep dry takes in project memory, before timing, pitch and stereo processing."""
    def __init__(self,limit=96*1024**2):
        self.limit=limit
        self.takes=OrderedDict()
        self.size=0

    def clear(self):
        self.takes.clear()
        self.size=0

    def synthesize(self,text,lang,voice,length_scale=None):
        # A profile can be copied when the user toggles fidelity. Its key
        # identifies the recording until the profile library is refreshed.
        identity=(voice.key,voice.fast) if isinstance(voice,cloning.Profile) else voice
        key=(text,lang,identity,length_scale)
        if key in self.takes:
            self.takes.move_to_end(key)
            return self.takes[key]
        take=speak(text,lang,voice) if length_scale is None else speak(text,lang,voice,length_scale=length_scale)
        size=take[0].nbytes
        if size<=self.limit:
            while self.size+size>self.limit or len(self.takes)>=2048:
                self.size-=self.takes.popitem(last=False)[1][0].nbytes
            self.takes[key]=take
            self.size+=size
        return take

def timed_voice(text,lang,voice,size,*,cache=None):
    synthesize=cache.synthesize if cache is not None else speak
    sound,rate=synthesize(text,lang,voice)
    ratio=len(sound)*RATE/(size*rate)
    # Let the model phrase a tight line faster before stretching its waveform.
    # Retain the first take if the second one is longer or implausibly short.
    if direct_voice(lang,voice) or codec_voice(lang,voice):
        # The reference model has no native speed input. Retiming happens once.
        return fit(sound,rate,size,sync=True)
    if 1.12<ratio<=3.5:
        scale=1/min(1.10 if lang=='pt-PT' else 1.22,ratio)
        second,sr=synthesize(text,lang,voice,length_scale=scale)
        adjusted=len(second)*RATE/(size*sr)
        if .78<=adjusted<ratio:
            sound,rate=second,sr
    elif .50<ratio<.87:
        # Phrase a short translation a little more slowly before WSOLA.
        second,sr=synthesize(text,lang,voice,length_scale=min(1.16,1/ratio))
        adjusted=len(second)*RATE/(size*sr)
        if ratio<adjusted<=1.05:
            sound,rate=second,sr
    result,_=fit(sound,rate,size,sync=True)
    return result,ratio

def stereo_image(mono,pan=0.):
    """Dry dialogue in the middle, with a quiet, mono-compatible side signal."""
    mid=np.asarray(mono,dtype=np.float32)
    side=mid*pan
    # Short, spectrally different early reflections. No spill into other cues.
    for delay,level in ((.0067,.056),(.0123,-.041),(.0181,-.015)):
        n=round(delay*RATE)
        if n<len(mid):side[n:]+=level*mid[:-n]
    fade=min(len(side),RATE//160)
    if fade:side[-fade:]*=np.linspace(1.,0.,fade,dtype=np.float32)
    return np.column_stack((mid+side,mid-side))*.89


def pcm24(block):
    # Signed little-endian 24-bit PCM. Tame overlapping speech peaks without
    # changing the gain of unrelated speakers or introducing noise in gaps.
    y=block.copy()
    over=np.abs(y)>.88
    y[over]=np.sign(y[over])*(.88+.09*np.tanh((np.abs(y[over])-.88)/.09))
    packed=np.rint(y*8388607).astype('<i4').view('u1').reshape(-1,4)
    return packed[:,:3].tobytes()


def wav_bytes(mix,rate=RATE):
    """Encode an individual voice sample at its actual sample rate."""
    if mix.ndim==1:mix=stereo_image(mix)
    buf=io.BytesIO()
    with wave.open(buf,'wb') as out:
        out.setparams((2,3,rate,len(mix),'NONE','NONE'))
        out.writeframesraw(pcm24(mix))
    return buf.getvalue()


def _controls(speed,pitch):
    speed,pitch=float(speed),float(pitch)
    if not (.5<=speed<=2 and -12<=pitch<=12):
        raise ValueError('Invalid playback speed or pitch')
    return speed,pitch


def adjust_audio(audio,rate,speed=1.,pitch=0.):
    """Shift by semitones, then compensate duration separately using WSOLA."""
    speed,pitch=_controls(speed,pitch)
    if speed==1 and pitch==0:return audio
    x=np.asarray(audio,dtype=np.float32)
    if x.ndim not in (1,2) or (x.ndim==2 and x.shape[1]!=2) or not len(x):
        raise ValueError('Expected mono or stereo audio')
    # Both stereo channels need the same splice points to retain their image.
    channels=1 if x.ndim==1 else 2
    layout='mono' if channels==1 else 'stereo'
    target=max(1,round(len(x)/speed))
    virtual=round(rate*2**(pitch/12))
    graph=av.filter.Graph()
    node=graph.add_abuffer(sample_rate=virtual,format='flt',layout=layout,time_base=Fraction(1,virtual))
    if virtual!=rate:
        node.link_to(stage:=graph.add('aresample',f'{rate}:filter_size=64:kaiser_beta=11'))
        node=stage
    tempo=speed*rate/virtual
    # Stay in atempo's overlap-add range, even at the extremes of both controls.
    while abs(tempo-1)>1e-6:
        factor=min(2.,max(.5,tempo))
        node.link_to(stage:=graph.add('atempo',f'{factor:.9f}'))
        node=stage
        tempo/=factor
    node.link_to(graph.add('abuffersink'))
    graph.configure()
    # Flush the resampling and overlap windows before clipping to the exact clock.
    packed=np.zeros((1,x.size+round(virtual*.15)*channels),dtype='float32')
    packed[0,:x.size]=x.reshape(-1)
    frame=av.AudioFrame.from_ndarray(packed,format='flt',layout=layout)
    frame.sample_rate=virtual
    frame.pts=0
    graph.push(frame)
    graph.push(None)
    pieces=[]
    while True:
        try:
            pieces.append(graph.pull().to_ndarray().reshape(-1,channels))
        except av.error.EOFError:
            break
    if not pieces:raise UserError('Não foi possível gerar uma das falas.')
    result=np.concatenate(pieces)[:target].copy()
    if len(result)<target:result=np.pad(result,((0,target-len(result)),(0,0)))
    # Taper the boundary without touching the gain of unrelated cues.
    fade=min(target//2,rate//250)
    if fade:
        ramp=np.linspace(0,1,fade,dtype=np.float32)[:,None]
        result[:fade]*=ramp
        result[-fade:]*=ramp[::-1]
    return result[:,0] if channels==1 else result


def render(job):
    speed,pitch=_controls(getattr(job,'speed',1.),getattr(job,'pitch',0.))
    cache=getattr(job,'cache',None)
    frames=round(job.duration*RATE/speed)
    if frames*6+36 > 0xffffffff:
        raise UserError('O áudio ultrapassa a capacidade do formato WAV clássico (4 GiB). Exporta em partes.')
    rows=sorted(enumerate(job.segments),key=lambda entry:entry[1].start)
    report('dubbing',0,len(rows))
    speakers=list(dict.fromkeys(getattr(g,'speaker',0) for _,g in rows))
    pans={key:0. if len(speakers)==1 else .085*(2*i/(len(speakers)-1)-1)
          for i,key in enumerate(speakers)}
    fast=[]
    # Only keep active overlapping lines plus a short mix buffer in float.
    buf=io.BytesIO()
    cursor=0
    active=[]
    with wave.open(buf,'wb') as out:
        out.setparams((2,3,RATE,frames,'NONE','NONE'))
        for offset in range(0,frames,RATE*5):
            stop=min(frames,offset+RATE*5)
            mix=np.zeros((stop-offset,2),dtype=np.float32)
            while cursor<len(rows):
                i,g=rows[cursor]
                start=round(g.start*RATE/speed)
                if start>=stop:break
                cursor+=1
                end=min(frames,round(g.end*RATE/speed))
                if not 0<=start<end:raise UserError(f'Verifica os tempos da fala {i+1}.')
                try:
                    original=min(round(job.duration*RATE),round(g.end*RATE))-round(g.start*RATE)
                    with speech_line(cursor-1,len(rows)):
                        sound,ratio=timed_voice(g.translation,job.dst,g.voice,original,cache=cache)
                    sound=adjust_audio(sound,RATE,speed,pitch)
                except UserError as e:
                    raise UserError(f'Fala {i+1} — {e}')
                if ratio>1.45:fast.append(i+1)
                stereo=stereo_image(sound[:end-start],pans[getattr(g,'speaker',0)])
                active.append((start,stereo))
                report('dubbing',cursor,len(rows))
                if cursor==len(rows) and stop<frames:
                    report('mixing')
            for start,sound in active:
                left,right=max(start,offset),min(stop,start+len(sound))
                if right>left:mix[left-offset:right-offset]+=sound[left-start:right-start]
            active=[(s,y) for s,y in active if s+len(y)>stop]
            out.writeframesraw(pcm24(mix) if active or mix.any() else bytes(len(mix)*6))
    return buf.getvalue(),fast


def prepare_plain(text,src,dst):
    """Treat auto as narration in the chosen voice language. No media or clock required."""
    from . import plain_text
    if src=='auto':src=dst
    if src not in AUDIO_NAMES or dst not in AUDIO_NAMES:raise ValueError('Unsupported language')
    lines=plain_text.split(text)
    result=translate(lines,src,dst)
    return dict(plain=True,duration=0.,src=src,dst=dst,segments=[
        dict(text=original,translation=translated,speaker=0,name='',start=0.,end=0.)
        for original,translated in zip(lines,result,strict=True)])


def render_plain(job):
    """Narrate at natural speed. Derive cue times from the PCM actually written."""
    speed,pitch=_controls(getattr(job,'speed',1.),getattr(job,'pitch',0.))
    if not job.segments:raise ValueError('Empty narration')
    cache=getattr(job,'cache',None)
    synthesize=cache.synthesize if cache is not None else speak
    report('dubbing',0,len(job.segments))
    speakers=list(dict.fromkeys(getattr(g,'speaker',0) for g in job.segments))
    pans={key:0. if len(speakers)==1 else .085*(2*i/(len(speakers)-1)-1)
          for i,key in enumerate(speakers)}
    times=[]
    buf=io.BytesIO()
    with wave.open(buf,'wb') as out:
        out.setparams((2,3,RATE,0,'NONE','NONE'))
        pause=0
        for i,g in enumerate(job.segments):
            text=g.translation.strip()
            if not any(c.isalnum() for c in text):
                raise UserError(f'Verifica o texto da fala {i+1}.')
            try:
                with speech_line(i,len(job.segments)):
                    raw,rate=synthesize(text,job.dst,g.voice)
                # The filter chain resamples and normalizes without tempo adjustment.
                mono,_=fit(raw,rate,round(len(raw)*RATE/rate)+RATE)
                mono=adjust_audio(mono,RATE,speed,pitch)
            except UserError as e:
                raise UserError(f'Fala {i+1} — {e}') from e
            # Keep each boundary on a millisecond so a saved SRT round-trips exactly.
            unit=RATE//1000
            pad=(-len(mono))%unit
            pad=max(pad,50*unit-len(mono))
            start=out.tell()+pause
            end=start+len(mono)+pad
            if end*6+36>0xffffffff:
                raise UserError('O áudio ultrapassa a capacidade do formato WAV clássico (4 GiB). Exporta em partes.')
            if pause:out.writeframesraw(bytes(pause*6))
            out.writeframesraw(pcm24(stereo_image(mono,pans[getattr(g,'speaker',0)])))
            if pad:out.writeframesraw(bytes(pad*6))
            times.append((start/RATE,end/RATE))
            report('dubbing',i+1,len(job.segments))
            ending=text.rstrip('"\'»”’）)]」』 ')
            gap=300 if ending.endswith(tuple('.!?…。！？؟।॥')) else 165 if ending.endswith(tuple(',;:،؛，、；：—')) else 115
            pause=round(gap/speed)*unit
    return buf.getvalue(),times

"""Kokoro 82M, local CPU inference. Speaker IDs follow the v1.0 voice table."""
from functools import lru_cache
import textwrap
import numpy as np
import onnxruntime as ort
from piper_tts.phonemize_espeak import EspeakPhonemizer

PACK='kokoro-int8-multi-lang-v1_0'
# Stable slots alternate female and male. Negative IDs use the native
# Portuguese models. The same synthetic tone references serve other locales.
CAST=((35,'Sara'),(26,'George'),(-1,'Dii'),(-2,'Tugão'),(42,'Dora'),
      (43,'Alex'),(6,'Nicole'),(33,'Omega'),(23,'Lily'),(17,'Onyx'),
      (37,'Luna'),(13,'Leo'),(32,'Amélia'),(27,'Artur'),(0,'Vera'),
      (41,'Bruno'),(2,'Íris'),(24,'Tomás'),(30,'Clara'),(11,'Hugo'))

# These are synthetic character interpretations. Each starts from a different
# speaker embedding. Tempo is compensated separately from pitch.
STYLES=('child','child','senior','senior','deep','deep','high','high','soft','warm')
PITCH=(1.03,1.36,.94,.96,.97,.99,1.16,1.22,1.,.96)

def character(signal,rate,slot):
    if slot<10:return signal,rate
    style=STYLES[slot-10]
    pitch=PITCH[slot-10]
    if style=='senior':
        # Small, non-uniform pitch and amplitude variations, without echo.
        samples=np.arange(len(signal),dtype=np.float64)
        phase=samples*(2*np.pi/rate)
        drift=np.sin(phase*4.6+.32*np.sin(phase*1.1))
        signal=np.interp(samples+rate*.00023*drift,samples,signal).astype('float32')
        signal*=1+.023*drift
        if slot==13:
            # Add low harmonics and a subtle irregular grain for the elder.
            grain=np.sin(phase*33+.9*np.sin(phase*4.1))
            signal=.78*signal+.22*np.tanh(2.2*signal)
            signal*=1+.067*grain
    return signal,round(rate*pitch)

def profiles(lang):
    result=[]
    for index,(speaker,name) in enumerate(CAST):
        if lang=='es':
            speaker={42:28,43:29,44:53}.get(speaker,speaker)
        locale={'pt':'pt-br' if speaker in (42,43,44) else 'pt',
                'en':'en' if speaker in (23,24,26,27) else 'en-us'}.get(lang,lang)
        result.append((speaker,name,'female' if index%2==0 else 'male',locale))
    return result

VOICES={lang:profiles(lang) for lang in ('pt','en','es','it','fr','hi')}

@lru_cache(maxsize=1)
def model(folder):
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    net=ort.InferenceSession(str(folder/'model.int8.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
    tokens={line[0]:int(line.split()[-1]) for line in (folder/'tokens.txt').read_text(encoding='utf-8').splitlines() if line}
    voices=np.memmap(folder/'voices.bin',dtype='<f4',mode='r',shape=(54,510,256))
    return net,tokens,voices,EspeakPhonemizer()

def speak(folder,text,lang,index,speed=1.0):
    sid,_,_,locale=VOICES[lang][index]
    if sid<0:raise ValueError("This voice uses the Portuguese model")
    net,tokens,voices,phonemizer=model(folder)
    chunks=[]
    for part in textwrap.wrap(text,150):
        for sentence in phonemizer.phonemize(locale,part):
            ipa=''.join(sentence).replace('tʃ','ʧ').replace('dʒ','ʤ')
            if lang=='en':
                for diphthong,symbol in [('eɪ','A'),('aɪ','I'),('oʊ','O'),('əʊ','Q'),('aʊ','W'),('ɔɪ','Y')]:
                    ipa=ipa.replace(diphthong,symbol)
            ids=[tokens[s] for s in ipa if s in tokens]
            for i in range(0,len(ids),480):
                segment=ids[i:i+480]
                if not any(t>16 for t in segment):continue
                data={'tokens':np.array([[0,*segment,0]],dtype=np.int64),
                      'speed':np.array([speed],dtype=np.float32),
                      'style':voices[sid,len(segment)-1][None,:]}
                samples=net.run(['audio'],data)[0].reshape(-1)
                chunks.append(samples)
    return chunks,24000

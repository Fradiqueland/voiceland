"""Local reference-conditioned speech using the MIT Chatterbox Multilingual ONNX weights."""
from functools import lru_cache
import os
from pathlib import Path
import re

import av
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from . import acceleration,reference_models
from .progress import speech_step

RATE=24000

LANGS=frozenset(('ar','de','en','es','fr','hi','it','pt','ru','zh'))

@lru_cache(maxsize=1)
def _cangjie(folder):
    import json
    table={}
    counts={}
    for entry in json.loads((folder/'Cangjie5_TC.json').read_text(encoding='utf-8')):
        parts=entry.split('\t')
        if len(parts)<2:continue
        letter,code=parts[:2]
        rank=counts.get(code,0)
        counts[code]=rank+1
        chars=code+(str(rank) if rank else '')+'.'
        table.setdefault(letter,''.join('[cj_'+c+']' for c in chars))
    return table

def _phrases(text,lang,folder,tokenizer):
    import unicodedata
    text=' '.join(unicodedata.normalize('NFKD',text.lower()).split())
    text=text.translate(str.maketrans({'“':'"','”':'"','’':"'",'–':',','—':',','…':'...', '[':'(',']':')','<':'(', '>':')'}))
    # Prefer thought boundaries, then words. Cangjie can use up to 7 tokens per glyph.
    def split(phrase):
        clean=phrase if phrase[-1] in '.!?。？！؟' else phrase+'.'
        if lang=='zh':
            table=_cangjie(folder)
            clean=''.join(table.get(c,c) for c in clean)
        ids=tokenizer.encode('['+lang+']'+clean).ids
        if len(phrase)<=155 and len(ids)<=215:
            yield ids
            return
        middle=len(phrase)//2
        for pattern in (r'(?<=[.!?;。？！；])',r'(?<=[,，、:])',r'\s+'):
            cuts=[m.start() for m in re.finditer(pattern,phrase) if middle*.55<m.start()<middle*1.45]
            if cuts:
                middle=min(cuts,key=lambda i:abs(i-middle))
                break
        for part in (phrase[:middle].strip(),phrase[middle:].strip()):
            if part:yield from split(part)
    if text:yield from split(text)

def _mono(samples,rate):
    x=np.asarray(samples,dtype=np.float32)
    if x.ndim==2:x=x.mean(axis=1)
    if not len(x) or not np.isfinite(x).all() or np.max(abs(x))<.001:
        raise ValueError('Missing reference speech')
    x=np.ascontiguousarray(x)
    if rate!=RATE:
        resampler=av.AudioResampler(format='flt',layout='mono',rate=RATE)
        frame=av.AudioFrame.from_ndarray(x[None,:],format='flt',layout='mono')
        frame.sample_rate=rate
        x=np.concatenate([f.to_ndarray().ravel() for f in resampler.resample(frame)+resampler.resample(None)])
    return x

def _audio(samples,rate):
    # Only the reference has a duration limit. Keep the entire spoken line.
    if len(samples)<rate:raise ValueError('Missing reference speech')
    return _mono(samples[:int(rate*10)],rate)


def _session(folder,name):
    options=ort.SessionOptions()
    options.intra_op_num_threads=min(4,os.cpu_count() or 2)
    options.inter_op_num_threads=1
    options.enable_cpu_mem_arena=name!='conditional_decoder'
    # Thousands of short CPU operations share a pool. Limit busy waiting
    # between operations without putting the workers to sleep on every node.
    options.add_session_config_entry('session.intra_op.spin_duration_us','200')
    return ort.InferenceSession(str(folder/'onnx'/(name+'.onnx')),sess_options=options,providers=['CPUExecutionProvider'])

@lru_cache(maxsize=1)
def _cpu_decoder(folder):
    return _session(folder,'conditional_decoder')


class _Decoder:
    def __init__(self,folder):
        self.folder=folder

    def run(self,outputs,inputs):
        def cpu():
            return _cpu_decoder(self.folder).run(outputs,inputs)[0].reshape(-1)
        return [acceleration.decode(inputs,cpu)]


@lru_cache(maxsize=1)
def _codec(folder):
    # Conversion (pt-PT, bn, id) never needs the text-generation weights.
    reference_models.check(folder.parent)
    return _session(folder,'speech_encoder'),_Decoder(folder)

@lru_cache(maxsize=1)
def _load(folder):
    encoder,decoder=_codec(folder)
    return (Tokenizer.from_file(str(folder/'tokenizer.json')),encoder,
            _session(folder,'embed_tokens'),_session(folder,'language_model_q4'),decoder)


@lru_cache(maxsize=8)
def _prompt(folder,raw):
    audio=np.frombuffer(raw,dtype=np.float32)[None,:]
    return _codec(folder)[0].run(None,{'audio_values':audio})


class Unfinished(ValueError):
    """The model did not produce a complete utterance."""

def _decode(decoder,prompt,codes):
    _,prefix,speaker,features=prompt
    output=decoder.run(None,{'speech_tokens':np.concatenate((prefix,codes),axis=1),
                             'speaker_embeddings':speaker,'speaker_features':features})[0].reshape(-1)
    if not len(output) or not np.isfinite(output).all():
        raise Unfinished('Invalid generated speech')
    return output

def convert(folder,source,source_rate,samples,rate):
    """Revoice a locally pronounced line with the Chatterbox speech codec.

    The encoder produces one token per 40 ms. The decoder takes the reference
    prefix plus the source tokens, and returns only the revoiced source.
    """
    folder=Path(folder)
    encoder,decoder=_codec(folder)
    speech_step(1,5)
    tokens_only=ort.RunOptions()
    tokens_only.only_execute_path_to_fetches=True
    reference=_audio(samples,rate)
    # Bound joint decoder context. Prefer a voiced section over a silent intro.
    span=4*RATE
    if len(reference)>span:
        energies=np.square(reference[:len(reference)//2400*2400]).reshape(-1,2400).sum(axis=1)
        i=int(np.convolve(energies,np.ones(span//2400),'valid').argmax())*2400
        reference=reference[i:i+span]
    prompt=_prompt(folder,reference.tobytes())
    speech_step(2,5)
    x=_mono(source,source_rate)
    frame=RATE//25
    overlap=6*frame
    limit=125*frame
    total=((len(x)+frame-1)//frame)*frame
    padded=np.pad(x,(0,total-len(x)))
    output=np.zeros(total,'float32')
    start=0
    while start<total:
        end=min(total,start+limit)
        if end<total:
            # Place the crossfade over a quiet interval near the end of the chunk.
            energy=np.square(padded[end-RATE:end]).reshape(25,frame).mean(axis=1)
            end=end-RATE+(int(np.convolve(energy,np.ones(6),'valid').argmin())+6)*frame
        block=padded[start:end]
        if np.max(abs(block))<.001:
            y=np.zeros_like(block)
        else:
            audio=np.pad(block,(0,max(0,RATE-len(block))))
            codes=encoder.run(['audio_tokens'],{'audio_values':audio[None,:]},tokens_only)[0]
            speech_step(2*total+start+end,5*total)
            count=len(block)//frame
            if codes.shape[1]<count:raise Unfinished('Incomplete speech encoding')
            # Keep padding for very short lines so the decoder gets context.
            y=_decode(decoder,prompt,codes)[:len(block)].copy()
            if len(y)!=len(block) or abs(y).max()<.001:
                raise Unfinished('Incomplete speech conversion')
        if start:
            blend=np.linspace(0,1,overlap,dtype=np.float32)
            y[:overlap]=output[start:start+overlap]*(1-blend)+y[:overlap]*blend
        output[start:end]=y
        speech_step(2*total+2*end,5*total)
        if end==total:break
        start=end-overlap
    result=output[:len(x)]
    return result*(.90/max(.01,float(abs(result).max()))),RATE

def _line(folder,ids,prompt,emphasis=.5,*,part=0,count=1):
    cond=prompt[0]
    _,_,embed,lm,decoder=_load(folder)
    tokens=np.asarray([ids],dtype=np.int64)
    positions=np.where(tokens>=6561,0,np.arange(len(ids),dtype=np.int64)[None,:]-1)
    strength=np.array([emphasis],dtype=np.float32)
    past={f'past_key_values.{layer}.{kind}':np.empty((1,16,0,64),dtype=np.float32)
          for layer in range(30) for kind in ('key','value')}
    seen={6561}
    codes=[]
    total=0
    for i in range(min(550,max(125,len(ids)*5+38))):
        vector=embed.run(None,{'input_ids':tokens,'position_ids':positions,'exaggeration':strength})[0]
        if i==0:vector=np.concatenate((cond,vector),axis=1)
        total+=vector.shape[1]
        scores,*present=lm.run(None,{'inputs_embeds':vector, 'attention_mask':np.ones((1,total),dtype=np.int64),**past})
        logits=scores[0,-1].copy()
        idx=list(seen)
        logits[idx]=np.where(logits[idx]>0,logits[idx]/1.2,logits[idx]*1.2)
        # Do not let one silence token lock the greedy decoder into a loop.
        if len(codes)>=5 and len(set(codes[-5:]))==1:logits[codes[-1]]=-np.inf
        code=int(logits.argmax())
        if code==6562:break
        if code>=6561:raise Unfinished('Unexpected speech token')
        codes.append(code)
        if len(codes)>22 and len(set(codes[-20:]))<=2:
            raise Unfinished('Repeated speech tokens')
        seen.add(code)
        past=dict(zip(past,present,strict=True))
        tokens=np.array([[code]],dtype=np.int64)
        positions=np.array([[i+1]],dtype=np.int64)
    else:
        raise Unfinished('Speech model failed to finish phrase')
    if len(codes)<3:raise Unfinished('Missing speech')
    speech_step(3+2*part,3+2*count)
    output=_decode(decoder,prompt,np.asarray([codes],dtype=np.int64))
    if abs(output).max()<.002:
        raise Unfinished('Invalid generated speech')
    # Remove model padding before timing. Retain the onset and trailing fricatives.
    activity=np.flatnonzero(abs(output)>min(.004,.012*abs(output).max()))
    left=max(0,activity[0]-RATE//32)
    right=min(len(output),activity[-1]+RATE//16)
    clip=output[left:right].copy()
    n=min(len(clip)//2,RATE//200)
    if n:
        fade=np.linspace(0,1,n,dtype=np.float32)
        clip[:n]*=fade
        clip[-n:]*=fade[::-1]
    return clip


def speak(folder,text,lang,samples,rate):
    """Synthesize new speech without transferring any part of the prompt online."""
    if lang not in LANGS:raise ValueError('Unsupported language')
    folder=Path(folder)
    tokenizer=_load(folder)[0]
    phrases=list(_phrases(text,lang,folder,tokenizer))
    count=len(phrases)
    speech_step(1,3+2*count)
    x=_audio(samples,rate)
    prompt=_prompt(folder,x.tobytes())
    speech_step(2,3+2*count)
    chunks=[]
    for part,ids in enumerate(phrases):
        try:
            audio=_line(folder,ids,prompt,part=part,count=count)
        except Unfinished:
            # Retry a failed line with a shorter acoustic prompt, never return
            # a truncated token sequence or silently change to another engine.
            start=min(rate,max(0,len(samples)-rate*3))
            retry=_audio(samples[start:start+6*rate],rate)
            try:audio=_line(folder,ids,_prompt(folder,retry.tobytes()),.3,part=part,count=count)
            except Unfinished:audio=_line(folder,ids,_prompt(folder,x[:5*RATE].tobytes()),.65,part=part,count=count)
        speech_step(4+2*part,3+2*count)
        if chunks:chunks.append(np.zeros(RATE//10,dtype=np.float32))
        chunks.append(audio)
    if not chunks:raise ValueError('Missing text')
    result=np.concatenate(chunks)
    return result*(.90/max(.01,float(abs(result).max()))),RATE

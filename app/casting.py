"""Match a few seconds of each speaking part to a local voice library."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import sherpa_onnx as sh

from .progress import report
from .voice_pack import category


RATE = 16000


@lru_cache(maxsize=1)
def _extractor(root):
    model = root / 'embedding.onnx'
    if not model.is_file():
        raise FileNotFoundError(model)
    config = sh.SpeakerEmbeddingExtractorConfig(model=str(model), num_threads=2)
    return sh.SpeakerEmbeddingExtractor(config)


def _register(x):
    """Median fundamental frequency over periodic, non-silent speech frames."""
    frames = np.lib.stride_tricks.sliding_window_view(x, 800)[::320].copy()
    frames -= frames.mean(axis=1, keepdims=True)
    power = np.mean(frames**2, axis=1)
    frames = frames[power > max(1e-8, np.percentile(power, 95)*.01)]
    if not len(frames):
        return None
    corr = np.fft.irfft(np.abs(np.fft.rfft(frames, 1600))**2)
    # Normalize for the energy in each pair of overlapping windows.
    energy = np.pad((frames**2).cumsum(axis=1), ((0, 0), (1, 0)))
    lag = np.arange(34, 247)
    norms = energy[:, -1-lag] * (energy[:, -1:] - energy[:, lag])
    r = corr[:, lag] / np.sqrt(np.maximum(1e-10, norms))
    mid = r[:, 1:-1]
    peaks = (mid > r[:, :-2]) & (mid >= r[:, 2:])
    peaks &= mid >= np.maximum(.5, mid.max(axis=1, keepdims=True)*.93)
    voiced = peaks[peaks.any(axis=1)]
    if len(voiced) < max(5, len(frames)//8):
        return None
    return float(np.median(RATE / (35 + voiced.argmax(axis=1))))


def _features(root, sample):
    from faster_whisper.vad import get_speech_timestamps
    x = np.ascontiguousarray(sample, dtype='float32')
    if len(x) < RATE//4 or not np.isfinite(x).all() or abs(x).max() < .0005:
        return None
    # Keep speech only. This also discards long gaps between sampled turns.
    speech = get_speech_timestamps(x, threshold=.4, min_speech_duration_ms=160,
                                   min_silence_duration_ms=200, speech_pad_ms=50)
    if not speech:
        return None
    x = np.concatenate([x[s['start']:s['end']] for s in speech])[:5*RATE]
    if len(x) < RATE//4:
        return None
    extractor = _extractor(root)
    stream = extractor.create_stream()
    stream.accept_waveform(RATE, x)
    stream.input_finished()
    if not extractor.is_ready(stream):
        return None
    vector = np.asarray(extractor.compute(stream), dtype='float32')
    length = np.linalg.norm(vector)
    if not np.isfinite(length) or length < 1e-8:
        return None
    return vector/length, _register(x)


@lru_cache(maxsize=64)
def _reference(root, ref):
    from .engine import decode
    # Reference includes its content digest. Only cache compact features of
    # the installed voices, never the film or its speakers.
    return _features(root, decode(ref.raw())[:10*RATE])


def clear_cache():
    _reference.cache_clear()
    _extractor.cache_clear()


def _sample(audio, turns):
    # Favour longer, separate turns and avoid boundaries with other speakers.
    parts = []
    for start, end in sorted(turns, key=lambda p:p[0]-p[1])[:5]:
        if end-start < RATE//6:
            continue
        width = min(end-start, 3*RATE)
        i = start + (end-start-width)//2
        parts.append(audio[i:i+width])
        if sum(map(len, parts)) >= 8*RATE:
            break
    return np.concatenate(parts)[:8*RATE] if parts else np.empty(0)


def _assign(scores):
    """Maximize total similarity across all parts, one voice per part.

    Rectangular Hungarian assignment, with rows <= columns. A greedy assignment
    can spend the only close match for a later speaker on an ambiguous first one.
    """
    rows, cols = scores.shape
    cost = -scores
    u = np.zeros(rows+1)
    v = np.zeros(cols+1)
    owner = np.zeros(cols+1, dtype=int)
    parent = np.zeros(cols+1, dtype=int)
    for row in range(1, rows+1):
        owner[0] = row
        j = 0
        distances = np.full(cols+1, np.inf)
        visited = np.zeros(cols+1, dtype=bool)
        while owner[j]:
            visited[j] = True
            i = owner[j]
            free = np.flatnonzero(~visited)
            reduced = cost[i-1, free-1] - u[i] - v[free]
            improve = reduced < distances[free]
            distances[free[improve]] = reduced[improve]
            parent[free[improve]] = j
            j = free[distances[free].argmin()]
            delta = distances[j]
            u[owner[visited]] += delta
            v[visited] -= delta
            distances[free] -= delta
        while j:
            owner[j] = owner[parent[j]]
            j = parent[j]
    choice = np.empty(rows, dtype=int)
    taken = np.flatnonzero(owner[1:])
    choice[owner[1:][taken]-1] = taken
    return choice


def distribute(segments, pool, pinned=None, scores=None, *, automatic=False):
    """Match within the closest reference's voice category, independently of usage.

    Female, male and childlike are separate categories in the library.
    These describe timbres, not personal attributes of a speaker.
    With no audio evidence a new role can take a free slot, but automatic
    reuse needs a category. Leave that decision to the editor if necessary.
    """
    if not segments or not pool:return []
    count=1+max(g['speaker'] for g in segments)
    durations=[0]*count
    lines=[0]*count
    for g in segments:
        i=g['speaker']
        durations[i]+=max(0,round(g['end']*1000)-round(g['start']*1000))
        lines[i]+=1
    voices=list(dict.fromkeys(pool))
    chosen=[None]*count
    if pinned is not None:chosen[0]=pinned
    first=int(pinned is not None)
    if scores is None:
        # Manual order, subtitles and an unavailable matching model have no
        # voice evidence. Only manual order and subtitles allow generic reuse.
        groups={None:list(range(len(voices)))}
    else:
        groups={}
        for j,k in enumerate(voices):
            groups.setdefault(category(k),[]).append(j)
    roles={group:[] for group in groups}
    unknown=[]
    for i in range(first,count):
        if scores is None:
            roles[None].append(i)
            continue
        row=scores[i]
        # Include already assigned references here. Removing them could
        # change the category merely because one group ran out of voices.
        best=np.flatnonzero(row==np.max(row))
        categories={category(voices[j]) for j in best}
        if len(categories)!=1 or not np.any(row):
            unknown.append(i)
        else:
            roles[categories.pop()].append(i)

    for group,columns in groups.items():
        parts=roles[group]
        if not parts:continue
        free=[j for j in columns if voices[j]!=pinned]
        distinct=parts[:len(free)]
        slots=free
        if scores is not None and distinct:
            slots=[free[j] for j in _assign(scores[np.ix_(distinct,free)])]
        for i,j in zip(distinct,slots):chosen[i]=voices[j]
        if len(distinct)==len(parts) or (automatic and scores is None):continue

        # Account for every later appearance of each role in this film.
        # A manual profile outside the pool can never be reused automatically.
        used={voices[j]:(0,0) for j in columns}
        if pinned in used:used[pinned]=(durations[0],lines[0])
        for i in parts:
            if chosen[i] is None:
                j=min(columns,key=lambda j:(
                    used[voices[j]], -scores[i,j] if scores is not None else 0, j))
                chosen[i]=voices[j]
            ms,n=used[chosen[i]]
            used[chosen[i]]=(ms+durations[i],n+lines[i])

    if unknown:
        reserved=set(chosen)
        spare=iter(k for k in voices if k not in reserved and category(k)!='child')
        for i in unknown:chosen[i]=next(spare,None)
    return chosen


def match(audio, segments, refs, root, pinned=None, *, pool=None):
    """Return voice keys indexed by diarized speaker. An empty list means fallback."""
    if not refs or not segments or audio is None or not len(audio):
        return []
    root = Path(root)
    if not (root/'embedding.onnx').is_file():
        return []
    count = 1 + max(g['speaker'] for g in segments)
    if count < 1 or count > len(segments):
        return []
    if pinned is not None and count==1:return [pinned]
    turns = [[] for _ in range(count)]
    for g in segments:
        i = max(0, round(g['start']*RATE))
        j = min(len(audio), round(g['end']*RATE))
        if i < j:
            turns[g['speaker']].append((i, j))
    candidates = {}
    # Count each reference and each unpinned speaker once, including unavailable samples.
    first=1 if pinned is not None else 0
    total=len(refs)+count-first
    for done,key in enumerate(sorted(refs)):
        report('matching',done,total)
        try:
            feature = _reference(root, refs[key])
        except Exception:
            # A user can move or replace a pack while a project is open.
            continue
        if feature is not None:
            candidates[key] = feature
    if not candidates:
        return []
    keys = list(candidates)
    vectors = np.stack([v for v, _ in candidates.values()])
    registers = [pitch for _, pitch in candidates.values()]
    voices=list(dict.fromkeys(pool if pool is not None else keys))
    columns=[voices.index(k) for k in keys]
    scores=np.full((count,len(voices)),-2.)
    matched = False
    for i,spans in enumerate(turns):
        if i<first:continue
        report('matching',len(refs)+i-first,total)
        feature = _features(root, _sample(audio, spans))
        if feature is None:
            scores[i]=0
            continue
        vector, pitch = feature
        matched = True
        values = vectors @ vector
        if pitch is not None:
            # A continuous pitch distance, with no identity or gender labels.
            offsets = [abs(np.log2(pitch/p)) if p else .5 for p in registers]
            values -= .20*np.minimum(offsets, 1.)
        scores[i,columns]=values
    result=distribute(segments,voices,pinned,scores) if matched else []
    report('matching',total,total)
    return result

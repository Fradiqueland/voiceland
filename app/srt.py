"""Read timed text without a speech-recognition pass."""
from html import unescape
import re
from . import engine

TIME = r'(\d+):([0-5]\d):([0-5]\d)[,.](\d{1,3})'
TIMING = re.compile(TIME + r'\s*-->\s*' + TIME + r'(?:\s+.*)?')
TAG = re.compile(r'</?(?:i|b|u|s|font|v|c|ruby|rt)\b[^>]*>|\{\\[^}]*\}', re.I)
SPEAKER = re.compile(r'^(?:<v\s+([^>]{1,48})>|\[([^\]]{1,40})\]\s*:?|([\w][\w .\-]{0,30}):(?=\s))\s*',re.I)

def seconds(h,m,s,ms):
    return ((int(h)*3600 + int(m)*60 + int(s))*1000 + int(ms.ljust(3,'0')))/1000

def read(path):
    if path.stat().st_size>2*1024**2:
        raise engine.UserError('O ficheiro SRT ultrapassa 2 MB.')
    raw=path.read_bytes()
    try:
        text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
    except UnicodeDecodeError:
        text=raw.decode('cp1252')
    cues=[]
    speakers={}
    for i,block in enumerate(re.split(r'\n[ \t]*\n+',text.replace('\r\n','\n').replace('\r','\n').strip()),1):
        lines=block.strip().splitlines()
        if lines and lines[0].strip().isdigit():lines.pop(0)
        match=TIMING.fullmatch(lines[0].strip()) if lines else None
        if not match or len(lines)<2:
            raise engine.UserError(f'Verifica os tempos e o texto da legenda {i}.')
        values=match.groups()
        start,end=seconds(*values[:4]),seconds(*values[4:])
        if end-start < .049999:
            raise engine.UserError(f'Verifica os tempos da legenda {i}. A duração mínima é de 50 ms.')
        line=' '.join(s.strip() for s in lines[1:]).strip()
        name=''
        speaker=SPEAKER.match(line)
        if speaker and line[speaker.end():].strip():
            name=next(g for g in speaker.groups() if g).strip()
            line=line[speaker.end():]
        line=' '.join(unescape(TAG.sub('',line)).split())
        if not line or len(line)>550 or '-->' in line or '\x00' in line:
            raise engine.UserError(f'Verifica o texto da legenda {i}. Máximo de 550 caracteres.')
        person=speakers.setdefault(name.casefold(),len(speakers))
        if person>=55:
            raise engine.UserError('Máximo de 55 pessoas nas legendas.')
        cues.append(dict(text=line,start=start,end=end,speaker=person,name=name))
    return sorted(cues,key=lambda g:g['start'])

def prepare(cues,src,dst):
    if src=='auto':src=dst
    lines=engine.translate([g['text'] for g in cues],src,dst)
    return dict(duration=max(g['end'] for g in cues),src=src,dst=dst,srt=True,
                segments=[dict(g,translation=t) for g,t in zip(cues,lines,strict=True)])

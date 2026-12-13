"""Reading hints for the European Portuguese phonemizer only."""
import re
import unicodedata

# Avoid English code switching in mixed-language sentences. A word boundary
# prevents changes inside Portuguese words such as "macaco" or "macieira".
_HINTS={'voiceland':'Vóiss Lande','voyssland':'Vóiss Lande','podcast':'pód cáste',
        'podcasts':'pód cástes','windows':'Uíndous','linux':'Línux','mac':'Méque',
        'srt':'ésse érre tê','pdf':'pê dê éfe','cpu':'cê pê u','gpu':'gê pê u',
        'mp3':'éme pê três','mp4':'éme pê quatro','wav':'uêive',
        'youtube':'iutúbe','wifi':'uái fái','wi-fi':'uái fái'}
_WORDS=re.compile(r'(?<![\w@/])(?:'+'|'.join(map(re.escape,_HINTS))+r')(?!\w)',re.I)

def reading(text):
    text=unicodedata.normalize('NFC',text)
    text=_WORDS.sub(lambda m:_HINTS[m.group().lower()],text)
    # A list boundary keeps the two product names from fusing into one word.
    return re.sub(r'\bMéque e Línux\b','Méque, e Línux',text)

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

# Dii often loses the tap immediately after a stop or /f/. Its alternate
# rhotic token keeps these onsets audible. This is specific to the Dii
# checkpoint. Tugão renders the original eSpeak tap more clearly.
_ONSET=frozenset(('p','b','t','d','k','ɡ','g','f'))
_VOWELS=frozenset('aeiouɐɑɛɨɪɔʊ')

def dii_clusters(phones):
    """Keep one rhotic per onset. Leave strong, intervocalic and final R alone."""
    result=list(phones)
    for i,phone in enumerate(phones):
        if phone!='ɾ' or not i or phones[i-1] not in _ONSET:continue
        j=i+1
        if j<len(phones) and phones[j] in ('ˈ','ˌ'):j+=1
        if j<len(phones) and phones[j] in _VOWELS:
            result[i]='ɹ'
    return result

def reading(text):
    text=unicodedata.normalize('NFC',text)
    text=_WORDS.sub(lambda m:_HINTS[m.group().lower()],text)
    # A list boundary keeps the two product names from fusing into one word.
    return re.sub(r'\bMéque e Línux\b','Méque, e Línux',text)

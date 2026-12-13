"""Speech-only normalization. Numerals 0..999 are local ICU 76 spell-out
forms (see static/numerals-LICENSE.txt), with a native Bengali table.
Never apply to the editable strings, speaker IDs, time stamps or exports.
"""
from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

# Version separator, decimal separator, negative sign, percent, thousands, millions
FORMS={
    'pt':('ponto','vírgula','menos','por cento','mil','milhões'),
    'en':('point','point','minus','percent','thousand','million'),
    'es':('punto','coma','menos','por ciento','mil','millones'),
    'fr':('point','virgule','moins','pour cent','mille','millions'),
    'hi':('पॉइंट','दशमलव','ऋण','प्रतिशत','हज़ार','लाख'),
    'ar':('نقطة','فاصلة','ناقص','بالمئة','ألف','مليون'),
    'zh':('点','点','负','百分之','千','百万'),
    'bn':('পয়েন্ট','দশমিক','ঋণাত্মক','শতাংশ','হাজার','লাখ'),
    'ru':('точка','запятая','минус','процентов','тысяч','миллионов'),
    'id':('titik','koma','minus','persen','ribu','juta'),
    'de':('Punkt','Komma','minus','Prozent','tausend','Millionen'),
    'it':('punto','virgola','meno','per cento','mila','milioni'),
}
TOKEN=re.compile(r'(?P<minus>(?<!\w)[−-])?(?P<num>\d+(?:(?:[.,٫٬]|[ \u00a0\u202f](?=\d{3}(?!\d)))\d+)*)(?P<pct>[ \u00a0]?[٪%])?')
VERSION=re.compile(r'(?:\bv|version|versão|versión|versione|versi|верси[яию]|إصدار|الإصدار|संस्करण|ভার্সন|版本|voiceland)\s*$',re.I)

@lru_cache(maxsize=1)
def _tables():
    return json.loads((Path(__file__).parent/'static'/'numerals.json').read_text(encoding='utf-8'))

def _cardinal(n,lang,w):
    if n<1000:return w[n]
    if lang=='zh':
        for scale,unit in [(10**8,'亿'),(10000,'万'),(1000,'千')]:
            if n>=scale:
                a,b=divmod(n,scale)
                rest=('零' if b<scale//10 else '')+('一' if 10<=b<20 else '')+_cardinal(b,lang,w) if b else ''
                return _cardinal(a,lang,w)+unit+rest
    thousand,million=FORMS[lang][-2:]
    if lang in ('hi','bn'):
        scale,unit=next((k,u) for k,u in [(10**7,'करोड़' if lang=='hi' else 'কোটি'),(100000,million),(1000,thousand)] if n>=k)
    else:
        scale,unit=(1000000,million) if n>=1000000 else (1000,thousand)
    a,b=divmod(n,scale)
    count=w[a]
    sep=' '
    if lang=='pt':
        if a==1:count,unit=('','mil') if scale==1000 else ('um','milhão')
        if b and (b<100 or b%100==0):sep=' e '
    elif lang=='es':
        if a==1:count,unit=('','mil') if scale==1000 else ('un','millón')
        else:count=count.replace('veintiuno','veintiún').removesuffix('uno')+('un' if count.endswith(' uno') else '')
    elif lang=='fr':
        if a==1:count,unit=('','mille') if scale==1000 else ('un','million')
        elif scale==1000:count=re.sub(r'(cent|vingt)s$',r'\1',count)
    elif lang=='ru':
        if a%100 not in range(11,15) and a%10 in (1,2,3,4):
            if scale==1000:
                unit='тысяча' if a%10==1 else 'тысячи'
                count=re.sub('один$','одна',count)
                count=re.sub('два$','две',count)
            else:unit='миллион' if a%10==1 else 'миллиона'
    elif lang=='ar':
        if a==1:count=''
        elif a==2:count,unit='',unit+'ان'
        elif a<=10:unit='آلاف' if scale==1000 else 'ملايين'
        sep=' و'
    elif lang=='id' and a==1 and scale==1000:count,unit='','seribu'
    elif lang in ('de','it'):
        if scale==1000:
            if lang=='de':unit=count.removesuffix('eins')+('ein' if count.endswith('eins') else '')+'tausend'
            else:unit='mille' if a==1 else count+'mila'
            count=sep=''
        elif a==1:
            count,unit=('eine','Million') if lang=='de' else ('un','milione')
    return (count+' '+unit).strip()+(sep+_cardinal(b,lang,w) if b else '')

def spoken(text,locale):
    if not any(c.isdecimal() for c in text):return text
    lang=locale.split('-')[0]
    if lang not in FORMS:return text
    w=_tables()['pt-PT' if locale=='pt' else locale]
    dot,decimal,negative,percent=FORMS[lang][:4]
    join='' if lang=='zh' else ' '
    def digits(s):return join.join(w[int(i)] for i in s)
    def integer(s):
        if len(s)>9 or (len(s)>1 and s.startswith('0')):return digits(s)
        return _cardinal(int(s),lang,w)
    def expand(m):
        raw=''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in m['num'])
        raw=re.sub('[٬ \u00a0\u202f]','',raw).replace('٫','.')
        prefix=text[max(0,m.start()-36):m.start()]
        marked=bool(VERSION.search(prefix))
        group=',' if lang in ('en','hi','bn','ar','zh') else '.'
        if '.' in raw and ',' in raw:
            sep='.' if raw.rfind('.')>raw.rfind(',') else ','
            raw=raw.replace(',' if sep=='.' else '.','')
        parts=re.split(r'[.,]',raw)
        grouped=group in raw and len(parts[0])<=3 and parts[0]!='0' and all(len(p)==3 for p in parts[1:])
        if grouped and not marked:
            value=integer(''.join(parts))
        elif len(parts)>2 or (marked and len(parts)>1):
            value=(join+dot+join).join(integer(p) for p in parts)
        elif len(parts)==2:
            value=integer(parts[0])+join+decimal+join+digits(parts[1])
        else:value=integer(raw)
        if m['pct']:
            if lang=='ru' and len(parts)==1:
                last=int(raw[-2:])
                suffix='процентов' if 11<=last<=14 else {1:'процент',2:'процента',3:'процента',4:'процента'}.get(last%10,percent)
            else:suffix=percent
            value=percent+value if lang=='zh' else value+join+suffix
        if m['minus']:value=negative+join+value
        if prefix and prefix[-1].isalpha():value=join+value
        if text[m.end():m.end()+1].isalpha() and lang!='bn':value+=join
        return value
    # Space-separated thousands can also use a locale-specific decimal.
    # Keep version components together when a translator inserted spaces.
    text=re.sub(r'(?<!\d)\d+(?:[ \t]*\.[ \t]*\d+){2,}',lambda m:''.join(m[0].split()),text)
    return TOKEN.sub(expand,text)

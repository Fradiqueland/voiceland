"""Common stand-alone greetings that need no pivot language."""
import re
import unicodedata

# Exact whole utterances only. Never substitute into names or running text.
LANGUAGES='en pt es fr hi ar zh bn ru id de it'.split()
ROWS=[
    ('Hello','Olá','Hola','Bonjour','नमस्ते','مرحبًا','你好','নমস্কার','Здравствуйте','Halo','Hallo','Ciao'),
    ('Hello, how are you?','Olá, como estás?','¡Hola! ¿Cómo estás?','Bonjour, comment allez-vous ?','नमस्ते, आप कैसे हैं?','مرحبًا، كيف حالك؟','你好，你好吗？','হ্যালো, আপনি কেমন আছেন?','Здравствуйте, как вы?','Halo, apa kabar?','Hallo, wie geht es dir?','Ciao, come stai?'),
    ('How are you?','Como estás?','¿Cómo estás?','Comment allez-vous ?','आप कैसे हैं?','كيف حالك؟','你好吗？','আপনি কেমন আছেন?','Как вы?','Apa kabar?','Wie geht es dir?','Come stai?'),
    ('Good morning','Bom dia','Buenos días','Bonjour','सुप्रभात','صباح الخير','早上好','সুপ্রভাত','Доброе утро','Selamat pagi','Guten Morgen','Buongiorno'),
    ('Good evening','Boa noite','Buenas noches','Bonsoir','शुभ संध्या','مساء الخير','晚上好','শুভ সন্ধ্যা','Добрый вечер','Selamat malam','Guten Abend','Buonasera'),
    ('Good night','Boa noite','Buenas noches','Bonne nuit','शुभ रात्रि','تصبح على خير','晚安','শুভ রাত্রি','Спокойной ночи','Selamat tidur','Gute Nacht','Buonanotte'),
    ('Thank you very much','Muito obrigado','Muchas gracias','Merci beaucoup','बहुत धन्यवाद','شكرًا جزيلًا','非常感谢','অনেক ধন্যবাদ','Большое спасибо','Terima kasih banyak','Vielen Dank','Grazie mille')
]
def normalize(text):
    return re.sub(r'[\s,،，¡!！¿?？؟.。।]+',' ',unicodedata.normalize('NFC',text).casefold()).strip()

LOOKUP={}
for row in ROWS:
    for language,value in zip(LANGUAGES,row,strict=True):
        key=(language,normalize(value))
        # A phrase like "Boa noite" can be a greeting or a farewell.
        # Let the translator resolve ambiguous forms.
        if key in LOOKUP:LOOKUP[key]=None
        else:LOOKUP[key]=row
for language,variant,index in [('en','hi',0),('en','hi how are you',1),('pt','olá como está',1),
                              ('pt','olá como vai',1),('ar','مرحبا',0),('fr','salut',0),
                              ('fr','bonjour comment ça va',1),('ru','привет',0),('bn','হ্যালো',0),('bn','নমস্কার আপনি কেমন আছেন',1)]:
    LOOKUP[language,variant]=ROWS[index]

def equivalent(text,src,dst):
    row=LOOKUP.get((src,normalize(text)))
    if row is None:return None
    target=row[LANGUAGES.index(dst)]
    if row in (ROWS[1],ROWS[2]):return target
    end=text.rstrip()[-1:]
    if end in ('!','！'):mark='!'
    elif end in ('?','？','؟'):mark='?'
    elif end in ('.','。','।'):mark='.'
    else:return target
    if dst=='es' and mark in '!?':target=('¡' if mark=='!' else '¿')+target
    if dst=='fr' and mark in '!?':target+=' '
    if dst=='zh':mark={'!':'！','?':'？','.':'。'}[mark]
    if dst in ('hi','bn') and mark=='.':mark='।'
    if dst=='ar' and mark=='?':mark='؟'
    return target+mark

# The English pivot must keep the time of day. A bare "three o'clock"
# loses information that cannot be recovered in a second translation.
_DAY_PARTS={
    'pt':('manhã','tarde|noite'), 'es':('por la mañana|de la mañana','tarde|noche'),
    'fr':('matin','après-midi|soir'), 'hi':('सुबह','दोपहर|शाम'),
    'ar':('صباح','بعد الظهر|مساء'), 'zh':('早上|上午','下午|晚上'),
    'bn':('সকাল','বিকেল|বিকাল|সন্ধ্যা'), 'ru':('утра|утром','дня|вечера'),
    'id':('pagi','sore|malam'), 'de':('morgens|vormittag','nachmittag|abends'),
    'it':('mattina|mattino','pomeriggio|sera')
}
_DOCUMENTS={'pt':r'\bdocumentos\b','es':r'\bdocumentos\b','fr':r'\bdocuments\b',
            'it':r'\bdocumenti\b','ru':r'\bдокумент(ы|ов|ами|ам)\b','de':r'\bdokumente[n]?\b',
            'ar':'وثائق|مستندات','zh':'文件|文档','bn':'ডকুমেন্ট|নথিপত্র','id':r'\bdokumen(nya)?\b'}
_HOURS='one two three four five six seven eight nine ten eleven twelve'.split()
_HOUR=r'(?:'+'|'.join(_HOURS)+r'|0?[1-9]|1[0-2])'
_PERIOD=(r'(?:\d|\b)\s*a\.?\s*m\b|\bmorning\b',
         r'(?:\d|\b)\s*p\.?\s*m\b|\b(?:afternoon|evening)\b')

def english_result(text,src,options):
    """Prefer a faithful English hypothesis when a meaning is explicit."""
    value=options[0]
    matches=[i for i,pattern in enumerate(_DAY_PARTS.get(src,())) if re.search(pattern,text,re.I)]
    if len(matches)==1:
        period=_PERIOD[matches[0]]
        value=next((opt for opt in options if re.search(period,opt,re.I)),value)
    if src in _DOCUMENTS and re.search(_DOCUMENTS[src],text,re.I) and re.search(r'\bpapers\b',value,re.I):
        value=next((opt for opt in options if re.search(r'\bdocuments\b',opt,re.I)),
                   re.sub(r'\bpapers\b','documents',value,flags=re.I))
    value=re.sub(r'(?<=\d):\s+(?=\d\d\b)',':',value)
    value=re.sub(r'(\b[ap]\.m\.)\.$',r'\1',value,flags=re.I)
    return value

def english_pivot(text):
    """Use unambiguous full hours. Keep nonzero minutes and dates intact."""
    def expand(m):
        hour=m[1].lower()
        hour=int(hour) if hour.isdigit() else _HOURS.index(hour)+1
        pm=m[2].lower()=='p'
        if hour==12:result='noon' if pm else 'midnight'
        else:
            part=('evening' if hour>=6 else 'afternoon') if pm else 'morning'
            result=_HOURS[hour-1]+' in the '+part
        return 'at '+result+('.' if m[0].endswith('.') and m.end()==len(m.string) else '')
    text=re.sub(r"\bWhere['’]s\b","Where is",text)
    text=re.sub(r"\bat ("+_HOUR+r")(?::00| o['’]clock)(?= in the (?:morning|afternoon|evening)\b)",r'at \1',text,flags=re.I)
    text=re.sub(r"\bat (\d{1,2})(?= in the (?:morning|afternoon|evening)\b)",
                lambda m:'at '+_HOURS[int(m[1])-1] if 1<=int(m[1])<=12 else m[0],text,flags=re.I)
    return re.sub(r'\bat ('+_HOUR+r')(?::00)?\s*([ap])\.?\s*m\b\.?',expand,text,flags=re.I)

"""Plain-text input for narration. Timings are assigned after speech synthesis."""
import codecs
import re
import unicodedata


_CONTROL = re.compile(r'[\x00-\x08\x0b\x0e-\x1f\x7f-\x9f\ud800-\udfff\ufffd]')
_END = re.compile(r'''([.!?…。！？؟।॥]+)(?: ?»|["'”’）)\]」』])*''')
_ABBREVIATION = re.compile(
    r'(?<!\w)(?:mr|mrs|ms|miss|dr|dra|prof|sr|sra|srta|d|st|jr|mme|mlle|'
    r'sig|sig\.ra|herr|fr|hr|г|ул|им|д-р|e\.g|i\.e|(?:[^\W\d_]\.)+[^\W\d_])\.$', re.I)
_CLAUSE = re.compile(r'[,;:](?=\s)|[،؛，、；：—]')
_HAN = re.compile(r'[\u3400-\u9fff]')


def _validate(text):
    if _CONTROL.search(text) or not any(c.isalnum() for c in text):
        raise ValueError('Expected readable text')


def decode(data: bytes) -> str:
    """Prefer Unicode, with a fallback for older Windows text files."""
    if data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        text = data.decode('utf-32')
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode('utf-16')
    elif data.startswith(codecs.BOM_UTF8):
        text = data.decode('utf-8-sig')
    else:
        try:
            text = data.decode('utf-8')
        except UnicodeDecodeError:
            text = data.decode('cp1252')
    _validate(text)
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _sentences(line):
    start = 0
    for stop in _END.finditer(line):
        end = stop.end()
        if stop.group(1) == '?' and re.match(r'[\w-]+=', line[end:end + 80]):
            continue
        if stop.group(1) == '.' and end < len(line):
            # Keep decimals, email addresses, titles and names like J. R. Silva intact.
            if not line[end].isspace():
                continue
            prefix = line[max(start, end - 20):end]
            if _ABBREVIATION.search(prefix) or re.search(r'(?<!\w)[A-ZÀ-ÞА-Я]\.$', prefix):
                continue
        yield line[start:end].strip()
        start = end
    if start < len(line):
        yield line[start:].strip()


def _chunks(sentence):
    # Keep whole words where possible. Chinese normally has no word spaces
    # and needs more speech tokens per character than the other languages.
    start = 0
    while start < len(sentence):
        limit = 42 if _HAN.search(sentence, start, start + 42) else 145
        end = min(start + limit, len(sentence))
        if end < len(sentence):
            cuts = [m.end() for m in _CLAUSE.finditer(sentence, start + limit // 3, end + 1)
                    if m.end() <= end]
            space = sentence.rfind(' ', start, end + 1)
            if cuts:
                end = cuts[-1]
            elif space > start:
                end = space
            else:
                # Avoid starting the next chunk on a combining mark or after
                # an Indic virama or joiner in unusually long unspaced text.
                while end < len(sentence) and (
                        unicodedata.category(sentence[end]).startswith('M')
                        or unicodedata.combining(sentence[end - 1]) == 9
                        or sentence[end] in '\u200c\u200d' or sentence[end - 1] in '\u200c\u200d'):
                    end += 1
        yield sentence[start:end].strip()
        start = end
        while start < len(sentence) and sentence[start].isspace():
            start += 1


def split(text: str) -> list[str]:
    """Return speakable phrases, preserving punctuation and explicit line breaks as pauses."""
    _validate(text)
    chunks = []
    for line in text.lstrip('\ufeff').splitlines():
        for sentence in _sentences(' '.join(line.split())):
            previous = len(chunks)
            for part in _chunks(sentence):
                if any(c.isalnum() for c in part):
                    chunks.append(part)
                elif len(chunks) > previous:
                    chunks[-1] += part
    return chunks

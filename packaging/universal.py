"""Build the macOS universal2 launcher dependency from the two uv wheels."""
from pathlib import Path
import struct
import shutil
import tempfile
import zipfile

def universal_uv(x86,arm):
    # fat_header and fat_arch use network byte order. Preserve the signed
    # Mach-O images byte-for-byte, with both offsets aligned to 16 KiB.
    data=bytearray(struct.pack('>II',0xcafebabe,2)+bytes(40))
    for index,(image,expected) in enumerate(((x86,0x01000007),(arm,0x0100000c))):
        magic,cpu,sub=struct.unpack_from('<III',image)
        if magic!=0xfeedfacf or cpu!=expected:raise ValueError('Unexpected uv slice')
        data.extend(bytes(-len(data) % (1<<14)))
        struct.pack_into('>IIIII',data,8+20*index,cpu,sub,len(data),len(image),14)
        data.extend(image)
    return data

def build_universal(stage,out):
    base='Voiceland.app'
    key='Contents/Resources/uv'
    roots=[stage/arch/base for arch in ('Intel','Apple-Silicon')]
    inputs=[(root/key).read_bytes() for root in roots]
    def inventory(root):
        return {p.relative_to(root):p.read_bytes() for p in root.rglob('*') if p.is_file() and p!=root/key}
    if inventory(roots[0])!=inventory(roots[1]):raise ValueError('Mismatched Mac resources')
    with tempfile.TemporaryDirectory(dir=stage) as d:
        app=Path(d)/base
        shutil.copytree(roots[0],app)
        (app/key).write_bytes(universal_uv(*inputs))
        (app/key).chmod(0o755)
        guide=app/'Contents/Resources/README.md'
        guide.write_text(guide.read_text().replace('usa o ZIP Apple Silicon (M1 ou posterior) ou Intel consoante o processador.', 'o ZIP Universal suporta Intel e Apple Silicon.'))
        dest=out/'Voiceland-macOS-Universal.zip'
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(app.rglob('*')):
                if p.is_file():z.write(p,p.relative_to(d))
        with zipfile.ZipFile(dest) as z:
            if z.testzip():raise ValueError('Mac archive failed CRC')
            image=z.read(base+'/'+key)
            for i,source in enumerate(inputs):
                _,_,offset,size,align=struct.unpack_from('>IIIII',image,8+20*i)
                assert offset%(1<<align)==0 and image[offset:offset+size]==source
            for p in ('MacOS/Voiceland','Resources/Voiceland.command','Resources/Voiceland.sh','Resources/Update.command','Resources/uv'):
                assert (z.getinfo(base+'/Contents/'+p).external_attr>>16)&0o111

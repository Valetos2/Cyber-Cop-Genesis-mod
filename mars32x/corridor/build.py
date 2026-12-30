"""Build the standalone corridor test, using the local MARS startup in 02."""
from pathlib import Path
from hashlib import sha256
import os,sys,struct,subprocess,argparse
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import build_pair as source

BASE='f21732768e49a156044508929b4da9b910f39376ecffd001355fd9b6d9982298'
def run(*a, **kwargs):
    return subprocess.run(list(map(str,a)),check=True,**kwargs)

def compile_sh(out,defs):
    pre=os.environ.get('SH2_PREFIX','sh-elf-')
    gcc=pre+'gcc'
    opts='-m2 -mb -ffreestanding -fno-builtin -fno-common -fno-stack-protector -fomit-frame-pointer -fno-unwind-tables -O3 -Wall -Wextra -Werror'.split()
    args=[*opts,*['-D'+d for d in defs],'-I',out]
    run(gcc,*args,'-c',HERE/'main.c','-o',out/'main.o')
    run(pre+'as','--isa=sh2','--big',HERE/'boot.s','-o',out/'boot.o')
    lib=run(gcc,'-m2','-mb','-print-libgcc-file-name',stdout=subprocess.PIPE,text=True).stdout.strip()
    elf=out/'g.elf'
    run(pre+'ld','-T',HERE/'layout.ld','-Map',out/'map.txt','-o',elf,out/'boot.o',out/'main.o',lib)
    with (out/'dis.txt').open('wb') as fh:run(pre+'objdump','-d',elf,stdout=fh)
    run(pre+'objcopy','-O','binary',elf,out/'sh.bin')
    blob=(out/'sh.bin').read_bytes()
    return blob+bytes((-len(blob))%4)

def state_table(header,count):
    """Emit the seven G positions followed by optional checked load records."""
    import re
    data=header.read_text(encoding="ascii").split("static const Prop props[] = {",1)[1].split("};",1)[0]
    rows=[tuple(map(int,m.split(","))) for m in re.findall(r"\{([0-9,]+)\}",data)]
    if not (len(rows)==7 and len(rows)<=count<=127 and all(len(r)==8 for r in rows)):
        raise ValueError("state benchmark expects the G prop table and 7..127 records")
    pos=[r[:3] for r in rows]+[(9000+17*i,33+i,9800+i) for i in range(len(rows),count)]
    return "".join(f"    .word {x},{y},{z},{i}\n" for i,(x,y,z) in enumerate(pos))

def compile_md(out,defs):
    pre=os.environ.get('M68K_PREFIX','m68k-elf-')
    def asm(code):
        run(pre+'as','-m68000','--register-prefix-optional','-o',out/'md.o','-',input=code.encode())
        run(pre+'objcopy','-O','binary',out/'md.o',out/'md.bin')
        return (out/'md.bin').read_bytes()
    prefix='.equ SEND_G_CAMERA,1\n' if 'MD_LINK=1' in defs else ''
    if 'SYNC_PAD=1' in defs:prefix+='.equ STAMP_PAD,1\n'
    pad=(HERE/'pad.s').read_text(encoding='ascii')
    records=next((int(d.split('=')[1]) for d in defs if d.startswith('MD_RECORDS=')),0)
    if records:
        prefix=f".equ STATE_COUNT,{records}\n"
        if 'MD_MOTION=1' in defs:prefix+=".equ MOVE_ACTOR,1\n"
        pad=pad.split("    .ifdef SEND_G_CAMERA",1)[0]+(HERE/'state.s').read_text(encoding='ascii')
        pad+='\n'+state_table(out/'scene.h',records)
    return asm(source.runtime.gate(0x900)),asm(prefix+pad)

def generate(base,dst,defs):
    if not __debug__ or sha256(base).hexdigest()!=BASE:
        raise ValueError("run with assertions enabled and a verified local 32X 02 base")
    if 'ROUTE=7' in defs:
        defs=list(defs)
        for option in ('SYNC_PAD','LOW_LAG'):
            if not any(d.split('=')[0]==option for d in defs):defs.append(option+'=1')
    boot=base[0x3f0:0x800]
    assert sha256(boot).hexdigest()==source.BOOT_SHA
    out=dst.parent
    out.mkdir(parents=True,exist_ok=True)
    gate,pad=compile_md(out,defs)
    code=compile_sh(out,defs)
    assert len(gate)<=0xa0 and len(pad)<=0x700 and 0x240<len(code)<=0x38000
    image=bytearray(0x80000)
    image[0:0x100]=struct.pack('>64I',0x1000000,*([0x3f0]*63))
    for pos,n,s in [(0x100,16,'SEGA 32X'),(0x110,16,'(C) 2026 LAB'),(0x120,48,'Cyber-Cop / Corridor G / Lab 03'),
                    (0x150,48,'Cyber-Cop / Corridor G / Lab 03'),(0x180,14,'GM CC-G003 -00'),(0x190,16,'J'),(0x1f0,16,'JUE')]:
        image[pos:pos+n]=s.encode().ljust(n)
    struct.pack_into('>4I',image,0x1a0,0,len(image)-1,0xff0000,0xffffff)
    for i in range(1,48):
        j=0x200+6*(i-1)
        image[j:j+6]=source.jmp(0x880800 if i==1 else 0x880806)
    image[0x320:0x320+len(gate)]=gate
    struct.pack_into('>16s8I',image,0x3c0,b'CORRIDOR G LAB  ',0,0x1000,0,len(code),0x06000240,0x06000244,0x06000000,0x06000120)
    image[0x3f0:0x800]=boot
    image[0x800:0x806]=source.jmp(0x880320)
    image[0x806:0x808]=b'\x4e\x73'
    image[0x900:0x900+len(pad)]=pad
    image[0x1000:0x1000+len(code)]=code
    struct.pack_into('>H',image,398,source.checksum(image))
    assert len(image)==0x80000
    dst.write_bytes(image)
    print(dst.name,'SH',len(code),'MD',len(pad),'checksum',image[398:400].hex(),sha256(image).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('-D',dest='defs',action='append',default=[])
    a=p.parse_args()
    generate(a.base.read_bytes(),a.output.resolve(),a.defs)

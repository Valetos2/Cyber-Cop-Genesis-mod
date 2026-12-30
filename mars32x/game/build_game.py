"""Build the full game on MD 39t04 with a local, verified 32X 02 port."""
from pathlib import Path
from hashlib import sha256
from struct import pack_into, unpack_from
import os, argparse, sys, subprocess

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import build_pair as pair
from build_pair import require
MD04='8adc9d9dd8036d7fb01456edd7a5fb31d95cf416dee071e7d5d7b3162b580f4c'
MARS02='f21732768e49a156044508929b4da9b910f39376ecffd001355fd9b6d9982298'
NAME='Cyber-Cop_39t04_32X_04.32x'
SH=0x3f2000

def digest(data):
    return sha256(data).hexdigest()

def array(name,kind,values):
    return 'static const '+kind+' '+name+'[]={'+','.join(map(str,values))+'};\n'

def tables(md,out):
    require(digest(md)==MD04,'Expected 39t04')
    content=array('sine','s16',unpack_from('>640h',md,0x11508))
    content+=array('curve','u8',[v for i in [0xe4aa,0x3ed104,0x3ed12a] for v in md[i:i+38]])
    content+=array('inverse','u16',unpack_from('>320H',md,0x1e2400))
    content+=array('recip','u32',[0,0]+[(1<<32)//k for k in range(2,1024)])
    (out/'tables.h').write_text(content,encoding='ascii')

def run(*a,**kw):
    return subprocess.run(list(map(str,a)),check=True,**kw)

def compile_sh(out,edition05=False,pwm=False):
    pre=os.environ.get('SH2_PREFIX','sh-elf-')
    asm=pair.runtime.SH2
    for marker in ('.text','wait_release:\n    mov.w @(4,r11),r0',
                   'release:\n    mov.l control,r1','begin_job:','mov.w @r1+,r2'):
        require(asm.count(marker)==1,'Unexpected SH-2 runtime at '+marker)
    asm=asm.replace('.text','.section .entry,"ax"',1)
    job=(HERE/'worker.s').read_text(encoding='ascii')
    job,sprite=job.split('sprite_job:')
    asm=asm.replace('wait_release:\n    mov.w @(4,r11),r0',
        'wait_release:\n    mov.w @(4,r11),r0\n    cmp/eq #6,r0\n    bt sprite_job')
    asm=asm.replace('release:\n    mov.l control,r1','    bra release\n    nop\nsprite_job:'+sprite+'\nrelease:\n    mov.l control,r1')
    asm=asm.replace('begin_job:',job+'\nbegin_job:').replace('mov.w @r1+,r2',
        'mov.w @r1+,r2\n    mov r2,r0\n    cmp/pz r0\n    bf paint_job')
    if pwm:
        # Leave $5100..$DFFF free for the owner's private effects bank.
        for before,after in [('26008000','2600e000'),('06009000','0600f000'),
            ('06009b00','0600fb00'),('06009c00','0600fc00'),('06009a00','0600fa00'),
            ('06009ac0','0600fac0')]:
            require(asm.count(before)==1,'Unknown queue layout')
            asm=asm.replace(before,after)
        require(asm.count('next_tick:')==1,'Slave loop changed')
        asm=asm.replace('next_tick:',"""next_tick:
    mov.l r5,@-r15
    mov.l r6,@-r15
    mov.l r7,@-r15
    mov.l sndptr,r0
    jsr @r0
    nop
    mov.l @r15+,r7
    mov.l @r15+,r6
    mov.l @r15+,r5
    tst r0,r0
    bf meter_poll
sound_idle:
    mov.w @(10,r11),r0
    cmp/eq r0,r14
    bt sound_idle
    bra meter_poll
    nop
    .balign 4
sndptr: .long _sound_step
meter_poll:""")
    run(pre+'as','--isa=sh2','--big','-o',out/'startup.o','-',input=asm.encode())
    gcc=pre+'gcc'
    opts='-m2 -mb -ffreestanding -fno-builtin -fno-common -fno-stack-protector -fomit-frame-pointer -fno-unwind-tables -fwrapv -O3 -Wall -Wextra -Werror'.split()
    if edition05:opts.append('-DGAME05')
    run(gcc,*opts,'-I',out,'-c',HERE/'paint.c','-o',out/'paint.o')
    lib=run(gcc,'-m2','-mb','-print-libgcc-file-name',stdout=subprocess.PIPE,text=True).stdout.strip()
    elf=out/'game.elf'
    objs=[out/'startup.o',out/'paint.o']
    if pwm:
        # V-INT owns r1/r3/r8 even inside sound_step.
        run(gcc,*opts,'-ffixed-r1','-ffixed-r3','-ffixed-r8','-c',HERE/'pwm.c','-o',out/'pwm.o')
        objs.append(out/'pwm.o')
    run(pre+'ld','-T',HERE/'game.ld','-Map',out/'map.txt','-o',elf,*objs,lib)
    run(pre+'objcopy','-O','binary',elf,out/'sh.bin')
    blob=(out/'sh.bin').read_bytes()
    return blob+bytes((-len(blob))%4)

def paired(md,old,port):
    require(len(md)==len(old)==len(port)==0x400000,'Unexpected input size')
    require(digest(old)==pair.MD_SHA and digest(port)==MARS02 and digest(md)==MD04,'Unexpected input')
    require(digest(port[0x3f0:0x800])==pair.BOOT_SHA,'Boot mismatch')
    # Only import the verified 02 port changes, never overwrite a changed site.
    rom=bytearray(port)
    for k,(a,b) in enumerate(zip(old,md)):
        if a!=b and not (0x120<=k<0x180 or k in (398,399)):
            require(rom[k]==a,'MD/32X overlap at '+hex(k))
            rom[k]=b
    require(md[0x200:0x81e]==old[0x200:0x81e] and md[0xffbe:0x10014]==old[0xffbe:0x10014],
            'Relocated code changed')
    return rom

def build(md,old,port,out,edition05=False,pwm=False):
    rom=paired(md,old,port)
    out.mkdir(exist_ok=True,parents=True)
    tables(md,out)
    sh=compile_sh(out,edition05,pwm)
    os.environ.setdefault('M68K_PREFIX','m68k-elf-')
    source='\n'.join((HERE/f).read_text(encoding='ascii') for f in ('bridge.s','project.s'))
    if edition05:source='.equ game05,1\n'+source
    bridge=pair.assemble(source)
    require(rom[0xcf7e:0xcf84].hex()=='b3f9ffff4fd4' and rom[0x3dcd46:0x3dcd4c].hex()=='4eb90000cf78','Dispatch changed')
    require(len(bridge)<=SH-0x3f0e00 and 0x240<len(sh)<=0x8000,'Size')
    require(rom[0x3f0e00:0x3f1000]==md[0x3f0e00:0x3f1000],'Overlaps 02')
    for s in [0x120,0x150]:rom[s:s+48]=b'Cyber-Cop 39t04 32X 04'.ljust(48)
    rom[0xcf7e:0xcf84]=pair.jmp(0x3f0e00)
    require(rom[0xe842:0xe848].hex()=='47f9ffff8934','Sprite entry changed')
    rom[0xe842:0xe848]=pair.jmp(0x3f1600)
    require(rom[0x3b7c:0x3b82]==pair.jmp(0x3dd428) and rom[0xf323c:0xf3242]==pair.jmp(0x3a8df4),'Projection entry')
    rom[0x3b7c:0x3b82]=pair.jmp(0x3f1800)
    rom[0xf323c:0xf3242]=pair.jmp(0x3f1900)
    pack_into('>I',rom,0x3dcd48,0x3f1000)
    rom[0x3f1000:]=md[0x3f1000:]
    rom[0x3f0e00:0x3f0e00+len(bridge)]=bridge
    rom[SH:SH+len(sh)]=sh
    pack_into('>III',rom,0x3d4,SH,0,len(sh))
    require(len(rom)==0x400000 and rom[0x1b0:0x1bc]==md[0x1b0:0x1bc] and
            rom[0x200000:0x220000]==md[0x200000:0x220000],'SRAM or ROM size')
    pack_into('>H',rom,398,pair.checksum(rom))
    if not edition05:
        print('MD',len(bridge),'SH',len(sh),rom[398:400].hex().upper(),digest(rom))
    return bytes(rom)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('md04','md03','port02','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    require(all((a.out/NAME).resolve()!=s.resolve() for s in (a.md04,a.md03,a.port02)), 'Output aliases input')
    image=build(a.md04.read_bytes(),a.md03.read_bytes(),a.port02.read_bytes(),a.out.resolve())
    (a.out/NAME).write_bytes(image)

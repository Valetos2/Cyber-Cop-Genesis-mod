"""Compare every preview against the original 68000 cursor code.
python renderlab/test_16.py 15.bin 16.bin"""
from pathlib import Path
import sys
from random import Random
from unicorn.m68k_const import UC_M68K_REG_PC,UC_M68K_REG_A7
from verify_ui import machine
from build_16 import Update

def word(u,k,x,n=2):
    u.mem_write(0xffff0000+k,(x%(1<<(8*n))).to_bytes(n,'big'))

def run(u,p,stop=0x1efff0):
    u.reg_write(UC_M68K_REG_A7,0xfffffe00)
    word(u,0xfe00,stop,4)
    u.emu_start(p,stop,count=5000)
    assert u.reg_read(UC_M68K_REG_PC)==stop

def read(u,p,n=2):
    return u.mem_read(0xffff0000+p,n)

def check(before,after):
    a=machine(before)
    b=machine(after)
    patch=Update(Path(before).read_bytes())
    patch.cursor()
    assert patch.r[512:]==Path(after).read_bytes()[512:]
    # Inject motions *at* polling. The mouse wire protocol is unchanged.
    b.mem_write(0x18013c,b'\x4e\x75')
    preview=patch.symbols['poll16']
    rng=Random(76)
    count=0
    for level in range(9):
        for screen in [0x2106,0x7070,0x8358]:
            for i in range(130):
                location=[(63,7),(64,8),(255,135),(256,136),(319,0),(0,223)]
                x,y=location[i%6] if i<36 else (rng.randrange(320),rng.randrange(224))
                dx,dy=(i%3-1,(i//3)%3-1) if i<36 else (rng.randint(-700,700),rng.randint(-700,700))
                if not dx and not dy:dx=1
                fx,fy=rng.randrange(8),rng.randrange(8)
                for u in [a,b]:
                    for k,v in [(0x200,1),(0x1a0,1),(0x1a2,level),(0x1a4,x),(0x1a6,y),
                                (0x1bc,fx),(0x1be,fy),(0x274,1),(0x206,0x5348),(0x192,0xff00),
                                (0x29c4,0x461),(0x29ca,0x904),(0x190,3)]:
                        word(u,k,v)
                    for k,v in [(0x184,dx),(0x188,dy),(0x26b8,screen),(0x2794,0x4d38)]:
                        word(u,k,v,4)
                saved=read(b,0x180,0x100)
                run(b,preview)
                assert read(b,0x180,0x100)==saved
                run(a,0x184826)
                run(a,0x18347e,0x1834e0)
                run(a,0x183818)
                assert read(a,0x29c8,8)==read(b,0xf80,8),(level,screen,i,x,y,dx,dy)
                count+=1
    print(count,'matches: scaled movement, clamp, arrow/cross, link, no consumption')
    word(b,0x26b8,0x2106,4)
    word(b,0x184,0,4)
    word(b,0x188,0,4)
    # Opposite deltas cancel in the same game tick. Return to the base
    # position once, then leave idle frames to the normal sprite chain.
    run(b,preview)
    assert read(b,0xf88,1)==b'\1'
    run(b,preview)
    assert read(b,0xf88,1)==b'\0'
    word(b,0x184,25,4)
    for k,n in [(0x274,2),(0x206,2),(0x192,1),(0x1a0,2),(0x200,2),(0x2794,4)]:
        old=read(b,k,n)
        word(b,k,0,n)
        run(b,preview)
        assert not any(read(b,0xf88,1))
        b.mem_write(0xffff0000+k,bytes(old))
    for mode in [0x7070,0x8d42]:
        word(b,0x26b8,mode,4)
        word(b,0x118,1,1)
        word(b,0x862,1,1)
        word(b,0x7dca,0xb1)
        run(b,preview)
        assert not any(read(b,0xf88,1))
    print('idle, device, menu, pad ownership and lift lock gates OK')
    # Interrupt between the commit of X and Y. The preview must follow
    # a reference which finished consumption and then took the next batch.
    for i in range(450):
        x,y=rng.randrange(320),rng.randrange(224)
        dx,dy=rng.randrange(-400,401),rng.randrange(-400,401)
        dx2,dy2=rng.randrange(-90,91),rng.randrange(-90,91)
        fx,fy=rng.randrange(8),rng.randrange(8)
        for u in (a,b):
            word(u,0x26b8,0x2106,4)
            word(u,0x1a2,i%9)
            word(u,0x1a4,x)
            word(u,0x1a6,y)
            word(u,0x1bc,fx)
            word(u,0x1be,fy)
            word(u,0x184,dx,4)
            word(u,0x188,dy,4)
            run(u,0x184826 if u is a else patch.symbols['take16'])
            run(u,0x18347e,0x1834e0 if u is a else 0x1834ae)
            word(u,0x184,dx2,4)
            word(u,0x188,dy2,4)
        run(b,preview)
        run(a,0x184826)
        run(a,0x18347e,0x1834e0)
        run(a,0x183818)
        assert read(a,0x29c8,8)==read(b,0xf80,8),(i,x,y,dx,dy,dx2,dy2)
    print('450 interrupted updates including edge reversals OK')

if __name__=='__main__':check(*sys.argv[1:3])

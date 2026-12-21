"""38t20: distance shading with the live Genesis wall palette, from private 38t19."""
import hashlib, struct, sys
from pathlib import Path
from build_19 import Update as Parent
from build_10 import END,fill

BASE='ac471f89eb103317bef55bb1b8ed289e959ba488d426d91e22bc0b9b0efa86a1'
TAIL=0x3bbfe2
BANK=0x1e0000
CODE=0x1ef800
LOOKUP=0x1ef900
# Knots: half-cell depth, colour index. 4F has 5 distinct wall colours,
# 5F has no $666, Mission has neither $aaa nor $ccc. Both Mission layouts
# have the same indices for $444, $666 and $888: 2,4,6.
RAMPS=(
    ((2,6),(6,5),(13,4),(22,3),(32,2),(64,1)),
    ((2,6),(6,5),(13,4),(32,2),(64,1)),
    ((2,6),(14,4),(32,2),(64,1)),
)
BAYER=((0,8,2,10),(12,4,14,6),(3,11,1,9),(15,7,13,5))

def mix(ramp,depth):
    depth=max(2,min(64,depth))
    for (x,a),(y,b) in zip(ramp,ramp[1:]):
        if depth<=y:
            # At the far limit keep 1/4 of colour 2 for contrast with seam D.
            n=12 if b==1 else 16
            return a,b,((depth-x)*n*2+y-x)//(2*(y-x))
    raise AssertionError

def tile(mode,a,b,k):
    # Same phase for every face. 16 rows include the read-ahead of the
    # centre fill. The 4x8 writer expects each row twice.
    n=(4,16,16,8)[mode]
    amount=(k*n+8)//16
    def pixel(x,y):
        rank=(((0,2),(3,1))[y%2][x%2],BAYER[y%4][x%4],
              BAYER[y//2%4][x%4],(0,4,2,6,1,5,3,7)[x])[mode]
        return b if rank<amount else a
    return bytes(pixel(x,y)*16+pixel(x+1,y) for y in range(16) for x in range(0,8,2))

class Update(Parent):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[TAIL:END]==fill(TAIL,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=CODE
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t20'

    def shade(self):
        # Entries >=28 in each old bank were identical. Keep 0..28 for
        # special vision. Use the duplicate space for the new masks AND code.
        for j in range(4):
            start=BANK+j*16384
            assert set(self.src[start+28*64:start+16384])=={0x22}
        masks={}
        for i,ramp in enumerate(RAMPS):
            for d in range(256):
                key=mix(ramp,d)
                ix=masks.setdefault(key,len(masks)+29)
                # High byte: sign flag + stripe colour. Both polygon
                # writers already mask to the low 8 bits at $F7EB2.
                z=min(d//2,37)
                stripe=self.src[0xe4aa+z]+1
                if i==1 and 14<=z<18:
                    stripe=4
                elif i==2:
                    stripe=7 if z<4 else 6 if z<10 else 4 if z<18 else 2
                self.word(LOOKUP+512*i+2*d,0x8000 | stripe<<8 | ix)
        for key,ix in masks.items():
            for j in range(4):
                p=BANK+16384*j+ix*64
                assert p+64<=CODE
                self.r[p:p+64]=tile(j,*key)
        print(len(masks),'masks / mode')
        assert self.src[0xf61ba:0xf61c0].hex()=='ee4f0c4700ff'
        assert self.src[0xf03b4:0xf03ba].hex()=='45f90000e4aa'
        self.asm(f"""
depth20:
 lsr.w #7,d7
 cmpi.w #64,d7
 bls.s 1f
 moveq #64,d7
1:
 cmpi.w #0x222,0xffff284e
 bne.s special
 lea {LOOKUP},a2
 cmpi.w #0x888,0xffff2858
 beq.s mission
 cmpi.w #0x444,0xffff2852
 bne.s normal
 lea 512(a2),a2
 bra.s normal
mission:
 lea 1024(a2),a2
normal:
 add.w d7,d7
 move.w (a2,d7.w),d7
 jmp 0xf02fa
special:
 cmpi.w #28,d7
 bls.s 1f
 moveq #28,d7
1: jmp 0xf02f6

| Only prevent a stripe from disappearing into a duplicate shade.
| Keep the solid stripe writer, clipping and angle correction.
stripe20:
 lea 0xe4aa,a2
 cmpi.b #0x80,0xffff2690
 bls.s native
 moveq #0,d7
 move.b 0xffff2690,d7
 andi.w #7,d7
 jmp 0xf03c0
native:
 jmp 0xf03ba
""")
        assert self.pc<=LOOKUP
        self.link(0xf61ba,'depth20')
        self.link(0xf03b4,'stripe20')

def build(src,dst):
    orig=Path(src).read_bytes()
    a=Update(orig)
    a.shade()
    assert a.r[0x200000:]==orig[0x200000:]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-TAIL,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(*sys.argv[1:3])

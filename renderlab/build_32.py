"""38t32. Run with standard 38t31.bin and output.bin [--logo]."""
from build_31 import Update, field, END, fill
from build_19 import catalog
import struct,hashlib,sys,math
from pathlib import Path

class Patch(Update):

    def __init__(self,r):
        assert hashlib.sha256(r).hexdigest()=='dc8e8247869106453889e6736680ed47be5a851e4d34337bd72a0c3751e56f8c'
        self.src=r
        self.r=bytearray(r)
        self.pc=0x3dcee2
        self.symbols={}
        assert r[self.pc:END]==fill(self.pc,END)

    def card(self):
        pal=[0,1,1,8,14,15,15,7]

        def remap(b):return pal[b>>4]*16+pal[b&15]
        ptrs=catalog(self.src)[26][1]
        assert len(ptrs)==16
        cols=[self.add(bytes(map(remap,self.src[p:p+16]))+b'\0\0') for p in ptrs]
        base=self.add(struct.pack('>I',self.add(struct.pack('>16I',*cols))))
        self.asm(f"""
card:
 lea 0x34adc,a1
 cmpi.w #26,32(a0)
 bne.s normal
 cmpi.w #18,2(a0)
 bne.s normal
 move.l d0,-(sp)
 moveq #49,d3
 sub.b 12(a0),d3
 blo.s out
 mulu.w #80,d3
 moveq #0,d0
 move.b 8(a0),d0
 cmpi.w #80,d0
 bhs.s out
 add.w d0,d3
 lea 0xffff305a,a1
 move.b (a1,d3.w),d3
 andi.w #63,d3
 lea 0x34adc,a1
 cmpi.w #38,d3
 bne.s out
 lea {base-26*4},a1
out:
 move.l (sp)+,d0
normal:
 jmp 0xe82a
""")
        self.link(0xe824,'card')

    def gates(self):
        # x, z, outward normal. These are the yard-facing doors of
        # the two 38t31 parking maps, selected once at build time.
        from visibility_16 import floors
        from build_31 import open_air
        gates=[]
        for c,f,g in floors(self.src):
            if f!=6:continue
            mask=open_air(g)
            assert mask==self.src[0x3dbd1a+500*c:0x3dbd1a+500*(c+1)]
            rows=[]
            for i,k in enumerate(g):
                if k not in (0x84,0xc4):continue
                for delta,d in ((-80,'N'),(80,'S'),(-1,'W'),(1,'E')):
                    n=i+delta
                    if mask[n//8] & (1<<(n%8)):
                        assert (k==0xc4)==(d in 'EW')
                        rows.append((i%80,49-i//80,d))
            gates.append(rows)
        assert list(map(len,gates))==[5,10]
        # Per star horizontal direction, with the original height in Q8.
        vectors=self.add(b''.join(struct.pack('>hh',round(math.sin(a*math.tau/1024)*256),
        round(math.cos(a*math.tau/1024)*256))
        for row in field() for a,h,c in row+row[:11]))
        # Per open doorway push (axis/sign, distance to outdoor face,
        # offset from aperture centre). The list is frame local.

        def capture(rows):
            result=''
            for i,(x,z,d) in enumerate(rows):
                closed=0xc4 if d in 'EW' else 0x84
                result+=f"""
 move.b {0xffff305a+80*(49-z)+x},d1
 subi.b #{closed+1},d1
 cmpi.b #2,d1
 bhi.s 9f
 bset #{i},d0
9:
"""
            return result

        def emit(rows):
            result=''
            for i,(x,z,d) in enumerate(rows):
                xaxis=d in 'EW'
                plane=(x if xaxis else z)*256+(256 if d in 'EN' else 0)
                centre=(z if xaxis else x)*256+128
                cam=0xffff0f20 if xaxis else 0xffff0f22
                cross=cam^2
                result+=f"""
 btst #{i},d4
 beq.s 9f
 move.w #{plane},d2
 sub.w {cam},d2
 moveq #{1 if xaxis else 2},d1
 move.l a5,d0
 {'bne' if d in 'EN' else 'beq'}.s 8f
 tst.w d2
 bmi.s 9f
 bra.s 7f
8: neg.w d2
 bmi.s 9f
 neg.w d1
7: move.w {cross},d0
 subi.w #{centre},d0
 move.w d0,-(sp)
 move.w d2,-(sp)
 move.w d1,-(sp)
9:
"""
            return result
        offset=vectors-(0x3dc402+4)
        assert 0<offset<32766
        self.asm(f"""
snapshot:
 cmpi.w #6,0xffff2606
 bne.w backToWorld
 movem.l d0-d1,-(sp)
 moveq #0,d0
 tst.w 0xffff0800
 bne.w secondary
{capture(gates[0])}
 bra.w remember
secondary:
{capture(gates[1])}
remember:
 move.w d0,0xffff0f96
 movem.l (sp)+,d0-d1
backToWorld:
 jmp 0x3a8c14
resume:
 jmp 0x3db8d8
testGate:
 moveq #0,d2
 btst d0,(a0,d1.w)
 sne d2
 movea.l d2,a5
 movea.l sp,a4
 move.w 0xffff0f96,d4
 beq.w scan
 tst.w 0xffff0800
 bne.w mission
{emit(gates[0])}
 bra.w scan
mission:
{emit(gates[1])}
scan:
 cmpa.l sp,a4
 bne.s active
 move.l a5,d0
 beq.s quiet
 suba.l a4,a4
 jmp 0x3dcdae
quiet: rts
active:
 move.l a4,-(sp)
 lea 4(sp),a4
 jsr 0x3dcdae
 movea.l (sp),sp
 rts
allow:
 move.l a4,d1
 beq.w light
 movem.l d0/d3-d7/a1,-(sp)
 move.l a4,a1
 moveq #0,d7
 move.b -2(a0),d7
 move.w #512,d6
 sub.w 0xffff0f38,d6
loopDoor:
 move.w (a1)+,d0
 move.w (a1)+,d1
 move.w (a1)+,d2
 move.w {offset}(a0),d3
 move.w {offset+2}(a0),d4
 move.w d0,d5
 bpl.s 1f
 neg.w d5
1: cmpi.w #1,d5
 beq.s 2f
 exg d3,d4
2: tst.w d0
 bpl.s 3f
 neg.w d3
3: tst.w d3
 ble.s miss
 | Reaches the face before the roof plane?
 move.w d1,d5
 mulu.w d7,d5
 move.w d6,d0
 muls.w d3,d0
 cmp.l d5,d0
 ble.s miss
 | Check half-width. No division at grazing incidence.
 muls.w d3,d2
 muls.w d4,d1
 add.l d1,d2
 bpl.s 4f
 neg.l d2
4: ext.l d3
 lsl.l #7,d3
 cmp.l d3,d2
 blo.s hit
miss:
 cmpa.l -4(a4),a1
 blo.s loopDoor
 move.l a5,d0
 bra.s resolve
hit:
 move.l a5,d0
 eori.b #255,d0
resolve:
 tst.b d0
 movem.l (sp)+,d0/d3-d7/a1
 beq.s black
light:
 or.b d3,(a2,d0.w)
black:
 rts
""")
        # Use existing pre-movement camera coordinates from $1AA200.
        # Repurpose only the two temporary cell bytes for aperture flags.
        self.link(0x3b7c,'snapshot')
        self.link(0x3dcd20,'resume')
        self.word(0x3dcd70,0x0f20)
        self.word(0x3dcd80,0x0f22)
        self.link(0x3dcda6,'testGate')
        self.word(0x3dced8,0x6100)
        self.word(0x3dceda,self.symbols['allow']-0x3dceda)

    def stats(self):
        # Reactivate the complete shared overlay left in place by t29.
        assert struct.unpack_from('>6H',self.src,0x3db150)==(0x564,0x564,0x566,0x568,0x566,0x56a)
        for p,dst in [(0xf60a,0x3db0e0),(0xfaa2,0x3db10e)]:
            struct.pack_into('>HI',self.r,p,0x4ef9,dst)
        # Only the three valid gauges reach this call; use two spaces on all.
        assert self.src[0x3bfbc2:0x3bfbc8].hex()=='4eb9003db788'
        struct.pack_into('>I',self.r,0x3bfbc4,0x3db798)
        self.asm("""
.equ phase32,0xffff0f98
clearPhase32:
 clr.w phase32
 clr.w 0xffff29ac
 jmp 0x1f88
spend32:
 clr.w phase32
 clr.w 0xffff2a34
 rts
| Profile 2 Summer, 3 Allen, 4 Jaxxon. Carter keeps the native tick.
| Droids have no PSI action. Preserve native handling of unused values.
regen32:
 move.w 0xffff2a38,d0
 subq.w #2,d0
 cmpi.w #2,d0
 bhi.s native32
 cmpi.w #32,0xffff2a34
 bhs.s full32
 cmpi.w #1,d0
 beq.s r25
 moveq #20,d0
 bra.s add32
r25:
 moveq #25,d0
add32:
 add.w phase32,d0
 cmpi.w #2048,d0
 blo.s store32
 subi.w #2048,d0
 move.w d0,phase32
 jmp 0x32ec
full32:
 moveq #0,d0
store32:
 move.w d0,phase32
 rts
native32:
 move.w 0xffff29ac,d0
 jmp 0x32e6
| Wake credit floor(counter * rating / 8192), cap +31 after scaling.
| Rejoin t30 for the original Energy and clock paths.
sleep32:
 move.w 0xffff20e4,d0
 move.w 0xffff2a38,d1
 subq.w #2,d1
 cmpi.w #2,d1
 bhi.s max32
 cmpi.w #1,d1
 beq.s sleep25
 moveq #20,d1
 bra.s scaleSleep32
sleep25:
 moveq #25,d1
scaleSleep32:
 mulu.w d0,d1
 lsr.l #8,d1
 lsr.l #1,d1
 jmp 0x3db7ee
max32:
 move.w d0,d1
 lsr.w #4,d1
 jmp 0x3db7ee
""")
        self.link(0x1f82,'clearPhase32')
        self.link(0x1aaa1a,'spend32')
        self.link(0x1aaa08,'regen32')
        self.link(0x3db7e4,'sleep32')

    def height(self):
        self.asm("""
| Query the same open-air bitmap as the star field, using player XZ,
| independent of yaw, pitch and whether any stars remain on screen.
| Preserves registers; NE = outdoors.
yard32:
 cmpi.w #6,0xffff2606
 bne.s no32
 tst.w 0xffff026c
 bne.s no32
 movem.l d0-d1/a1,-(sp)
 moveq #49,d0
 sub.b 12(a0),d0
 blo.s invalid32
 mulu.w #80,d0
 moveq #0,d1
 move.b 8(a0),d1
 cmpi.w #80,d1
 bhs.s invalid32
 add.w d1,d0
 lea 0x3dbd1a,a1
 tst.w 0xffff0800
 beq.s 1f
 lea 500(a1),a1
1: move.w d0,d1
 lsr.w #3,d0
 btst d1,(a1,d0.w)
 movem.l (sp)+,d0-d1/a1
 rts
invalid32:
 movem.l (sp)+,d0-d1/a1
no32:
 cmp.w d0,d0
 rts
body32:
 move.w #512,d2
 sub.w 46(a0),d2
 cmp.w d2,d0
 blt.s free32
 bsr.s yard32
 bne.s free32
 jmp 0x3bd2a8
free32:
 jmp 0x3bd2b0
eyes32:
 cmpi.w #511,d0
 ble.s eyesFree32
 bsr.w yard32
 bne.s eyesFree32
 move.w #511,d0
eyesFree32:
 jmp 0x3bd3d6
""")
        self.link(0x3bd29c,'body32')
        self.link(0x3bd3cc,'eyes32')

    def install(self,logo=False):
        self.card()
        self.gates()
        self.stats()
        self.height()
        self.r[0x1f98ce:0x1f98d3]=b'38t32'
        if logo:self.code(0x6bc,0x6c2,'jmp 0x3bca00')
        self.word(398,sum(t for t, in struct.iter_unpack('>H',self.r[512:]))&65535)
        assert self.r[self.pc:END]==fill(self.pc,END)
        assert self.r[0x200000:0x220000]==self.src[0x200000:0x220000]

def build(src,dst,logo=False):
    p=Patch(Path(src).read_bytes())
    p.install(logo)
    print(hex(p.pc),END-p.pc,p.r[398:400].hex(),hashlib.sha256(p.r).hexdigest())
    Path(dst).write_bytes(p.r)
    return p
if __name__=='__main__':build(*sys.argv[1:3],logo='--logo' in sys.argv)

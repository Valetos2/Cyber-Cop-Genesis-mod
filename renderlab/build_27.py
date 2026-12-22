"""Incremental Genesis 38t27. Only the user's matching 38t26 cartridge is needed."""
import hashlib
from pathlib import Path
import struct
import sys
from build_26 import Update as Earlier
from build_19 import AREAS, catalog, decode
from build_10 import END, compact, fill

BASE='45917243a1cc80f1d55f774b401eaf002cdd0611986fd201e93a6c966a7c2b28'
START=0x3c25a0

def raw26(src,p):
    return src[p:p+100] if p>=0xaeee4 else decode(src,p)[0]

class Update(Earlier):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t27'

    def sprites27(self):
        # Include the transparent sample at length, including length 120.
        # The old 120-byte cache had no extra byte for its largest stream.
        # Use the old dictionary, the old streams and the 38t19 direct area.
        # Keep lookup tables, split-actor layout, stack offsets and pixel loops.
        tabs=catalog(self.src)
        data={p:raw26(self.src,p)+b'\0' for _,ptrs in tabs for p in ptrs}
        assert sum(len(data[p])-1 for _,ptrs in tabs for p in ptrs)==475520
        slots=[list(s) for s in (*AREAS,(0x3a8e88,0x3b9b98))]
        assert min(p for p in data if p>=0x200000)==slots[-1][0]
        assert max(p+100 for p in data if p<START and p<0x3b9b98)==slots[-1][1]
        loc={}
        for chunk,lookup in compact(data.values()):
            if chunk is None:
                for s,(parent,shift) in lookup.items():loc[s]=loc[parent]+shift
                continue
            for slot in slots:
                if slot[0]+len(chunk)<=slot[1]:
                    at=slot[0]
                    self.r[at:at+len(chunk)]=chunk
                    slot[0]+=len(chunk)
                    break
            else:
                at=self.add(chunk)
            loc.update((s,at+off) for s,off in lookup.items())
        for table,ptrs in tabs:
            for j,p in enumerate(ptrs):
                col=data[p]
                q=loc[col]
                assert bytes(self.r[q:q+len(col)])==col
                struct.pack_into('>I',self.r,table+4*j,q)
        for pc,old,load in [(0xe898,0x1e3270,'movea.l (a1,d0.w),a1'),
                            (0xe918,0x1e3284,'movea.l (a5,d1.w),a2'),
                            (0xe974,0x1e3270,'movea.l (a1,d0.w),a1')]:
            assert self.src[pc:pc+6]==struct.pack('>HI',0x4eb9,old)
            self.code(pc,pc+6,load)

        # Undo the 38t24 expectation of one opaque row beyond the capsule.
        # Distinct table, shared by the three 100-high animation frames.
        assert self.src[0x3bfa8a:0x3bfa8e]==struct.pack('>I',0x3bf4fa)
        correction=self.add(bytes([0]+[int(25600%h==0) for h in range(1,241)]))
        for i in (54,55,56):
            assert all(len(raw26(self.src,k))==100 for k in tabs[i][1])
            struct.pack_into('>I',self.r,0x3bf4fa+4*i,correction)

    def feet27(self):
        # Actor $8006 only. Apply once to the common projected centre,
        # after the 38t24 margin compensation, before both halves are drawn.
        assert self.src[0x3bfab4:0x3bfaba].hex()=='9a4131450010'
        self.asm("""
feet27:
 sub.w d1,d5
 cmpi.w #0x8006,2(a0)
 bne.s 1f
 subq.w #2,d5
1: move.w d5,16(a0)
 jmp 0x3bfaba
""")
        self.link(0x3bfab4,'feet27')


    def doors27(self):
        # The sheet lies on the centre plane. An eye inside the lateral
        # opening sees both reveals end in that plane. Outside, the nearer
        # solid jamb must win. The centre of a jamb is another half cell
        # beyond the corresponding endpoint. Keep a two-unit rounding guard.
        # Keep the second endpoint itself in D7, the queue range classes,
        # the two projected heights, and the opening/closing state intact.
        self.asm("""
order27:
 move.w #15,2(a1)
 move.w d7,(a1)
 cmp.w 0xffff0f0c,d7
 bge.w finish27
 movem.l d0-d3,-(sp)
 move.w 14(a1),d1
 move.w d7,d2
 tst.w 0xffff244a
 beq.s alongX27
 move.w 12(a0),d0
 sub.w 0xffff2626,d0
 bra.s lateral27
alongX27:
 move.w 8(a0),d0
 sub.w 0xffff2622,d0
lateral27:
 tst.w d0
 blt.s high27
 cmpi.w #256,d0
 bgt.s low27
 move.w d2,d0
 sub.w d1,d0
 bpl.s inside27
 neg.w d0
 exg d1,d2
inside27:
 lsr.w #1,d0
 sub.w d0,d1
 subq.w #2,d1
 bgt.s range27
 moveq #1,d1
 bra.s range27
high27:
 exg d1,d2
low27:
 move.w d1,d0
 sub.w d2,d0
 blt.s restore27
 lsr.w #1,d0
 add.w d0,d1
 addq.w #2,d1
range27:
 cmpi.w #0x1000,d7
 bge.s far27
 cmpi.w #0x1000,d1
 blt.s save27
 move.w #0xfff,d1
 bra.s save27
far27:
 cmpi.w #0x1000,d1
 bge.s upper27
 move.w #0x1000,d1
upper27:
 cmp.w 0xffff0f0c,d1
 blt.s save27
 move.w 0xffff0f0c,d1
 subq.w #1,d1
save27:
 move.w d1,(a1)
restore27:
 movem.l (sp)+,d0-d3
finish27:
 jmp 0xceda
""")
        self.link(0xced0,'order27')

    def pools27(self):
        # Entries indexed by projected half-width and normalized Y.
        # Keep a softly rounded outline while converging towards the far
        # edge. Undo the near-radius exaggeration of the original ellipse
        # on its far half. Each entry stores width and a centre correction.
        import math
        profiles=bytearray()
        for radius in range(41,86):
            w=min(1.,(radius-40)/30)
            w=w*w*(3-2*w)
            for i in range(-128,128):
                y=i/128
                u=y*(1+w*(2*radius)/(256-radius)) if i>0 else y
                if u>=1:
                    profiles+=bytes((255,0))
                    continue
                oval=math.sqrt(max(0,1-u*u))
                trap=(1-u**6)**0.31*(0.89-0.25*u)
                width=round(radius*((1-w)*oval+w*trap))
                shift=round(-radius*u*w)
                profiles+=bytes((width,shift&255))
        start=self.add(profiles)
        self.asm(f"""
pools27:
 cmpi.w #4,(a0)
 bne.s ellipse27
 move.w 8(a0),d0
 subi.w #41,d0
 cmpi.w #44,d0
 bhi.s ellipse27
 move.w 6(a0),d6
 beq.s ellipse27
 cmpi.w #512,d6
 bhi.s ellipse27
 bra.s close27
ellipse27:
 jmp 0x1f1cf0
close27:
 movem.l d0-d7/a1-a3,-(sp)
 lsl.w #8,d0
 add.w d0,d0
 lea {start+256},a2
 adda.w d0,a2
 move.w 4(a0),d7
 move.w d7,d5
 add.w d6,d5
 cmpi.w #127,d5
 ble.s 1f
 moveq #127,d5
1: sub.w d6,d7
 bpl.s 2f
 moveq #0,d7
2: cmp.w d5,d7
 bgt.s poolDone27
 move.l #32767,d0
 divu.w d6,d0
 movea.w d0,a1
 move.w d7,d6
 sub.w 4(a0),d6
 muls.w d0,d6
 move.w 2(a0),d0
 subi.w #96,d0
 movea.w d0,a3
poolRow27:
 move.w d6,d3
 asr.w #8,d3
 add.w d3,d3
 moveq #0,d4
 move.b (a2,d3.w),d4
 bmi.s poolDone27
 move.b 1(a2,d3.w),d0
 ext.w d0
 move.w a3,d2
 muls.w d2,d0
 addi.l #128,d0
 asr.l #8,d0
 add.w 2(a0),d0
 move.w d0,d2
 sub.w d4,d0
 add.w d4,d2
 move.w d7,d1
 jsr 0xe074
 add.w a1,d6
 addq.w #1,d7
 cmp.w d5,d7
 ble.s poolRow27
poolDone27:
 movem.l (sp)+,d0-d7/a1-a3
 rts
""")
        self.link(0xd4a0,'pools27')


    def install(self,logo=False):
        self.sprites27()
        self.feet27()
        self.doors27()
        self.pools27()
        if logo:self.code(0x6bc,0x6c2,'jmp 0x3bca00')

def build(src,dst,logo=False):
    a=Update(Path(src).read_bytes())
    a.install(logo)
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==a.src[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a
if __name__=='__main__':build(*sys.argv[1:3],logo="--logo" in sys.argv)

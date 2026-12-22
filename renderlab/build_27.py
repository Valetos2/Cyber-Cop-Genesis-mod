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
        # $3BFABE is the join including very near frames too large for
        # the margin table. RAM Y increases upwards. Preserve airborne Y.
        assert self.src[0x3bfabe:0x3bfac4].hex()=='4ef9003bc990'
        self.asm("""
feet27:
 cmpi.w #0x8006,2(a0)
 bne.s 1f
 cmpi.w #128,d7
 blt.s 1f
 cmp.w 0xffff0f0c,d7
 bge.s 1f
 move.w d1,-(sp)
 move.w 10(a0),d1
 subq.w #1,d1
 cmp.w 46(a0),d1
 bgt.s 2f
 subq.w #2,16(a0)
2: move.w (sp)+,d1
1: jmp 0x3bc990
""")
        self.link(0x3bfabe,'feet27')

    def doors27(self):
        # At $D320 visible wall records have xmin<=191, xmax>=0.
        # Apply the two remaining $3E68 clamps now and pack screen X in
        # two unsigned bytes. Use the other word for the map X/Z tag.
        # Preserve the original Z sort and occlusion pass, then touch
        # only misplaced jambs when preparing the painter's pass.
        self.code(0x3e68,0x3e7e,"""
 moveq #0,d0
 move.b 42(a1),d0
 moveq #0,d1
 move.b 43(a1),d1
""")
        self.asm("""
wallTag27:
 cmpi.w #191,42(a1)
 ble.s 1f
 move.b #191,43(a1)
1: move.b 41(a1),42(a1)
 tst.w 40(a1)
 bpl.s 2f
 clr.b 42(a1)
2: move.b 0xffff2276,40(a1)
 move.b 0xffff2278,41(a1)
 move.w d7,(a1)
 move.w #1,2(a1)
 jmp 0xcf4a
doorTag27:
 move.w #15,2(a1)
 move.w d7,(a1)
 movem.l d0-d3,-(sp)
 move.b 8(a0),d1
 lsl.w #8,d1
 move.b 12(a0),d1
 tst.w 0xffff244a
 beq.s axisX27
 move.l d1,d2
 subq.w #2,d2
 move.w 12(a0),d0
 sub.w 0xffff2626,d0
 bra.s state27
axisX27:
 move.l d1,d2
 subi.w #0x200,d2
 move.w 8(a0),d0
 sub.w 0xffff2622,d0
state27:
 moveq #-1,d3
 tst.w d0
 blt.s high27
 cmpi.w #256,d0
 ble.s store27
 exg d1,d2
high27:
 exg d1,d3
store27:
 move.w d1,32(a1)
 move.w d2,36(a1)
 move.w d3,40(a1)
 movem.l (sp)+,d0-d3
 jmp 0xceda
jambs27:
 movem.l d0-d4/a0-a6,-(sp)
 lea 0xffff4fd8,a5
 movea.l 0xffff4fd4,a6
 movea.l a5,a0
next27:
 cmpa.l a6,a0
 bhs.w done27
 movea.l (a0)+,a1
 cmpi.w #15,2(a1)
 bne.s next27
 cmpa.l #0xffff5728,a1
 blo.s next27
 cmpa.l #0xffff6bc8,a1
 bhs.s next27
 move.w 32(a1),d1
 move.w 36(a1),d2
 move.w 40(a1),d3
 bmi.s after27
| A solid on the viewer's side covers the sheet. If it was drawn
| too early, move just that pointer to immediately after the door.
| Jamb centre is at most 1.5 cells from the sort endpoint.
| Allow twice that plus rounding, including previously moved jambs.
 move.w (a1),d4
 addi.w #800,d4
 lea -4(a0),a2
before27:
 cmpa.l a5,a2
 bls.s after27
 movea.l -(a2),a3
 cmp.w (a3),d4
 blt.s after27
 cmpi.l #0xe3b4,4(a3)
 bne.s before27
 cmp.w 40(a3),d3
 bne.s before27
 lea -4(a0),a4
left27:
 move.l 4(a2),(a2)+
 cmpa.l a4,a2
 blo.s left27
 move.l a3,(a2)
 subq.l #4,a0
after27:
| Far reveals behind the closed portion of the sheet belong before it.
| Preserve the order of all other entries, including unrelated actors.
 move.w (a1),d4
 subi.w #800,d4
 movea.l a0,a2
find27:
 cmpa.l a6,a2
 bhs.w next27
 movea.l (a2)+,a3
 cmp.w (a3),d4
 bgt.w next27
 cmpi.l #0xe3b4,4(a3)
 bne.s find27
 move.w 40(a3),d0
 cmp.w d1,d0
 beq.s found27
 cmp.w d2,d0
 bne.s find27
found27:
 lea -4(a2),a4
right27:
 move.l -4(a4),(a4)
 subq.l #4,a4
 cmpa.l a0,a4
 bhs.s right27
 move.l a3,(a4)
 addq.l #4,a0
 bra.s find27
done27:
 movem.l (sp)+,d0-d4/a0-a6
 jmp 0x1f1542
""")
        self.link(0xcf40,'wallTag27')
        self.link(0xced0,'doorTag27')
        self.link(0x4584,'jambs27')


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


    def profiles27(self):
        # The ST/Amiga dossier prints a personal rating. This is separate
        # from live charge and from the 16 bytes at each MD profile pointer.
        # Recover 4x5 shapes from the private Genesis SKILLS panel.
        def glyph(tile,line):
            p=0x4d068+(tile-40)*32+line*4
            return self.src[p:p+4].hex()
        def letter(row,col,line):
            off=0x51428+128*row+52+2*(col//2)
            tile=struct.unpack_from('>H',self.src,off)[0]
            x=4*(col%2)
            return glyph(tile,line)[x:x+4]
        def num(ch,line):
            if ch=='N':return letter(3,5,line)
            if ch=='A':return letter(3,2,line)
            return glyph(0x123+int(ch),line)[2:6]
        def pack(rows):
            return b''.join(bytes.fromhex(r[i:i+8]) for i in range(0,len(rows[0]),8) for r in rows)
        # COMPUTERS, WEAPONS, MEDICAL
        coords=[(4,3),(4,8),(7,3),(4,1),(3,5),(7,3),(4,0),(4,8)]
        glyphs=pack([''.join(letter(row,col,line) for row,col in coords) for line in range(8)])
        values=('NA','20','25','32')
        for v in values:
            glyphs+=pack([glyph(0x61,line)[:5]+num(v[0],line)+
                          glyph(0x61,line)[:1]+num(v[1],line)+glyph(0x61,line)[:2]
                          for line in range(8)])
        # Continue the original side rules, and finish the bottom
        # border without blanking any of the console details below.
        line=0x51428+8*128+52
        self.word(line-2,0x6a)
        self.word(line+22,0x6e)
        for j in range(13):
            k=line+126+j*2
            tile=struct.unpack_from('>H',self.src,k)[0]
            top=glyph(0xcf if j==0 else 0xd0 if j==12 else 0x61,0)
            glyphs+=pack([top]+[glyph(tile,y) for y in range(1,8)])
            self.word(k,0x56c+j)
        assert len(glyphs)==800
        # Portrait table starts at $4ec0 in VRAM. Largest ends at $aac0.
        assert max(0x4ec0+struct.unpack_from('>H',self.src,p)[0] for p in
                   struct.unpack_from('>6I',self.src,0xf84c))==0xaac0
        start=self.add(glyphs)
        line=0x51428+8*128+52
        assert struct.unpack_from('>4H',self.src,line)==(0x61,)*4
        struct.pack_into('>4H',self.r,line,0x560,0x561,0x562,0x563)
        # $FB1A reuses the same base plane for shopping. Keep it pristine.
        # Apply the two modified rows only during $F5C4 profile setup.
        overlay=self.add(bytes(self.r[0x51828:0x51928]))
        self.r[0x51828:0x51928]=self.src[0x51828:0x51928]
        # This table follows the Genesis order of portraits.
        self.asm(f"""
font27:
 jsr 0x2580
 lea {start},a0
 move.w #800,d0
 move.w #0xac00,d1
 jsr 0x2580
 lea {overlay},a0
 move.w #256,d0
 move.w #0xe400,d1
 jsr 0x2580
 jmp 0xf610
skills27:
 lea 0xfaf4,a1
 jsr 0xfad8
 movem.l d0-d2/a0-a1,-(sp)
 move.w 0xffff2a38,d1
 cmpi.w #5,d1
 bhi.s end27
 add.w d1,d1
 lea names27(pc),a0
 move.w (a0,d1.w),d0
 move.w #0xe444,d2
 move.w d0,-(sp)
 jsr 0x35fe
 move.w (sp)+,d0
 addq.w #1,d0
 move.w #0xe446,d2
 jsr 0x35fe
end27:
 movem.l (sp)+,d0-d2/a0-a1
 rts
names27:
 .word 0x564,0x564,0x566,0x568,0x566,0x56a
""")
        self.link(0xf60a,'font27')
        self.link(0xfaa2,'skills27')

    def name27(self):
        p=0x103f3+22*12
        assert self.src[p:p+12]==b' narcotics \xff'
        self.r[p:p+11]=b'pills'.center(11)


    def install(self,logo=False):
        self.sprites27()
        self.feet27()
        self.doors27()
        self.pools27()
        self.profiles27()
        self.name27()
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

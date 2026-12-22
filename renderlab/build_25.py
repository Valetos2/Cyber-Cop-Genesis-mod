"""Genesis 38t25. Incremental build from the standard 38t24 cartridge."""
from pathlib import Path
import struct
import hashlib
import sys
from build_24 import Update as Earlier
from build_10 import END,fill

START=0x3bfac4
BASE='f28a228dad6cb01fb6efabb58ec7cb0f9f6c8e271f7265df5f3087cda45b9a2a'

class Update(Earlier):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t25'

    def screens25(self):
        # Extend the startup clear of $0F3A/B to include $0F3C/D.
        self.code(0x1e3498,0x1e349e,'clr.l 0xffff0f3a')
        self.asm("""
.equ request25,0xffff0f3d
screen25:
| D0 is the selected undamaged Screen (25..27). Search for an
| intact Scanman via the same selector as an automatic panel choice.
 move.w d0,-(sp)
 moveq #28,d0
 jsr 0x8f4a
 tst.w d0
 bpl.s absent25
 move.w (sp),d0
 move.b d0,request25
| Use Scanman. Its own entry picks the requested Screen before
| finalising the pad focus and the mouse hit table.
 jsr 0x72ac
 clr.b request25
 move.w (sp)+,d0
 cmpi.l #0x87c8,0xffff26b8
 bne.s stop25
 cmp.w 0xffff21ba,d0
 bne.s stop25
| Dispatch the screen in the now-open panel. No second call to
| $8F4A here: it would move focus back to the world HUD at $56A8.
 jmp 0x72ac
absent25:
 addq.l #2,sp
stop25:
 rts

pick25:
 moveq #0,d0
 move.b request25,d0
 cmpi.b #25,d0
 blo.s first25
 cmpi.b #27,d0
 bls.s go25
first25:
 moveq #25,d0
go25:
 jsr 0x8f4a
 tst.w d0
 rts
""")
        self.link(0x3bc126,'screen25')
        self.code(0x1f3082,0x1f308c,'jsr '+hex(self.symbols['pick25']))

    def names25(self):
        # Title text is already trimmed and positioned by $F9414..$F9468.
        # The 14 cells $E91E..$E938 include room for a three-digit gun
        # reading or one dose count without shifting a single label tile.
        for item,expected in [(i,'gun '+str(i+1)) for i in range(5)]+[(18,'drink'),(20,'medi kit')]:
            p=0x103f3+item*12
            label=self.src[p:p+11].decode().strip()
            assert label==expected
            start=0xe900+((46-len(label))&~1)
            assert start+2*(len(label)+(3 if item<5 else 1))<=0xe938
        self.asm("""
.equ cached25,0xffff0f3c
.equ timer25,0xffff013a
reading25:
 move.w 0xffff21ba,d0
 andi.w #63,d0
 cmpi.w #4,d0
 bls.s gun25
 cmpi.w #18,d0
 beq.s drink25
 cmpi.w #20,d0
 bne.s none25
 move.w 0xffff272c,d0
 bra.s dose25
drink25:
 move.w 0xffff272e,d0
dose25:
 cmpi.w #3,d0
 bhi.s none25
 rts
gun25:
 move.w 0xffff2a2e,d0
 cmpi.w #127,d0
 bls.s valid25
none25:
 moveq #-1,d0
valid25:
 rts

| Expiration is unchanged. Refresh a visible number if, for example,
| a shot was fired during the original 100-tick name interval.
watch25:
 move.w timer25,d0
 beq.s done25
 move.w 0xffff2798,d1
 sub.w d0,d1
 bpl.s expired25
 bsr.s reading25
 cmp.b cached25,d0
 beq.s done25
 jmp 0xf940e
expired25:
 jmp 0xf93f4
done25:
 jmp 0xf9484
fresh25:
 clr.b 0xffff0138
 clr.w timer25
 jmp 0xf940e

name25:
 bsr.w reading25
 move.b d0,cached25
 bmi.s plain25
| Copy the trimmed string to a stack buffer. Use the existing glyphs
| and existing per-letter VRAM allocation, including its reserved gap.
 lea -12(sp),sp
 movea.l sp,a0
1: move.b (a5)+,(a0)+
 dbra d7,1b
 move.b #32,(a0)+
 andi.l #255,d0
 cmpi.w #100,d0
 blo.s under25
 move.b #49,(a0)+
 subi.w #100,d0
 bra.s tens25
under25:
 cmpi.w #10,d0
 blo.s units25
tens25:
 divu.w #10,d0
 addi.b #48,d0
 move.b d0,(a0)+
 swap d0
units25:
 addi.b #48,d0
 move.b d0,(a0)
 movea.l sp,a5
 move.l a0,d7
 sub.l a5,d7
 jsr 0xf948a
 lea 12(sp),sp
 bra.s time25
plain25:
 jsr 0xf948a
time25:
 tst.w timer25
 bne.w done25
 jmp 0xf946e
""")
        self.link(0xf93de,'watch25')
        self.link(0xf9406,'fresh25')
        self.link(0xf9468,'name25')

    def install(self,logo=False):
        self.screens25()
        self.names25()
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

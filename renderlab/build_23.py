"""38t23 incremental update from a private 38t22."""
import sys,struct,hashlib
from pathlib import Path
from build_lab import assemble,jump
from build_14 import Patch
from build_10 import fill,END

START=0x3bbfe2
class Update(Patch):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()=='ec95b09139a27b824f51fde6264e3e6a82b06db52406d68c46b37d69a9c19a67'
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t23'

    def code(self,at,end,source):
        data,_=assemble(at,source+'\n')
        n=end-at-len(data)
        assert not n%2 and n>=0,(hex(at),n)
        self.r[at:end]=data+bytes.fromhex('4e71')*(n//2)

    def lift(self):
        # Recombine native lit/unlit segments. Both displays have independent palettes.
        def glyph(table):
            def cell(i):
                p=struct.unpack_from('>I',self.src,table+4*i)[0]
                return self.src[p:p+64]
            six,blank=cell(6),cell(10)
            return self.add(six[:32]+b''.join(six[j:j+2]+blank[j+2:j+4] for j in range(32,48,4))+blank[48:])
        regular,highlight=glyph(0x8bb0),glyph(0x8be4)
        self.asm(f"""
suffix23:
 moveq #10,d2
 cmpi.w #10,d0
 bhs.s blank23
 lea {regular},a3
 cmpa.l #0x8be4,a1
 bne.s 1f
 lea {highlight},a3
1: jmp 0x9a66
blank23:
 jmp 0x9a5a
target23:
 bsr.s suffix23
 lea 0xffff8934,a2
 jmp 0x8ef6
display23:
 bsr.s suffix23
 moveq #11,d2
 jmp 0x9a5a
""")
        self.link(0x8ba0,'display23')
        self.link(0x8ef0,'target23')
        self.link(0x8f18,'display23')

    def psi(self):
        self.r[0x1f9635]=0x1f9658-0x1f9636
        self.r[0x1f973c]=4
        # The Eye handler at 6AC2 already enters 763C and triggers the native
        # Eye flash. Only panic needs an additional Stun palette invocation.
        sfx,channel=struct.unpack_from('>HH',self.src,0xf9cf2+4*13)
        assert (sfx,channel)==(42,1)
        self.asm(f"""
open23:
 st 0xffff0890
 moveq #{sfx},d0
 jmp 0x1f97c0
panic23:
 st 0xffff26fb
 move.w #0x600,d1
 jsr 0x724e
 jmp 0x6ab8
""")
        self.link(0x1f974c,'open23')
        self.link(0x6ab2,'panic23')

    def items(self):
        # Intercept native Use only. Drop, pickup and terminal actions stay separate.
        self.asm("""
.equ selected,0xffff2740
.equ inv,0xffff2f50
.equ view,0xffff26b8
.equ pending,0xffff0f3a
use23:
 tst.b 0xffff2715
 bne.w old23
 jsr 0x71f2
 bmi.w done23
 moveq #0,d0
 move.b d1,d0
 andi.w #63,d0
 cmpi.l #0x2106,view
 bne.w panel23
 tst.b 0xffff26e2
 bne.w panel23
 btst #6,d1
 bne.w native23
 cmpi.w #19,d0
 beq.w refill23
 cmpi.w #21,d0
 beq.w chem23
 cmpi.w #6,d0
 beq.w wire23
 cmpi.w #25,d0
 blo.w native23
 cmpi.w #27,d0
 bhi.w native23
 move.w d0,-(sp)
 moveq #28,d0
 bsr.w find23
 bmi.s no_scan23
 jsr 0x8720
 move.w (sp)+,d7
 cmpi.l #0x87c8,view
 bne.w done23
 move.w d7,d0
 jsr 0x8f4a
| Recheck selection after opening Scanman.
 move.w selected,d0
 lea inv,a0
 move.b (a0,d0.w),d0
 andi.w #63,d0
 cmpi.w #25,d0
 blo.w done23
 cmpi.w #27,d0
 bhi.w done23
 move.w d0,d7
 lsl.w #2,d0
 lea 0x734e,a0
 movea.l (a0,d0.w),a0
 jmp (a0)
no_scan23:
 addq.l #2,sp
 rts
refill23:
 tst.w 0xffff272e
 bne.w done23
 moveq #18,d0
 bra.s owner23
chem23:
 tst.w 0xffff272c
 bne.w done23
 moveq #20,d0
owner23:
 bsr.s find23
 bmi.w done23
 move.w d7,d0
 lsl.w #2,d0
 lea 0x734e,a0
 movea.l (a0,d0.w),a0
 jmp (a0)
wire23:
 tst.w 0xffff2a26
 beq.w done23
 move.w 0xffff2a2e,d0
 cmp.w 0xffff2a30,d0
 bhs.w done23
 moveq #0,d0
1: bsr.s find23
 bpl.s gun23
 addq.w #1,d0
 cmpi.w #5,d0
 blo.s 1b
 rts
gun23:
 lsl.w #2,d0
 lea 0x734e,a0
 movea.l (a0,d0.w),a0
 jmp (a0)
find23:
 lea inv,a0
 moveq #51,d2
1: cmp.b (a0)+,d0
 beq.s 2f
 dbra d2,1b
 moveq #-1,d7
 rts
2: move.w d0,d7
 rts
panel23:
 cmpi.w #5,d0
 beq.s done23
 cmpi.w #9,d0
 beq.s done23
 cmpi.w #10,d0
 beq.s done23
native23:
 cmpi.w #24,d0
 bne.s old23
 tst.b 0xffff26f3
 beq.s old23
 tst.w 0xffff26f5
 beq.s done23
old23:
 jmp 0xf8bba
done23:
 rts

| Native 5402 chose either a B transition or the direction handler.
| A new direction on a B edge at Use gets a turn in the same tick.
action23:
 movea.l 0xffff202a,a1
 cmpi.w #7,2(a1)
 bne.s dispatch23
 move.w 0xffff0006,d0
 not.w d0
 or.w d7,d0
 andi.w #15,d0
 cmpi.w #15,d0
 beq.s dispatch23
 move.w d7,-(sp)
 bsr.s dispatch23
 move.w (sp)+,d7
 jmp 0x5406
dispatch23:
 jmp 0x5450

return23:
 cmpi.l #0x8680,view
 bne.s 1f
 st pending
1: jsr 0x184ec4
 jmp 0x1f39b4
consume23:
 tst.b pending
 beq.s 1f
 ori.w #16,d0
 ori.w #16,0xffff0006
 btst #4,0xffff0141
 beq.s 1f
 sf pending
1: move.w d0,0xffff0004
 jmp 0xf92d6
""")
        self.link(0x72ac,'use23')
        self.link(0x544a,'action23')
        self.link(0x1f39ae,'return23')
        self.link(0xf92d0,'consume23')

    def settings(self):
        # The existing list already walks forward through both pages. Reverse
        # underflow subtracted eight positions (the former page jump).
        self.word(0x1f1f72,1)
        self.word(0x185c50,0x7000)
        self.word(0x185c6e,0x7019)
        self.asm("""
front23:
 cmpi.w #4,d1
 beq.s list23
 cmpi.w #6,d1
 beq.s list23
 cmpi.w #7,d1
 bne.s accept23
list23:
 andi.w #12,d4
 beq.s idle23
 cmpi.w #6,d1
 bne.s accept23
 btst #3,d4
 sne d0
 andi.w #1,d0
 move.b d0,0xffff0f10
 jmp 0x185cfc
accept23:
 tst.w d1
 bne.w not_music23
 jmp 0x185be2
not_music23: jmp 0x185bfc
idle23: jmp 0x185b68
pad23:
 cmpi.w #3,d0
 beq.s list2
 cmpi.w #12,d0
 beq.s list2
 cmpi.w #13,d0
 bne.s accept2
list2:
 andi.w #12,d4
 beq.s idle2
accept2:
 jmp 0x2d82c4
idle2:
 jmp 0xf713c
mode23:
 cmpi.w #12,d0
 bne.s reach23
 btst #2,d4
 seq d0
 andi.w #1,d0
 move.b d0,0xffff0f10
 andi.w #-2,0xffff0f00
 or.w d0,0xffff0f00
 rts
reach23: jmp 0x1ab0b0
mouse23:
 moveq #4,d4
 btst #1,0xffff01af
 bne.s 1f
 moveq #8,d4
1: jmp 0x3a8ab0
stripe23:
 jsr 0x1ab2ba
 btst #2,d4
 bne.s lower23
 bra.s higher23
mstripe23:
 jsr 0x1ab2ba
 btst #1,d4
 bne.s lower23
higher23:
 cmpi.w #3,d0
 bhs.s finish23
 addq.w #1,d0
 bra.s finish23
lower23:
 tst.w d0
 beq.s finish23
 subq.w #1,d0
finish23:
 jmp 0x1ab31e

title23:
 movem.l d0-d7/a0-a6,-(sp)
 lea pause23(pc),a5
 move.b 0xffff0119,d0
 cmpi.b #15,d0
 beq.s cheat23
 cmpi.b #4,d0
 blo.s opt23
 cmpi.b #10,d0
 bhs.s opt23
cheat23:
 lea cheats23(pc),a5
opt23:
 move.w #0xe8a2,d3
 moveq #5,d7
 move.w #0x2000,d6
 jsr 0xffbe
 movem.l (sp)+,d0-d7/a0-a6
 jmp 0x183968
pause23: .ascii " pause"
cheats23: .ascii "cheats"
""")
        self.link(0x185bda,'front23')
        # 185BDE is the BNE within the displaced block. Resume after CMP+BNE.
        self.link(0x1f1f92,'pad23')
        self.link(0x1ab172,'mode23')
        self.link(0x3a8aa2,'mouse23')
        self.link(0x1ab310,'stripe23')
        self.link(0x1ab304,'mstripe23')
        self.link(0xf7166,'title23')
        # Lower ROM is always visible with SRAM enabled. First unused
        # odd byte after 38t9: 200805+142+2*(2304+674+1)=201fd9.
        saved=self.pc
        self.pc=0x1e3400
        self.asm("""
.equ sram,0x201fd9
.equ mapper,0xa130f1
.equ range,0xffff0f12
.equ dots,0xffff0107
.equ pattern,0xffff0120
.equ hlines,0xffff0108
.equ vlines,0xffff0f16
.equ lamps,0xffff0856
savefront23:
 bsr.w save23
 jmp 0x1f0a96
savewake23:
 bsr.w save23
 jmp 0x1f27ea
savetime23:
 bsr.w save23
 clr.b 0xffff0118
 jmp 0xf7154
save23:
 movem.l d0-d4/a0,-(sp)
 move.w sr,-(sp)
 ori.w #0x700,sr
 move.b #1,mapper
 lea sram,a0
 clr.b (a0)
 moveq #0,d0
 move.b range,d0
 bsr.s store23
 jsr 0xf7e10
 bsr.s store23
 jsr 0x1ab2ba
 bsr.s store23
 move.b lamps,d0
 bsr.s store23
 move.b #0xa7,2(a0)
 move.b #0x53,sram
disable23:
 move.b #0,mapper
 move.w (sp)+,sr
 movem.l (sp)+,d0-d4/a0
 rts
store23:
 move.b d0,2(a0)
 not.b d0
 move.b d0,4(a0)
 addq.l #4,a0
 rts
load23:
 jsr 0xf6000
 clr.b 0xffff0f10
 clr.b 0xffff0f3a
 move.w #0x1800,range
 st dots
 sf hlines
 sf vlines
 sf lamps
 movem.l d0-d4/a0,-(sp)
 move.w sr,-(sp)
 ori.w #0x700,sr
 move.b #1,mapper
 lea sram,a0
 cmpi.b #0x53,(a0)
 bne.w disable23
 cmpi.b #0xa7,18(a0)
 bne.w disable23
 moveq #3,d4
1: move.b 2(a0),d0
 not.b d0
 cmp.b 4(a0),d0
 bne.w disable23
 addq.l #4,a0
 dbra d4,1b
 lea sram,a0
 move.b 2(a0),d1
 cmpi.b #16,d1
 blo.w disable23
 cmpi.b #32,d1
 bhi.w disable23
 move.b d1,d0
 andi.b #3,d0
 bne.w disable23
 moveq #0,d0
 move.b 6(a0),d0
 cmpi.w #4,d0
 bhi.w disable23
 cmpi.b #3,10(a0)
 bhi.w disable23
 cmpi.b #1,14(a0)
 blo.s 1f
 cmpi.b #255,14(a0)
 bne.w disable23
1: move.b d1,range
 jsr 0xf7e52
 move.b 10(a0),d0
 jsr 0x1ab31e
 move.b 14(a0),lamps
 bra.w disable23
reset23:
 bsr.w load23
 sf 0xffff2710
 jmp 0x1852aa
""")
        assert self.pc<=0x1e4000 and set(self.src[0x1e3400:self.pc])=={34}
        self.pc=saved
        for p,k in [(0x1852a4,'reset23'),(0x185d06,'savefront23'),(0x709a,'savewake23'),(0xf6ffa,'savetime23')]:
            self.link(p,k)
    def world(self):
        # The eight stock lists meet at half octants. Patch their interior
        # gaps without expanding the tick radius of any actors or triggers.
        from visibility import lists
        trig=struct.unpack_from('>640h',self.src,0x11508)
        orders=list(lists(self.src))
        roots=[]
        for i in range(64):
            seen=set(orders[((i+4)&63)>>3])
            rays=[(trig[j],trig[j+128]) for j in range(8*i,8*i+8)]
            points=[(x,z) for z in range(-13,14) for x in range(-13,14)
                    if 16<=x*x+z*z<196 and (x,z) not in seen
                    and any(x*a+z*b>2*32768 and abs(x*b-z*a)*256<=98*(x*a+z*b)+385*(abs(a)+abs(b)) for a,b in rays)]
            roots.append(self.add(b''.join(struct.pack('>hH',x-z*80,(x*256+z)&65535)
                for x,z in sorted(points,key=lambda p:p[0]**2+p[1]**2))+b'\x7f\xff'))
        assert all(self.r[p:p+2]==b'\x7f\xff' for i,p in enumerate(roots) if (i&7) not in (3,4,5))
        fringe=self.add(struct.pack('>64I',*roots))
        self.asm(f"""
fringe23:
 jsr 0xf2d88
 cmpi.w #0x102,0xffff026c
 beq.s 2f
 move.l d0,-(sp)
 move.w 0xffff260c,d0
 andi.w #112,d0
 subi.w #48,d0
 cmpi.w #32,d0
 movem.l (sp)+,d0
 bhi.s 2f
 movem.l d0-d7/a0-a6,-(sp)
 move.w 0xffff2622,d4
 andi.w #0xff00,d4
 move.w 0xffff2626,d5
 andi.w #0xff00,d5
 jsr 0x2f44e8
 bcs.s 1f
 lea 0xffff263a,a0
 move.w 0xffff260c,d0
 lsr.w #2,d0
 andi.w #252,d0
 lea {fringe},a1
 movea.l (a1,d0.w),a1
 moveq #1,d5
 jsr 0x2f4524
1: movem.l (sp)+,d0-d7/a0-a6
2: rts
other23:
 move.b d2,d0
 andi.b #0xbf,d0
 cmpi.b #0x84,d0
 bne.s 2f
 bsr.s prep23
 bcs.s 2f
 lea 0xce9e,a5
 jmp 0x2f45ca
2: jmp 0x2f4530
extra23:
 move.w (a1)+,d2
 cmp.b (a2,d0.w),d7
 bne.s 1f
 jmp 0x30bdd6
1: lea (a2,d0.w),a3
 moveq #0,d2
 move.b (a3),d2
 move.b d2,d0
 andi.b #0xbf,d0
 cmpi.b #0x84,d0
 bne.s 2f
 add.w d4,d1
 cmpi.b #50,d1
 bhs.s 2f
 cmpi.w #0x5000,d1
 bhs.s 2f
 bsr.s prep23
 bcs.s 2f
 movem.l d4/d7/a0-a2/a6,-(sp)
 lea 0xffff305a,a2
 jsr 0xce9e
 jmp 0x30be60
2: jmp 0x30bdc2
prep23:
 cmpi.l #0xffff6bc8,0xffff5724
 bhs.s 1f
 cmpi.l #0xffff51e8,0xffff4fd4
 bhs.s 1f
 move.w d1,d0
 andi.w #0xff00,d0
 move.w d0,8(a0)
 lsl.w #8,d1
 move.w d1,12(a0)
 move.w d2,d0
 rts
1: ori.b #1,ccr
 rts
limit23:
 cmpi.w #1,d0
 bne.s 1f
 jmp 0x1a500c
1: cmpi.w #15,d0
 bne.s 2f
 move.w (a0),d0
 cmp.w 0xffff0f0c,d0
 bge.s 2f
 moveq #15,d0
 jmp 0xcf96
2: jmp 0x1a501e

| Breach is a 16x16 square starting at grid index -648. Calculate
| its depth interval, padded one tile. A possible overlap keeps the
| static map mask off. The live wall tests remain active throughout.
breach23:
 cmp.w d0,d1
 bne.w usable23
 moveq #0,d1
 move.w 0xffff1ba0,d1
 andi.w #4095,d1
 cmpi.w #4000,d1
 bhs.w unsafe23
 divu.w #80,d1
 moveq #50,d2
 sub.w d1,d2
 swap d1
 lsl.w #8,d1
 lsl.w #8,d2
 sub.w 0xffff2622,d1
 sub.w 0xffff2626,d2
 lea 0x11508,a0
 move.w 0xffff260c,d3
 andi.w #1022,d3
 move.w (a0,d3.w),d4
 lea 256(a0),a0
 move.w (a0,d3.w),d5
 move.w d1,d3
 muls.w d5,d3
 move.w d2,-(sp)
 muls.w d4,d1
 muls.w d5,d2
 add.l d2,d1
 move.w (sp)+,d2
 muls.w d4,d2
 sub.l d2,d3
 add.l d3,d3
 swap d3
 add.l d1,d1
 swap d1
 tst.w d4
 bpl.s 1f
 neg.w d4
1: tst.w d5
 bpl.s 2f
 neg.w d5
2: add.w d5,d4
 lsr.w #4,d4
 addi.w #257,d4
 move.w d1,d2
 add.w d4,d2
 bmi.s usable23
 sub.w d4,d1
 cmp.w 0xffff0f0c,d1
 bgt.s usable23
| Horizontal separation from the PAN half-cone. Use 1/2 for the
| 3/8 slope to include clipping and rounding. Tilt uses depth only.
 btst #0,0xffff0f01
 bne.s unsafe23
 asr.w #1,d2
 add.w d4,d2
 tst.w d3
 bpl.s 3f
 neg.w d3
3: cmp.w d2,d3
 bgt.s usable23
unsafe23: jmp 0x3a88d8
usable23: jmp 0x3a883e
""")
        self.link(0x2f447e,'fringe23',True)
        self.word(0x2f4558,0x6610)
        self.word(0x2f456a,0x4a45)
        self.word(0x2f456c,0x6706)
        self.link(0x2f456e,'other23')
        self.link(0x30bdce,'extra23')
        self.link(0x1a5006,'limit23')
        self.link(0x3a8838,'breach23')

    def ground(self):
        # $12 floor pickup only. Project the base once instead of separately
        # truncating centre and half-height. The stock column scaler skips
        # its end row when the step is exact (heights 4,8,16,32).
        self.asm("""
floor23:
 move.w d0,24(a0)
 cmpi.w #0x12,2(a0)
 bne.s 2f
 cmpi.l #0xed7c,78(a0)
 bne.s 2f
 cmpi.w #128,d7
 blt.s 2f
 cmpi.w #4,d0
 blt.s 2f
 movem.l d1-d2,-(sp)
 move.w 0xffff2624,d1
 ext.l d1
 lsl.l #8,d1
 divs.w d7,d1
 neg.w d1
 addi.w #70,d1
 add.w 0xffff0f1a,d1
 move.w d0,d2
 lsr.w #1,d2
 add.w d2,d1
 move.w d0,d2
 subq.w #1,d2
 and.w d0,d2
 bne.s 1f
 subq.w #1,d1
1: move.w d1,16(a0)
 movem.l (sp)+,d1-d2
2: tst.w d0
 rts
""")
        self.link(0x4524,'floor23')

    def story(self,show_logo):
        # An interrupt can repoint the VDP during the CPU's zero fill.
        # Protect that transfer only. Keep the 50 frame wait interruptible.
        self.asm("""
blank23story:
 move.w sr,-(sp)
 ori.w #0x700,sr
 jsr 0x31b0
 move.w (sp)+,sr
 move.w #0x32,d1
 jmp 0x674
logo23:
 lea 0x191202,a0
 tst.b 0xffff0109
 beq.s 1f
 lea 0x34f7c,a0
1: move.w #4096,d0
 move.w #0xe000,d1
 jsr 0x2580
 jmp 0x1f3bac
""")
        self.link(0x66c,'blank23story')
        if show_logo:self.link(0x6bc,'logo23')
    def spans(self):
        # Left/right pattern masks for an inclusive horizontal span. The
        # E07C path has already clipped to [0,191]. DFD4 can receive raw
        # interpolated positions, so keep its stock modulo-eight lookup.
        masks=struct.unpack_from('>16I',self.src,0x136ae)
        lut=self.add(b''.join(struct.pack('>II',masks[x&7],masks[8+(x&7)]) for x in range(192)))
        lookup=f"""
 lea {lut},a6
 lsl.w #3,d3
 lsl.w #3,d4
 move.l (a6,d3.w),d6
 move.l 4(a6,d4.w),d7
 lea 0x136ae,a6
"""
        # These two leaf routines preserve D1 and A3 without writes.
        self.code(0xdfd4,0xdfd8,' movem.l d0/d2/d6-d7/a5,-(sp)')
        self.word(0xf0540,0xa300)  # reversed MOVEM mask D0,D2,D6,D7
        self.code(0xe128,0xe12e,' movem.l (sp)+,d0/d2/d6-d7\n rts')
        for start,end,fill in [(0xe008,0xe074,True),(0xe0ba,0xe128,False)]:
            # XOR blend preserves colour nibbles outside the span.
            # The source pattern in A4 is invariant along the scanline.
            body="""
 andi.w #-8,d3
 move.w d3,d0
 lsl.w #6,d3
 adda.w d3,a5
 andi.w #-8,d4
 sub.w d0,d4
 beq.s single23
 lsr.w #3,d4
 subq.w #1,d4
 move.l (a4),d2
 move.l (a5),d0
 eor.l d2,d0
 and.l d6,d0
 eor.l d2,d0
 move.l d0,(a5)
 bra.s step23
more23:
 move.l d2,(a5)
step23:
 lea 512(a5),a5
 dbra d4,more23
 bra.s last23
single23:
 or.l d6,d7
 move.l (a4),d2
last23:
 move.l d7,d3
 not.l d3
 move.l (a5),d0
 and.l d7,d0
 and.l d3,d2
 or.l d2,d0
 move.l d0,(a5)
"""
            if fill:
                body+="""
 movem.l (sp)+,d0/d2/d6-d7/a5
 lea 4(a5),a5
 rts
"""
            else:
                body=lookup+body.replace("#-8,","#-64,").replace("lsl.w #6,d3","lsl.w #3,d3").replace("lsr.w #3,d4","lsr.w #6,d4")
                body+=" movem.l (sp)+,d0/d2/d6-d7\n rts\n"
            self.code(start,end,body)
    def install(self,show_logo=False):
        self.lift()
        self.psi()
        self.items()
        self.settings()
        self.world()
        self.ground()
        self.story(show_logo)
        self.spans()

def build(src,dst,show_logo=False):
    a=Update(Path(src).read_bytes())
    a.install(show_logo)
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==a.src[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a
if __name__=='__main__':build(*sys.argv[1:3],show_logo="--logo" in sys.argv)

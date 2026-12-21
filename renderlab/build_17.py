"""38t17. Build from the user's unmodified 38t16 file; no game data required in git."""
from pathlib import Path
import struct,hashlib,sys
import numpy as np
from build_15 import Update as Parent
from build_10 import END,fill
from visibility_16 import floors,offsets,geometry,groups,visible,pack

BASE='e7398e642917857874b121b032ae808b1d48521fa92668af4bf129bf8dc90de0'
START=0x30c0e2

def rows(rom):
    geom=list(geometry(offsets(rom)))
    g,t=groups(4),groups(2)
    for c,f,data in floors(rom):
        _,(x,y)=visible(np.frombuffer(data,'u1'),geom)
        table=np.zeros((260,1000),bool)
        table[g[x],t[y]]=True
        yield c,f,np.packbits(table,axis=1,bitorder='little')

class Update(Parent):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t17'

    def default24(self):
        for p in (0x1ab090,0x2d7db2,0x1a1028):
            assert self.r[p:p+6]==bytes.fromhex('1400ffff0f0c')
            self.word(p,0x1800)
        assert self.r[0x2f5174:0x2f5176]==b'\x70\x04'
        self.word(0x2f5174,0x7008)

    def black(self):
        for i in range(2,10):
            a=0x1ac404+256*(i%2)
            p=0x1ac404+i*256
            self.r[p:p+256]=self.r[a:a+256]

    def masks(self):
        pointers=[]
        for c,f,row in rows(self.src):
            blob=pack(row)
            assert len(blob)<32768 and len(pointers)==16*c+f
            pointers.append(self.add(blob))
        print('RLE',self.pc-START)
        floors=self.add(struct.pack('>32I',*pointers))
        t=groups(2)
        lookup=self.add(((t//8)*256+t%8).astype('>u2').tobytes())
        # Enter AFTER the near-plane camera correction but before dispatch.
        # d0..d5/a0..a1 already saved. Key is the source RLE address in ROM.
        self.asm(f"""
.equ row,0xffff0e00
.equ key,0xffff0e80
.equ active,0xffff0e84
prepare17:
 sf active
 cmpi.w #0x1800,0xffff0f0c
 blo.w leave
 btst #1,0xffff0f01
 beq.w leave
 tst.w 0xffff026c
 bne.w leave
 move.w 0xffff2606,d0
 cmpi.w #16,d0
 bhs.w leave
 move.w 0xffff1ba0,d1
 cmpi.w #-1,d1
 beq.s clean
 rol.w #4,d1
 andi.w #15,d1
 cmp.w d0,d1
 beq.w leave
clean:
 tst.w 0xffff0800
 beq.s 1f
 addi.w #16,d0
1: lsl.w #2,d0
 lea {floors},a1
 movea.l (a1,d0.w),a1
 moveq #0,d1
 move.b 0xffff2622,d1
 cmpi.w #80,d1
 bhs.w leave
 moveq #49,d2
 sub.b 0xffff2626,d2
 bcs.w leave
 move.w d2,d3
 mulu.w #80,d3
 add.w d1,d3
 lea 0xffff305a,a0
 cmpi.b #0x81,(a0,d3.w)
 beq.w leave
 lsr.w #2,d1
 lsr.w #2,d2
 mulu.w #20,d2
 add.w d1,d2
 add.w d2,d2
 move.w (a1,d2.w),d2
 add.w d2,d2
 adda.w d2,a1
 cmpa.l key,a1
 beq.s reuse
 move.l a1,key
 lea row,a0
next:
 moveq #0,d1
 move.b (a1)+,d1
 bmi.s raw
zeros:
 clr.b (a0)+
 dbra d1,zeros
 bra.s check
raw:
 andi.w #127,d1
copy:
 move.b (a1)+,(a0)+
 dbra d1,copy
check:
 cmpa.l #row+125,a0
 blo.s next
reuse:
 st active
leave:
 movem.l (sp)+,d0-d5/a0-a1
 jmp 0x1a5024

/* Apply the extra test ONLY on masonry, after the live guards have passed.
   For the two long streams D0 is still a relative address until the LEA. */
primary17:
 lsl.w #2,d0
 movea.l (a6,d0.w),a5
 jsr (a5)
 beq.s drop1
 tst.b active
 beq.s send1
 move.w a3,d0
 add.w d0,d0
 lea {lookup-2*0x305a},a5
 move.w (a5,d0.w),d3
 move.w d3,d0
 lsr.w #8,d3
 lea row,a5
 btst d0,(a5,d3.w)
 beq.s drop1
send1: jmp 0x2f4574
drop1: jmp 0x2f4530
extra17:
 lea (a2,d0.w),a3
 tst.b active
 beq.s send2
 move.w a3,d0
 add.w d0,d0
 lea {lookup-2*0x305a},a5
 move.w (a5,d0.w),d3
 move.w d3,d0
 lsr.w #8,d3
 lea row,a5
 btst d0,(a5,d3.w)
 beq.s drop2
send2:
 move.w d1,d0
 jmp 0x30be48
drop2: jmp 0x30bdc2
""")
        self.link(0x1aa2f4,'prepare17')
        self.link(0x2f4564,'primary17')
        self.link(0x30be42,'extra17')

    def clicks(self):
        # The physical poll is unchanged. Record the first L/R edge in the
        # same relative space and precision as the consumer (32 bits/axis).
        # Leave $184..$190 intact until the atomic exchange in $18329A.
        self.asm("""
.equ xy,0xffff0184
.equ snap,0xffff0230
.equ edge,0xffff0190
.equ cut,0xffff0e90
.equ pending,0xffff0e98
.equ own,0x30c016
.equ step,0x30bfc8
.equ panel,0xffff26b8
session17:
 clr.l 0xffff0e80
 sf pending
 jmp 0x30be7c

poll17:
 move.w edge,-(sp)
 jsr 0x18013c
 move.w (sp)+,d1
 move.w edge,d0
 andi.w #15,d0
 beq.s cancel
 cmpi.w #4,d0
 bhs.s cancel
 andi.w #3,d1
 bne.s keep17
 sf pending
 cmpi.l #0x4d38,0xffff2794
 bne.s keep17
 jsr own
 beq.s latch
 /* Allow the first click to take the pointer back from the sleep pad. */
 cmpi.l #0x7070,panel
 bne.s keep17
 tst.b 0xffff0862
 beq.s keep17
 tst.w 0xffff0200
 beq.s keep17
 tst.b 0xffff0192
 beq.s keep17
latch:
 move.l xy,cut
 move.l xy+4,cut+4
 st pending
keep17: rts
cancel:
 sf pending
 rts

/* Same input exchange under SR mask 7. Commit the prefix through the
   press; the tail stays queued, visible even before another game tick. */
take17:
 jsr 0x184826
 tst.b pending
 beq.s taken
 sf pending
 move.w 0xffff023a,d0
 andi.w #15,d0
 beq.s taken
 cmpi.w #4,d0
 bhs.s taken
 move.l snap,d0
 sub.l cut,d0
 move.l d0,xy
 move.l snap+4,d0
 sub.l cut+4,d0
 move.l d0,xy+4
 move.l cut,snap
 move.l cut+4,snap+4
taken:
 rts

/* Preview both parts of the motion before consumption. Respect a clamp
   at the press even when its tail reverses direction on the same tick. */
delta17:
 tst.b pending
 beq.s ordinary
 lea cut,a0
 jsr step
 move.l xy+4,d0
 sub.l cut+4,d0
 move.l d0,-(sp)
 move.l xy,d0
 sub.l cut,d0
 move.l d0,-(sp)
 movea.l sp,a0
 jsr step
 addq.l #8,sp
 jmp 0x30bf62
ordinary:
 lea xy,a0
 jmp 0x30bf5e
""")
        for p,old,name,call in (
                (0x2d7d7a,0x30be7c,'session17',True),
                (0x30bec0,0x18013c,'poll17',True),
                (0x30bea2,0x184826,'take17',False)):
            assert self.r[p:p+6]==struct.pack('>HI',0x4eb9 if call else 0x4ef9,old)
            self.link(p,name,call)
        assert self.r[0x30bf58:0x30bf5e].hex()=='41f9ffff0184'
        self.link(0x30bf58,'delta17')

def build(src,dst,variants=()):
    r=Path(src).read_bytes()
    a=Update(r)
    a.default24()
    a.masks()
    a.clicks()
    if '--black' in variants:a.black()
    if '--white' in variants:a.white()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==r[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3:])

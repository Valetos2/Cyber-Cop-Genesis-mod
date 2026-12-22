"""38t31. build_31.py standard30.bin test31.bin [--logo]"""
import hashlib, math, struct, sys
from pathlib import Path
from build_30 import Update as Earlier
from build_10 import END,fill
from visibility_16 import floors

BASE='a8dde913e1cfa0841058729692126921a385209c68e51e9070fda6222a8103cd'
START=0x3dbcca

def open_air(grid):
    # Derive once from the unopened map. A door opening or a blast
    # never removes the roof above a building. Include the yard's props.
    seen=set()
    todo=[grid.index(0x9a)]
    while todo:
        i=todo.pop()
        if i in seen or grid[i] in (0x81,0x84,0xc4):
            continue
        assert 0<i//80<49 and 0<i%80<79
        seen.add(i)
        todo.extend((i+1,i-1,i-80,i+80))
    assert all(i in seen for i,b in enumerate(grid) if b==0x9a)
    bits=bytearray(500)
    for i in seen:
        bits[i>>3]|=1<<(i&7)
    return bytes(bits)

def field():
    # 64 azimuth sectors. Three elevations per sector, with fixed
    # offsets so that games and savestates see the same sky.
    n=0x3731
    def rand(k):
        nonlocal n
        n=(n*1664525+1013904223)&0xffffffff
        return (n*k)>>32
    rows=[]
    for lo,hi in [(13,51),(55,93),(98,183)]:
        row=[]
        for i in range(64):
            row.append((i*16+rand(16),lo+rand(hi-lo+1),[4,4,5,5,6,7][rand(6)]))
        rows.append(row)
    return rows

class Update(Earlier):
    def __init__(self,data):
        if hashlib.sha256(data).hexdigest()!=BASE:
            raise ValueError('Expected standard 38t30')
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t31'

    def repair(self):
        # $71B8 has already cleared bit 6. D0.B is the repaired
        # type, A1 the unmodified inventory base. Keep $6E98 for HUD.
        self.asm("""
repair31:
 moveq #0,d1
1: cmp.b (a1,d1.w),d0
 beq.s 2f
 addq.w #1,d1
 cmp.w 0xffff2740,d1
 blo.s 1b
2: jmp 0x71d0
""")
        self.link(0x71ca,'repair31')

    def lift(self):
        # $8DE4 resets to Use, but the following pad poll normally
        # steps out of it. Only B1 is accepted. B2 means access denied.
        self.asm("""
lift31:
 cmpi.l #0x8d42,0xffff26b8
 bne.s 1f
 tst.w 0xffff0200
 bne.s 1f
 cmpi.w #0xb1,0xffff7dca
 bne.s 1f
 move.l #0x56a8,0xffff202a
 jmp 0x540a
1: move.w 0xffff0006,d1
 jmp 0x5376
""")
        self.link(0x5370,'lift31')

    def sky(self):
        yards=[open_air(grid) for c,f,grid in floors(self.src) if f==6]
        assert [sum(v.bit_count() for v in m) for m in yards]==[3118,2768]
        mask=self.add(b''.join(yards))
        # Signed X and inverse cosine with eight fractional bits.
        lut=self.add(b''.join(struct.pack('>hh',round(256*math.tan(i*math.tau/1024)),
                       round(256/math.cos(i*math.tau/1024))) for i in range(-96,96)))+96*4
        # Pad by eleven sectors to permit contiguous reads across north.
        rows=field()
        table=self.add(b''.join(struct.pack('>HBB',a+off,h,c) for row in rows
                        for off,part in ((0,row),(1024,row[:11])) for a,h,c in part))
        root=self.add(b''.join(struct.pack('>H',round(math.hypot(256,p))) for p in range(129)))
        # Perspective factor 65536/(65536-p*h) in Q14. Above the
        # horizon only. 128 * (183/cos(96*tau/1024)) < 32768.
        scale=self.add(b''.join(struct.pack('>H',round(16384*65536/(65536-i*64)))
                                 for i in range(-512,65)))+1024
        self.asm(f"""
snap31:
 | During $B428 the player handler can already set next frame's yaw.
 | Use the same angle and source cell as the current wall pass.
 cmpi.w #6,0xffff2606
 bne.s 1f
 move.w 0xffff260c,0xffff0f94
 move.b 0xffff441a,0xffff0f96
 move.b 0xffff441e,0xffff0f97
 jmp 0x3db8d8
1: jmp 0x3db9f6
world31:
 clr.w 0xffff23b2
 jsr 0xcf78
 cmpi.w #6,0xffff2606
 bne.s 1f
 tst.w 0xffff026c
 bne.s 1f
 movem.l d0-d7/a0-a5,-(sp)
 bsr.s sky31
 movem.l (sp)+,d0-d7/a0-a5
1: rts
sky31:
 moveq #0,d0
 move.b 0xffff0f96,d0
 cmpi.w #80,d0
 bhs.w done31
 moveq #49,d1
 sub.b 0xffff0f97,d1
 blo.w done31
 move.w d1,d2
 lsl.w #2,d1
 add.w d2,d1
 lsl.w #4,d1
 add.w d0,d1
 lea {mask},a0
 tst.w 0xffff0800
 beq.s 1f
 lea 500(a0),a0
1: move.w d1,d0
 lsr.w #3,d1
 btst d0,(a0,d1.w)
 beq.w done31
 move.w 0xffff0f1a,d6
 cmpi.w #42,d6
 bge.w done31
 cmpi.w #-128,d6
 blt.w done31
 moveq #0,d7
 btst #0,0xffff0f01
 beq.s 2f
 move.w d6,d7
 beq.s 2f
 bpl.s 1f
 neg.w d7
1: add.w d7,d7
 lea {root},a0
 move.w (a0,d7.w),d7
 lea {scale},a3
2: move.w 0xffff0f94,d5
 subi.w #80,d5
 andi.w #1023,d5
 move.w d5,d0
 lsr.w #4,d0
 lsl.w #2,d0
 addi.w #80,d5
 lea {table},a0
 adda.w d0,a0
 lea {lut},a1
 lea 0xffff8934,a2
 bsr.s layer31
 tst.w d6
 bpl.s done31
 lea 256(a0),a0
 bsr.s layer31
 cmpi.w #-40,d6
 bgt.s done31
 lea 256(a0),a0
 bra.s layer31
done31: rts
layer31:
 moveq #10,d4
next31:
 move.w (a0)+,d0
 sub.w d5,d0
 add.w d0,d0
 add.w d0,d0
 move.w (a1,d0.w),d1
 moveq #0,d2
 move.b (a0)+,d2
 mulu.w 2(a1,d0.w),d2
 addi.l #128,d2
 lsr.l #8,d2
 moveq #0,d3
 move.b (a0)+,d3
 tst.w d7
 bne.s tilt31
 add.w d6,d2
 bra.s point31
tilt31:
 | TILT, as for the walls, with two divisions replaced by one lookup.
 move.w d2,d0
 muls.w d6,d0
 addi.w #32,d0
 asr.w #6,d0
 add.w d0,d0
 move.w (a3,d0.w),d0
 add.w d6,d2
 muls.w d0,d2
 addi.l #8192,d2
 lsl.l #2,d2
 swap d2
 cmpi.w #54,d2
 bgt.s skip31
 cmpi.w #-73,d2
 blt.s skip31
 mulu.w d7,d0
 lsr.l #8,d0
 muls.w d0,d1
 addi.l #8192,d1
 lsl.l #2,d1
 swap d1
point31:
 addi.w #96,d1
 cmpi.w #192,d1
 bhs.s skip31
 neg.w d2
 addi.w #54,d2
 cmpi.w #128,d2
 bhs.s skip31
 | 24 columns, 128 rows, four bytes per row. Write only zero nibbles.
 move.w d1,d0
 andi.w #0xf8,d0
 lsl.w #6,d0
 lsl.w #2,d2
 add.w d2,d0
 andi.w #7,d1
 lsr.w #1,d1
 bcs.s odd31
 lsl.b #4,d3
 add.w d1,d0
 move.b (a2,d0.w),d2
 andi.b #0xf0,d2
 bne.s skip31
 bra.s put31
odd31:
 add.w d1,d0
 move.b (a2,d0.w),d2
 andi.b #15,d2
 bne.s skip31
put31:
 or.b d3,(a2,d0.w)
skip31:
 dbra d4,next31
 rts
""")
        self.link(0x3c2496,'snap31')
        self.link(0xcf72,'world31')

    def install(self,logo=False):
        self.repair()
        self.lift()
        self.sky()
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

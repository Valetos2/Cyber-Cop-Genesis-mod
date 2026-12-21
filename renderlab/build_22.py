"""38t22: skip fully covered pairs in the small robot scaler. Input: private 38t21."""
from pathlib import Path
import hashlib,struct,sys
from build_lab import assemble
from build_14 import Patch
from build_19 import catalog
from build_10 import END,fill

BASE='8258ce879bb37180050273342f15eae697f962882f7f8c7c1b1ba5998e3b664c'
START=0x1e3000
TAIL=0x3bbfe2
POSES=(*range(135,165),*range(253,283))

def covers(rom):
    """Longest common nontransparent run of source columns x and x+1.
    Width >=64 ensures these cover every possible pair beginning at x.
    Row limits are in 1/512 of a texel, exclusive end.
    """
    tables=catalog(rom)
    out=bytearray()
    for i in POSES:
        ptrs=tables[i][1]
        assert len(ptrs)==32 and min(ptrs)>=0xaeee4
        cols=[[bool(rom[p+y]&m) for y in range(98)] for p in ptrs for m in (240,15)]
        for x in range(64):
            hit=[a and b for a,b in zip(cols[x],cols[min(63,x+1)])]
            start=best=end=0
            for y,v in enumerate(hit):
                if not v:start=y+1
                elif y+1-start>end-best:best,end=start,y+1
            assert all(hit[best:end])
            out.extend(struct.pack('>HH',best*512,end*512))
    return out

class Update(Patch):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[TAIL:END]==fill(TAIL,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t22'

    def fold_loads(self):
        # t10 inserted 3 calls with NOPs. Fold pointer math into those slots.
        # The return PC moves to the first real instruction after the padding.
        # Keep the JSR stack depth for both compressed-data cache paths.
        assert self.src[0x3b9b98:0x3b9b9e].hex()=='b3fc000aeee4'
        self.asm("""
edge22:
 movea.l (a1,d0.w),a1
 cmpa.l #0xaeee4,a1
 bcs.s packed22
 rts
packed22:
 jmp 0xc38e2
load22:
 movea.l (a5,d1.w),a2
 cmpa.l #0xaeee4,a1
 bcs.s stream22
 rts
stream22:
 jmp 0xc38fa
""")
        for a,b,target,name,prefix in (
            (0xe892,0xe89e,0xc3b52,'edge22','movea.l 12(a4),a1\n add.w d0,d0'),
            (0xe96c,0xe97a,0xc3b64,'edge22','movea.l 0xffff40ba.l,a1\n add.w d0,d0'),
            (0xe90a,0xe91e,0xc3b78,'load22',
             'movea.l 0xffff40ba.l,a5\n add.w d0,d0\n add.w d1,d1\n movea.l (a5,d0.w),a1')):
            assert self.src[a:b]==struct.pack('>HI',0x4eb9,target)+bytes.fromhex('4e71')*((b-a-6)//2)
            code,_=assemble(0,f' {prefix}\n jsr {self.symbols[name]}\n')
            assert len(code)==b-a,(hex(a),code.hex())
            self.r[a:b]=code

    def install(self):
        # Only mask IDs 0..101 can be selected in t20/21. Keep the free ROM tail.
        tables=covers(self.src)
        lut=0x1e6000
        for k in range(2):
            a=lut+k*0x4000
            assert set(self.r[a:a+7680])=={0x22}
            self.r[a:a+7680]=tables[k*7680:(k+1)*7680]
        assert self.src[0x3bbac0:0x3bbac6].hex()=='bbfcffff0965'
        # Entry after building the run index. A3=screen, A6=source X list,
        # A2=far trim bounds. Match only a normal, direct world dispatch.
        assert set(self.r[START:0x1e4000])=={0x22}
        self.asm(f"""
fill22:
 cmpa.l #0xffff0965,a5
 bcc.s check22
 move.b d0,(a5)+
 bra.s fill22
check22:
 cmpa.l #0x1a6080,a0
 bne.w plain22
 cmpi.l #0xe6e4,520(sp)
 bne.w plain22
 cmpi.l #0xcf9e,524(sp)
 bne.w plain22
 movea.l 528(sp),a1
 movea.l 0xffff4fd4,a4
 moveq #11,d7
scan22:
 cmpa.l a1,a4
 bls.w plain22
 movea.l -(a4),a5
 cmpi.l #0xe6e0,4(a5)
 bne.s again22
 move.w (a5),d0
 cmpi.w #128,d0
 blt.s again22
 cmpi.w #4096,d0
 bge.s again22
 move.w 22(a5),d2
 cmpi.w #256,d2
 bgt.s again22
 cmpi.w #64,d2
 blt.s again22
 move.w 14(a5),d1
 cmpi.w #-64,d1
 blt.s again22
 cmpi.w #255,d1
 bgt.s again22
 move.w d2,d3
 lsr.w #2,d3
 move.w 0xffff40ae,d4
 sub.w d1,d4
 cmp.w d3,d4
 bgt.s again22
 move.w d4,d5
 add.w 0xffff40b6,d5
 neg.w d5
 cmp.w d3,d5
 blt.s pick22
again22:
 dbra d7,scan22
plain22:
 jmp 0x3bbad2
pick22:
 tst.w 2(a5)
 beq.s plain22
 cmpi.l #0x00400062,18(a5)
 bne.w plain22
 cmpi.l #0xf3fc,78(a5)
 bne.w plain22
| A single passing sample guarantees the original wall test at E9B0 succeeds.
 tst.w d1
 bpl.s 1f
 moveq #0,d1
1: cmpi.w #191,d1
 ble.s 2f
 move.w #191,d1
2: lea 0xffff40ce,a0
 lsr.w #6,d0
 cmp.b (a0,d1.w),d0
 bge.s plain22
 move.w 32(a5),d0
 subi.w #135,d0
 cmpi.w #30,d0
 bcs.s pose22
 subi.w #118,d0
 cmpi.w #30,d0
 bcc.s plain22
 addi.w #64,d0
pose22:
 move.w 24(a5),d1
 cmpi.w #98,d1
 blt.w plain22
 cmpi.w #800,d1
 bgt.w plain22
| Both Y endpoints of the clipped far sprite must lie inside the near one.
 move.w d1,d3
 lsr.w #1,d3
 neg.w d3
 add.w d1,d3
 add.w 16(a5),d3
 sub.w 0xffff40b0,d3
 bmi.w plain22
 move.w d3,d5
 add.w 0xffff40b8,d5
 cmp.w d1,d5
 bhi.w plain22
 lsl.w #8,d0
 lea {lut},a4
 adda.w d0,a4
 move.l a4,-(sp)
 move.l #25088,d0
 divu.w d1,d0
 mulu.w d0,d3
 add.w d3,d3
 move.w d3,-(sp)
 move.w d0,-(sp)
 move.w d2,d1
 lsr.w #1,d1
 add.w d1,d4
 move.w 0xffff40ae,d5
 andi.w #1,d5
 add.w d5,d4
 move.l #16384,d0
 divu.w d2,d0
 muls.w d0,d4
 add.w d0,d0
 move.w d0,-(sp)
 move.w d4,-(sp)
 movea.l a2,a0
""" + loop(True))
        self.link(0x3bbac0,'fill22')
        self.fold_loads()
        direct,_=assemble(0,' movea.l a2,a0\n'+loop(False))
        assert len(direct)<=0x3bbb98-0x3bbad2
        self.r[0x3bbad2:0x3bbb98]=direct+bytes.fromhex('4e71')*((0x3bbb98-0x3bbad2-len(direct))//2)

def loop(covered):
    # The pair kernels use A3 as a moving pointer. Save it only when drawing.
    # D0.w is an even X index times two (0..124). All kernels load the low
    # byte before using it. The high byte is zero, so MOVEQ #0,D0 is redundant. D2 only masks this
    # zero-extended byte, so the short signed mask works for AND.W as well.
    advance=""" move.w (sp),d7
 move.w 2(sp),d2
 add.w d2,(sp)
""" if covered else ''
    test=""" cmp.w d4,d5
 bls.w next22
| X in 8.8. Both pixels must be inside the near rectangle. For W=64..256, (W-1) * floor(16384/W) >= 16080.
| Reject >=15872, including negative offsets wrapping in the low word.
 cmpi.w #0x3e00,d7
 bcc.s draw22
 lsr.w #6,d7
 andi.w #-4,d7
 movea.l 8(sp),a5
 adda.w d7,a5
 move.w 4(sp),d2
 move.w d4,d3
 mulu.w d2,d3
 add.w 6(sp),d3
 cmp.w (a5)+,d3
 bcs.s draw22
 move.w d5,d3
 subq.w #2,d3
 mulu.w d2,d3
 add.w 6(sp),d3
covered_test22:
 cmp.w (a5),d3
 bcs.s next22
draw22:
""" if covered else ''
    skip='' if covered else ' ble.s next22\n'
    leave=' lea 12(sp),sp\n' if covered else ''
    return f"""pair22:
{advance} move.w (a6)+,d0
 move.w (a6)+,d1
 moveq #0,d4
 moveq #0,d5
 move.b (a0,d0.w),d4
 cmp.b (a0,d1.w),d4
 bls.s 1f
 move.b (a0,d1.w),d4
1: move.b 64(a0,d0.w),d5
 cmp.b 64(a0,d1.w),d5
 bcc.s 2f
 move.b 64(a0,d1.w),d5
2: lea 0xffff0900,a5
 move.b (a5,d4.w),d4
 move.b (a5,d5.w),d5
{test} sub.w d4,d5
{skip} lsr.w #1,d5
 subq.w #1,d5
 moveq #0,d2
 bclr #0,d0
 beq.s 3f
 addq.w #8,d2
3: bclr #0,d1
 beq.s 4f
 addq.w #4,d2
4: movea.l 0xffff40ba.l,a5
 add.w d0,d0
 add.w d1,d1
 movea.l (a5,d0.w),a1
 movea.l (a5,d1.w),a2
 cmpa.l a1,a2
 bne.s 5f
 cmpi.w #8,d2
 beq.s 5f
 addi.w #16,d2
5: lea 0xffff0980,a5
 move.w (a5,d4.w),d7
 adda.w d7,a1
 adda.w d7,a2
 lea 256(a5),a5
 move.l a3,-(sp)
 adda.w (a5,d4.w),a3
 movea.l 0xffff0b80,a4
 adda.w d4,a4
 movea.l 0xffff0b84,a5
 movea.l (a5,d2.w),a5
 moveq #-16,d2
 moveq #15,d3
 jsr (a5)
 movea.l (sp)+,a3
next22:
 addq.l #1,a3
 move.w a3,d0
 andi.w #3,d0
 bne.s 6f
 lea 508(a3),a3
6: dbra d6,pair22
 move.l a3,0xffff440e
{leave} jmp 0x1a606e
"""

def build(src,dst):
    orig=Path(src).read_bytes()
    a=Update(orig)
    a.install()
    assert a.pc<=0x1e4000 and a.r[TAIL:END]==fill(TAIL,END)
    assert a.r[0x200000:0x220000]==orig[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-TAIL,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    print({k:hex(v) for k,v in a.symbols.items()})
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(*sys.argv[1:3])

"""Private 39t02 palette lab. Needs standard 39t02, v37 and GNU m68k binutils."""
from pathlib import Path
import argparse
import hashlib
import struct
from build_32 import Patch as Parent, END, fill
from build_19 import catalog
from build_10 import columns, compact

ORIGINAL = 'aac6fb1dc2a726348939b0c93c670dec8b996d8ce01bb17ec5972e47e6d0c41c'
UNDITHERED = '678c7b9f619fc4e345876362be1a24da57c1b6887234e90761124b322d78b311'
START = 0x3ddd90
ROBOT = range(253, 283)
# Only store an alternate copy where useful. Other poses use their original
# source columns with a palette translation in the old two-column cache.
DIRECT = {*range(0,42), *range(116,134), *range(174,184),
          *range(215,226), *range(253,288)}
# The #5/#6 words identify the light blue next to the top grey
# across the 32 standard palettes. Vision modes keep their native path.
DARK, LIGHT = 0xa86, 0xeca
SIGNATURE = (LIGHT << 16) | 0x888


def table(a,b):
    v = list(range(16))
    v[3],v[5] = a,b
    return bytes(16*v[x//16]+v[x%16] for x in range(256))


def paint(i,src,old,style):
    # Source has no metal dithering. Retain the dark attack accents from
    # t13, not the t13 checker on the armour. Do not touch the two pad rows.
    def pixel(x,a,b):
        if a==9 and b==10 and i in (278,279):
            return b
        if style=='cool':
            return {3:(4,3)[x&1],4:3,5:(3,5)[x&1],6:5}.get(a,a)
        if style=='flat':
            return {4:3,6:5}.get(a,a)
        if style=='steps':
            return {3:3,4:(3,5)[x&1],5:5,6:(5,7)[x&1]}.get(a,a)
        raise ValueError(style)
    dst=[]
    for j,(col,cur) in enumerate(zip(src,old)):
        assert len(col)==100 and len(cur)==101 and col[98:]==cur[98:100]
        out=bytearray(cur)
        for y in range(98):
            a,b=col[y],cur[y]
            out[y]=16*pixel(2*j,a>>4,b>>4)+pixel(2*j+1,a&15,b&15)
            for mask in [240,15]:
                assert bool(out[y]&mask)==bool(b&mask)==bool(a&mask)
        dst.append(bytes(out))
    return dst


class Patch(Parent):
    def __init__(self,data,raw):
        if hashlib.sha256(data).hexdigest()!=ORIGINAL or hashlib.sha256(raw).hexdigest()!=UNDITHERED:
            raise ValueError('Expected standard 39t02 and v37')
        self.r=bytearray(data)
        self.src=data
        self.pc=START
        self.symbols={}
        assert data[START:END]==fill(START,END)
        self.raw=list(columns(raw))
        self.cat=catalog(data)

    def alternative(self,style,translation,shared):
        work={}
        ptrs={}
        for i,(_,src) in enumerate(self.cat):
            if i in shared:
                continue
            n=len(self.raw[i][0])
            assert len(src)==len(self.raw[i])
            cols=[self.src[p:p+n+1] for p in src]
            assert all(not c[-1] for c in cols)
            ptrs.update(zip(cols,src))
            alt=paint(i,self.raw[i],cols,style) if i in ROBOT else [c.translate(translation) for c in cols]
            if cols!=alt:
                work[i]=alt

        items=[col for i,cols in work.items() if i in DIRECT for col in cols if col not in ptrs]
        for data,lookup in compact(items):
            if data is None:
                for s,(parent,shift) in lookup.items():
                    ptrs[s]=ptrs[parent]+shift
                continue
            at=self.add(data)
            ptrs.update((s,at+off) for s,off in lookup.items())
        tabs=[]
        for i,(tab,src) in enumerate(self.cat):
            if i in shared:
                tab=shared[i]
            elif i in work:
                if i in DIRECT:
                    vals=[ptrs[c] for c in work[i]]
                    for c,p in zip(work[i],vals):
                        assert self.r[p:p+len(c)]==c
                    tab=self.add(struct.pack(f'>{len(vals)}I',*vals))
                else:
                    # For the slow path only, high byte is sample count - 1.
                    n=len(self.raw[i][0])
                    assert n+1<=119
                    tab|=(128+n)<<24
                if i in ROBOT:
                    shared[i]=tab
            tabs.append(tab)
        return self.add(struct.pack('>288I',*tabs))

    def rare(self,lut,warm):
        # The Lab 10 cache is still allocated by $C38CC. Its two slot handlers
        # only have local calls to the obsolete unpacker. Redirect both in a
        # private copy by placing the replacement at the same relative offset.
        dispatch=self.add(self.src[0xc38e2:0xc3926])
        self.asm(f"""
translate:
 cmpa.l (a5),a1
 beq.s found
 move.l a1,(a5)
 movem.l d0/a0,-(sp)
 moveq #0,d3
 move.b 123(a5),d3
 moveq #0,d0
 lea {lut},a0
 cmpi.w #0x660,0xffff2860
 bne.s 1f
 lea {warm},a0
1:
 lea 4(a5),a3
loop:
 move.b (a1)+,d0
 move.b (a0,d0.w),(a3)+
 dbra d3,loop
 movem.l (sp)+,d0/a0
found:
 lea 4(a5),a1
 rts
""")
        assert self.symbols['translate']==dispatch+0x44
        # Keep the 39t02 hot loop untouched. Relocate a private instance for
        # less frequent frames. PC-relative edge tables remain in the block.
        first=0xe842
        copy=self.add(self.src[first:0xe9b0])
        offset=copy-first
        self.asm(f"""
slowDraw:
 lea -248(sp),sp
 clr.l (sp)
 clr.l 124(sp)
 rol.l #8,d3
 andi.w #127,d3
 move.b d3,123(sp)
 move.b d3,247(sp)
 jsr {copy}
 lea 248(sp),sp
 rts
beginPairs:
 subq.w #1,d6
 bmi.s endSingle
 lea -268(sp),sp
 move.l a0,264(sp)
 lea 0x1a6080,a0
 jmp {offset+0xe8f4}
endPairs:
 lea 264(sp),sp
 movea.l (sp)+,a0
endSingle:
 tst.b 0xffff2705
 jmp {offset+0xe95e}
edge:
 movea.l (a1,d0.w),a1
 jmp {dispatch}
pair:
 movea.l (a5,d1.w),a2
 jmp {dispatch+24}
maskTable:
 lea 0xeb4a,a2
 rts
""")
        for pc,entry in ((0xe898,'edge'),(0xe918,'pair'),(0xe974,'edge')):
            self.link(offset+pc,entry,True)
        for pc in (0xe8ae,0xe98c):
            delta=self.symbols['maskTable']-(offset+pc+2)
            self.r[offset+pc:offset+pc+4]=struct.pack('>Hh',0x6100,delta)
        self.link(offset+0xe8ee,'beginPairs')
        self.link(offset+0xe958,'endPairs')

    def install(self,style,all_three=False):
        for slot in ((7,8,9) if all_three else (9,)):
            pal=struct.unpack_from('>I',self.src,0x22850c+slot*4)[0]
            colors=struct.unpack_from('>16H',self.src,pal)
            assert colors[3:7]==((0x666,0x666,0x888,0x888) if slot==9 else (0x444,0x666,0x666,0x888))
            assert colors[10]==(0x064 if slot==9 else 0x660)
            self.word(pal+6,DARK)
            self.word(pal+10,LIGHT)
        # 3 and 5 alias different neighbours on the two original ramps.
        shared={}
        cold,warm=table(4,6),table(2,4)
        actors=self.alternative(style,cold,shared)
        other=self.alternative(style,warm,shared) if all_three else actors
        assert set(shared)==set(ROBOT)
        wall=self.add(self.src[0xe4aa:0xe4d0].translate(cold))
        wall2=self.add(self.src[0xe4aa:0xe4d0].translate(warm))
        self.rare(self.add(cold),self.add(warm))
        self.asm(f"""
choose:
 cmpi.l #{SIGNATURE},0xffff2856
 bne.s regular
 cmpa.l #0x34adc,a1
 bne.s regular
 lea {actors},a1
 cmpi.w #0x660,0xffff2860
 bne.s 1f
 lea {other},a1
1:
 move.w 32(a0),d3
 add.w d3,d3
 add.w d3,d3
 move.l (a1,d3.w),d3
 bmi.s rareFrame
 movea.l d3,a1
 jmp 0xe836
rareFrame:
 move.l d3,d0
 andi.l #0xffffff,d0
 movea.l d0,a1
 move.l a1,12(a4)
 jmp {self.symbols['slowDraw']}
regular:
 jmp 0xe82a
wall:
 lea 0xe4aa,a2
 cmpi.l #{SIGNATURE},0xffff2856
 bne.s 1f
 lea {wall},a2
 cmpi.w #0x660,0xffff2860
 bne.s 1f
 lea {wall2},a2
1:
 jmp 0xf61aa
stripe:
 cmpi.l #{SIGNATURE},0xffff2856
 bne.s ordinary
 tst.b 0xffff0107
 beq.s ordinary
 move.w 0xffff2690,d7
 cmpi.w #6,d7
 bhi.s ordinary
 addq.w #2,d7
 cmpi.w #8,d7
 bne.s 1f
 moveq #7,d7
1:
 jmp 0xf03c0
ordinary:
 jmp 0x3bd1d4
door:
 move.w #5,0xffff2a36
 cmpi.l #{SIGNATURE},0xffff2856
 bne.s 1f
 move.w #6,0xffff2a36
 cmpi.w #0x660,0xffff2860
 bne.s 1f
 move.w #4,0xffff2a36
1:
 jmp 0xe2d0
chair:
 cmpi.l #{SIGNATURE},0xffff2856
 beq.s standard
 cmpi.l #0x0020003a,18(a0)
 jmp 0x1ad018
standard:
 jmp 0x1ad11e
""")
        self.link(0x3dd09c,'choose')
        self.link(0xf61a4,'wall')
        self.link(0xf03ba,'stripe')
        self.link(0x1ad010,'chair')
        self.link(0xe2c8,'door')
        self.word(398,sum(t for t, in struct.iter_unpack('>H',self.r[512:]))&65535)
        return bytes(self.r)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('rom',type=Path)
    p.add_argument('v37',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('style',choices=('flat','cool','steps'))
    p.add_argument('--all-three',action='store_true',help='Also recolour the originally warm Warehouse and L1 robot')
    args=p.parse_args()
    patch=Patch(args.rom.read_bytes(),args.v37.read_bytes())
    data=patch.install(args.style,args.all_three)
    print(args.style,hex(patch.pc),END-patch.pc,hashlib.sha256(data).hexdigest())
    if args.output.resolve() in (args.rom.resolve(),args.v37.resolve()):
        p.error('Choose a separate output')
    args.output.write_bytes(data)

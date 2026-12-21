"""38t19. Build from the private 38t18 cartridge alone. GNU binutils for m68k."""
from pathlib import Path
import struct,hashlib,sys
from build_18 import Update as Parent
from build_10 import END,fill,longs,compact

BASE='884ccd415188ee4920ec69293ae32715fdb1d15819fd5d80edd2eb9220ed9a15'
START=0x3a8e88
CAT=0x34adc
DICT=0x8eafc
AREAS=((0x347c4,0x34ada),(0x34f5c,0x35f7c),(DICT,0xbd40c))
TABLE_END=0xc38cc

def catalog(r):
    # The table is shared by two duplicate frames; addresses need not
    # increase in animation order. All table entries are big-endian longs.
    a=longs(r,CAT,288)
    starts=sorted(set(a))
    assert starts[0]==0xbd40c and len(starts)==287
    sizes={p:(q-p)//4 for p,q in zip(starts,starts[1:]+[TABLE_END])}
    assert set(sizes.values())=={16,32}
    return [(p,longs(r,p,sizes[p])) for p in a]

def decode(r,p):
    buf=bytearray()
    while r[p]:
        if r[p]<128:
            n=r[p]
            buf+=r[p+1:p+1+n]
            p+=n+1
        else:
            x=DICT+(int.from_bytes(r[p:p+2],'big')&32767)
            buf+=r[x+1:x+1+r[x]]
            p+=2
        assert len(buf)<=120
    return bytes(buf),p+1

class Update(Parent):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t19'

    def direct(self,all_frames=False):
        # Compress by identical columns, substrings and overlapping
        # suffix/prefix chains. No private map or commercial graphics in git.
        tables=catalog(self.src)
        raw={p:decode(self.src,p) for table,ptrs in tables for p in ptrs}
        spans=[]
        for p,(col,end) in sorted(raw.items()):
            if spans and spans[-1][1]==p:spans[-1][1]=end
            else:spans.append([p,end])
        assert spans==[[0x347c4,0x34ada],[0x34f5c,0x35f7c],[0x96afc,0xbd40b]]
        assert sum(len(raw[p][0]) for a,cols in tables for p in cols)==475520
        # Large walkers (30 poses each). The others keep LAB10 dictionary
        # streams unless explicitly experimenting with --all.
        fast=set(range(288)) if all_frames else set(range(135,165))|set(range(253,283))
        plain=[raw[p][0] for i,(_,cols) in enumerate(tables) if i in fast for p in cols]
        keep=sorted({p for i,(_,cols) in enumerate(tables) if i not in fast for p in cols})
        slots=[list(pair) for pair in AREAS]
        if keep:slots[-1][0]=0x96afc
        for p,q in slots:self.r[p:q]=bytes(q-p)
        # Compact the remaining records first. Raw strips allocated only
        # after them; min_direct is the lower bound for fast dispatch.
        relocated={}
        for p in sorted(keep,key=lambda v:v-raw[v][1]):
            size=raw[p][1]-p
            slot=next(g for g in slots if g[0]+size<=g[1])
            q=slot[0]
            self.r[q:q+size]=self.src[p:p+size]
            slot[0]+=size
            relocated[p]=q
        if keep:
            assert all(q-p<3 for p,q in slots[:2])
            slots=slots[2:]
        min_direct=slots[0][0]
        loc={}
        for chunk,lookup in compact(plain):
            if chunk is None:
                for s,(parent,shift) in lookup.items():loc[s]=loc[parent]+shift
                continue
            for slot in slots:
                if slot[0]+len(chunk)<=slot[1]:
                    at=slot[0]
                    slot[0]+=len(chunk)
                    break
            else:
                at=self.pc
                self.pc+=len(chunk)
            self.r[at:at+len(chunk)]=chunk
            loc.update((s,at+off) for s,off in lookup.items())
        self.pc+=(self.pc&1)
        for idx,(tab,cols) in enumerate(tables):
            for i,p in enumerate(cols):
                s=raw[p][0]
                if idx in fast:
                    ptr=loc[s]
                    assert self.r[ptr:ptr+len(s)]==s and ptr>=min_direct
                else:
                    ptr=relocated[p]
                    assert ptr<min_direct and decode(self.r,ptr)[0]==s
                struct.pack_into('>I',self.r,tab+4*i,ptr)
        if keep:
            # The two operands always come from the same frame.
            self.asm(f"""
edge19:
 cmpa.l #{min_direct},a1
 bcs.s packed19
 rts
packed19:
 jmp 0xc38e2
pair19:
 cmpa.l #{min_direct},a1
 bcs.s streams19
 rts
streams19:
 jmp 0xc38fa
""")
            self.link(0xc3b5e,'edge19')
            self.link(0xc3b72,'edge19')
            self.link(0xc3b8c,'pair19')
            return
        # Native LAB04 column path; remove the LAB10 stream decoder and
        # its 248-byte stack reservation. Keep original targeting before it.
        self.r[0xe83a:0xe842]=b'\x4e\x71'*4
        for a,b in ((0xe892,0xe89e),(0xe96c,0xe97a),(0xe90a,0xe91e)):
            entry=longs(self.src,a+2,1)[0]
            assert self.src[entry+b-a:entry+b-a+2]==b'\x4e\xf9'
            self.r[a:b]=self.src[entry:entry+b-a]

    def trim(self):
        # Pixel bounds for 60 poses. The normal sprite entry still performs
        # clipping, occlusion, targeting and both odd-pixel edges.
        tables=catalog(self.src)
        rows=bytearray()
        for i in [*range(135,165),*range(253,283)]:
            cols=[decode(self.src,p)[0] for p in tables[i][1]]
            assert len(cols)==32 and all(len(s)==100 for s in cols)
            hits=[[y for y,c in enumerate(s) if c&mask] for s in cols for mask in (240,15)]
            rows.extend(min(z,default=100) for z in hits)
            rows.extend(max(z,default=-1)+1 for z in hits)
        bounds=self.add(rows)
        self.asm(f"""
| Scratch after sort. L[u] = 2 * number of samples BEFORE source row u.
| With repeats, count whole runs. For each cut save both source and
| destination offsets. A6, D6, A3 live at $1A6066.
.equ lower,0xffff0900
.equ srcskip,0xffff0980
.equ dstskip,0xffff0a80
.equ rows19,0xffff0b80
.equ funcs,0xffff0b84
clip19:
 cmpi.w #7,d6
 bcs.w native19
 move.w 0xffff40b8,d5
 cmpi.w #25,d5
 bcs.w native19
 cmpi.w #126,d5
 bhi.w native19
 movea.l 264(sp),a1
 cmpi.w #64,18(a1)
 bne.w native19
 cmpi.w #98,20(a1)
 bhi.w native19
 move.w 32(a1),d2
 subi.w #135,d2
 cmpi.w #30,d2
 bcs.s in19
 subi.w #118,d2
 cmpi.w #30,d2
 bcc.w native19
 addi.w #30,d2
in19:
 lsl.w #7,d2
 lea {bounds},a2
 adda.w d2,a2
 cmpa.l #0x1a6080,a0
 beq.s down19
 cmpa.l #0x1a640a,a0
 bne.w native19

| Enlarged. Each visible run consumes exactly one source row.
 lea run19(pc),a4
 move.l a4,funcs
 lea 4(sp),a4
 move.l a4,rows19
 move.w (sp),d5
 subq.w #1,d5
 move.w 2(sp),d7
 lea lower,a5
 moveq #0,d0
 moveq #0,d1
 move.w d7,d3
 bra.s skip19
lead19:
 move.b d0,(a5)+
skip19:
 dbra d3,lead19
 lea srcskip,a1
runloop19:
 move.b d0,(a5)+
 move.w d7,(a1)
 move.w d1,256(a1)
 sub.w (a4)+,d1
 addq.w #1,d7
 addq.l #2,a1
 addq.w #2,d0
 dbra d5,runloop19
 bra.s fill19

| Reduced. Use actual increments, including the first clipped delta.
down19:
 lea shrink19(pc),a4
 move.l a4,funcs
 lea 0xffff418e,a4
 move.l a4,rows19
 lea lower,a5
 lea srcskip,a1
 moveq #0,d0
 moveq #0,d7
 moveq #0,d1
small19:
 move.w d7,(a1)
 move.w d1,256(a1)
 addq.l #2,a1
 addq.w #4,d1
 move.w (a4)+,d3
 add.w d3,d7
 tst.w d0
 bne.s 1f
 addq.w #1,d3
1: subq.w #1,d3
 bmi.s 3f
2: move.b d0,(a5)+
 dbra d3,2b
3: addq.w #2,d0
 dbra d5,small19
fill19:
 cmpa.l #lower+101,a5
 bcc.s ready19
 move.b d0,(a5)+
 bra.s fill19
native19:
 jmp 0xe8f4

ready19:
 movea.l a2,a0
pixel19:
 move.w (a6)+,d0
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
2: lea lower,a5
 move.b (a5,d4.w),d4
 move.b (a5,d5.w),d5
 sub.w d4,d5
 ble.w next19
 lsr.w #1,d5
 subq.w #1,d5
 moveq #0,d2
 bclr #0,d0
 beq.s 3f
 addq.w #8,d2
3: bclr #0,d1
 beq.s 4f
 addq.w #4,d2
4: movea.l 0xffff40ba,a5
 add.w d0,d0
 add.w d1,d1
 movea.l (a5,d0.w),a1
 movea.l (a5,d1.w),a2
 cmpa.l a1,a2
 bne.s 5f
 cmpi.w #8,d2
 beq.s 5f
 addi.w #16,d2
5: lea srcskip,a5
 move.w (a5,d4.w),d7
 adda.w d7,a1
 adda.w d7,a2
 lea 256(a5),a5
 adda.w (a5,d4.w),a3
 movea.l rows19,a4
 adda.w d4,a4
 movea.l funcs,a5
 movea.l (a5,d2.w),a5
 moveq #0,d0
 move.w #240,d2
 moveq #15,d3
 jsr (a5)
next19:
 movea.l 0xffff440e,a3
 addq.l #1,a3
 move.w a3,d0
 andi.w #3,d0
 bne.s 6f
 lea 508(a3),a3
6: move.l a3,0xffff440e
 dbra d6,pixel19
 jmp 0x1a606e
| HH, HL, LH, LL; then shared high, packed, unused, shared low.
| Run kernels entered immediately after the native range setup.
shrink19:
 .long 0x1a6096,0x1a60d8,0x1a6114,0x1a6156
 .long 0x1a61c4,0x1a6192,0,0x1a61e8
run19:
 .long 0x1a663a,0x1a688e,0x1a6adc,0x1a6d30
 .long 0x1a71b6,0x1a6f78,0,0x1a73e4
""")
        self.link(0x1a6066,'clip19')

    def edges(self):
        # The PAN branch (also vertical edges in TILT) already clipped both
        # ends to 0..127. Enter the last N writes. Preserve the conditional
        # colour lookup, parity, transparency, and all non-wall colours.
        assert self.src[0x1ac18e:0x1ac19a].hex()=='1c1112b26000588951cdfff6'
        self.asm("""
 .rept 128
 move.b (a1),d6
 move.b (a2,d6.w),(a1)
 addq.l #4,a1
 .endr
end19:
 rts
edge_line19:
 not.w d5
 lsl.w #3,d5
 jmp end19(pc,d5.w)
""")
        assert self.symbols['end19']+2==self.symbols['edge_line19']
        self.link(0x1ac18e,'edge_line19')

def build(src,dst,variants=()):
    r=Path(src).read_bytes()
    a=Update(r)
    a.direct('--all' in variants)
    a.trim()
    a.edges()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==r[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3:])

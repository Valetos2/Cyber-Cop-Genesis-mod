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

def build(src,dst,variants=()):
    r=Path(src).read_bytes()
    a=Update(r)
    a.direct('--all' in variants)
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==r[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3:])

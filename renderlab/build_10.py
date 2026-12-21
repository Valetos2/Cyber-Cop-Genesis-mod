"""Private render lab: repack LAB09 without moving game code, HUD or SRAM."""
from collections import defaultdict, deque
from pathlib import Path
import hashlib
import struct
import sys
from build_lab import assemble, jump

INPUT = '8ece24f474d2c2456da64c10e59e70a6e346994919b70d5cfe95eea78515403c'
TITLES = {0x3111a:0x29c0, 0x33ada:4096, 0x34adc:0x4a0, 0x34f7c:4096,
          0x190002:0x1200, 0x191202:4096}
VIS = 0x2b0000
TOP = 0x2aefd2
END = 0x3ffffe
# Explicit extension arenas in this exact input only. Never infer that a run
# of blank graphics, a zero word or a sequence of $ff means free space.
BLANKS = (
    (0xeb2b2,0xf0000), (0xf3c10,0xf5000), (0xf53f4,0xf6000),
    (0xfa800,0x100000), (0x178000,0x180000), (0x181400,0x183000),
    (0x186190,0x188000), (0x18c200,0x18d000), (0x18d050,0x18d800),
    (0x18dca0,0x18e000), (0x18e530,0x190000), (0x192222,0x194600),
    (0x194c00,0x196000), (0x19ea00,0x19f000), (0x19f500,0x1a0000),
    (0x1a03c0,0x1a1000), (0x1a16b0,0x1a3000), (0x1a34a0,0x1a4000),
    (0x1a4150,0x1a5000), (0x1a5160,0x1a6000), (0x1a7fa0,0x1a9000),
    (0x1a9200,0x1aa000), (0x1aa370,0x1aaa00), (0x1aaad0,0x1ab000),
    (0x1ab350,0x1ac000), (0x1ad5c0,0x1ae000), (0x1ae160,0x1af000),
    (0x1af780,0x1b0000), (0x1b1e00,0x1d0000), (0x1d0090,0x1d6000),
    (0x1d6160,0x1d7000), (0x1d7a20,0x1d8000), (0x1d8530,0x1e0000),
    (0x1f3cd0,0x1f4000), (0x1f4b60,0x1f5000), (0x1f6d80,0x1f8000),
    (0x1fe940,0x200000),
)


def longs(data, a, n):
    return struct.unpack_from('>%dI' % n, data, a)


def put(r, a, *values):
    struct.pack_into('>%dI' % len(values), r, a, *values)


def fill(a, end):
    assert a%2 == end%2 == 0
    return b''.join(bytes([0x51,k-32])*((min(end,(k+1)<<16)-max(a,k<<16))//2)
                    for k in range(a>>16, ((end-1)>>16)+1))


class Layout:
    def __init__(self, src):
        assert len(src)==0x400000 and hashlib.sha256(src).hexdigest()==INPUT
        self.r = r = bytearray(src)
        assert all(set(src[a:b])=={255} for a,b in BLANKS)
        # LAB04 routes the pair loop to the new scaler, not pair13.
        assert src[0xe8ee:0xe8f4].hex()=='4ef9001a6000'
        assert src[0xe92a:0xe92e].hex()=='2a702000'
        assert hashlib.sha256(src[0x100000:0x178000]).hexdigest()==(
            '79302b5f2bc9e5b7ec27c470809a81fdba46b21b07c3ff8537a8a2efd9ce4432')
        assert src[TOP:VIS]==fill(TOP,VIS) and src[0x3ec452:END]==fill(0x3ec452,END)
        # Retire the unused v13 pointers as well. Keep native table functional.
        put(r,0xe998,0xeb28,0xeb06,0xeac2,0xeae4)
        free = list(BLANKS)+[(a,a+n) for a,n in TITLES.items()]+[
            (0x8eafc,0xeb2b0), (0xf5000,0xf53f4), (0x100000,0x178000),
            (0x22854c,0x24078c), (TOP,END)]
        self.gaps = []
        self.end = TOP
        for a,b in sorted(free):
            assert b>a and (not self.gaps or self.gaps[-1][1]<=a)
            if self.gaps and self.gaps[-1][1]==a:
                self.gaps[-1][1]=b
            else:
                self.gaps.append([a,b])
            r[a:b] = fill(a,b) if a==TOP else b'\xff'*(b-a)
        self.used = 0

    def add(self, data, even=True):
        assert data
        for k,(a,b) in enumerate(self.gaps):
            addr = a+(a&1 if even else 0)
            last = addr+len(data)
            if last<=b:
                self.gaps[k:k+1] = ([[a,addr]] if a<addr else [])+([[last,b]] if last<b else [])
                self.r[addr:last]=data
                self.used += len(data)
                self.end=max(self.end,last)
                return addr
        raise ValueError('no room for %d bytes' % len(data))


def columns(src):
    starts = [0x8eef0+v for v in longs(src,0x24030c,288)]
    assert starts[0]==0x8eef0 and starts[253]==0x22854c
    for i,a in enumerate(starts):
        end = {252:0xeb2b0,287:0x24030c}.get(i) or starts[i+1]
        pairs = 32 if end-a in (3200,864,2400) else 16
        n,extra = divmod(end-a,pairs)
        assert not extra and 0<n<=120
        yield [src[k:k+n] for k in range(a,end,n)]


def compact(strings):
    """Cover substrings, then join paths by longest matching tail and head.
    Keep each column physically contiguous, even across transparent margins.
    """
    items = sorted(set(strings),key=lambda s:(-len(s),s))
    lengths = sorted(set(map(len,items)))
    present = set(items)
    alias = {}
    chunks = []
    for s in items:
        if s in alias:
            continue
        chunks.append(s)
        for n in lengths:
            if n>=len(s):break
            for i in range(len(s)-n+1):
                u = s[i:i+n]
                if u in present:
                    alias.setdefault(u,(s,i))
    starts = {s:s for s in chunks}
    ends = {s:s for s in chunks}
    sizes = {s:len(s) for s in chunks}
    links = {}
    for n in range(max(lengths)-1,0,-1):
        lookup = defaultdict(deque)
        for s in starts:
            if len(s)>n:lookup[s[:n]].append(s)
        for tail in list(ends):
            if len(tail)<=n:continue
            q = lookup.get(tail[-n:])
            if not q:continue
            left = ends[tail]
            if q[0]==left:q.rotate(-1)
            if q[0]==left or sizes[left]+sizes[q[0]]-n>16384:continue
            right = q.popleft()
            last = starts.pop(right)
            ends.pop(tail)
            starts[left] = last
            ends[last] = left
            sizes[left] += sizes.pop(right)-n
            links[tail] = (right,n)
    for s in sorted(starts,key=lambda x:-sizes[x]):
        data = bytearray(s)
        loc = {s:0}
        while s in links:
            s,n=links[s]
            loc[s]=len(data)-n
            data.extend(s[n:])
        yield data,loc
    yield None,alias

def insert(r, first, after, code):
    binary,_ = assemble(first,code+'\n')
    assert first+len(binary)<=after and not len(binary)%2
    r[first:after]=binary+b'\x4e\x71'*((after-first-len(binary))//2)


def frames(src, lay, dense):
    r = lay.r
    start = lay.used
    frames = list(columns(src))
    items = sum(frames,[])
    index = lay.add(bytes(4*len(frames)))
    lookup = {}
    if dense:
        from strips_10 import install, encode
        dic,tab=encode(items)
        base=lay.add(dic,False)
        assert base==0x8eafc  # LAB10 Max dictionary, checked by test_10
        for s,record in sorted(tab.items(),key=lambda x:-len(x[1])):
            lookup[s]=lay.add(record,False)
    else:
        for data,refs in compact(items):
            if data:
                base = lay.add(data,False)
                lookup.update((s,base+i) for s,i in refs.items())
            else:
                lookup.update((s,lookup[t]+i) for s,(t,i) in refs.items())
    # One direct pointer to each pair of source columns. Merge identical frames.
    seen = {}
    for i,cols in enumerate(frames):
        tab = struct.pack('>%dI'%len(cols),*(lookup[s] for s in cols))
        if tab not in seen:seen[tab]=lay.add(tab)
        put(r,index+4*i,seen[tab])
    insert(r,0xe824,0xe842,f"""
 lea {index},a1
 move.w 0x20(a0),d3
 add.w d3,d3
 add.w d3,d3
 movea.l (a1,d3.w),a1
 move.l a1,12(a4)
""")
    # D0/D1 contain EVEN x coordinates; source halves selected earlier via D2.
    for a,b,source in [(0xe892,0xe89e,'12(a4)'),(0xe96c,0xe97a,'0xffff40ba')]:
        insert(r,a,b,f"""
 movea.l {source},a1
 add.w d0,d0
 movea.l (a1,d0.w),a1
""")
    insert(r,0xe90a,0xe91e,"""
 movea.l 0xffff40ba,a5
 add.w d0,d0
 add.w d1,d1
 movea.l (a5,d0.w),a1
 movea.l (a5,d1.w),a2
""")
    if dense:install(lay,base,len(dic))
    print('frames',len(frames),'pairs',len(items),'raw',sum(map(len,items)),
          'packed with tables',lay.used-start,'index',hex(index))
    return index


def title_pack(data):
    # Dynamic programming over words: [] literal; LZ into earlier output;
    # tilemap ramps +1/-1 (mirrored monster); zero/solid fills by reference.
    n = len(data)//2
    w = struct.unpack('>%dH'%n,data)
    cost = [0]*(n+1)
    ops = [None]*n
    for i in reversed(range(n)):
        candidates = [(2+2*j+cost[i+j],-j,j,0) for j in range(1,min(128,n-i)+1)]
        if i+2<n:
            delta = w[i+1]-w[i]
            if delta in (-1,1):
                j=i+2
                while j<n and w[j]==w[j-1]+delta:j+=1
                for m in range(3,j-i+1):
                    candidates.append((4+cost[i+m],-m,(0x4000 if delta==1 else 0x6000)+m-1,w[i]))
            # Find the longest match, permitting overlapping repeats.
            lo,hi = 1,min(n-i,8192)
            offset = 0
            while lo<hi:
                j=(lo+hi+1)//2
                pos = data.rfind(data[2*i:2*(i+j)],0,2*(i+j-1))
                while pos>0 and pos%2:
                    pos=data.rfind(data[2*i:2*(i+j)],0,pos+2*j-1)
                if pos<0:
                    hi=j-1
                else:
                    lo=j
                    offset=pos-2*i
            for m in range(2,lo+1):
                candidates.append((4+cost[i+m],-m,0x8000+m-1,offset&65535))
        cost[i],minus,token,arg = min(candidates)
        ops[i] = (-minus,token,arg)
    out = bytearray()
    i=0
    while i<n:
        count,token,arg=ops[i]
        out.extend(struct.pack('>H',token))
        out.extend(data[2*i:2*(i+count)] if token<0x4000 else struct.pack('>H',arg))
        i+=count
    assert len(out)==cost[0]
    return out+b'\0\0'


def titles(src,lay):
    start=lay.used
    match=''
    streams={}
    for a,n in TITLES.items():
        data=title_pack(src[a:a+n])
        print('title',hex(a),n,'->',len(data))
        streams[a]=lay.add(data)
        match+=f"""
 cmpa.l #{a},a0
 bne.s 1f
 move.l a2,-(sp)
 lea {streams[a]},a2
 bra.w unpack
1:
"""
    # Keep D0..2, A0..1 and caller cleanup identical at the DMA enqueue.
    # No special path for the font, HUD or non-title transfers.
    code=f"""
 lea 0xffff8934,a1
{match}
 jmp 0x2586
unpack:
 movem.l d3-d4/a3,-(sp)
 adda.w d0,a0
 lsr.w #1,d0
 move.w d0,d2
 move.w #-1,d0
next:
 move.w (a2)+,d3
 beq.s done
 bmi.s ref
 cmpi.w #0x4000,d3
 bhs.s ramp
 lsr.w #1,d3
 bcc.s even
 move.w (a2)+,(a1)+
even:
 subq.w #1,d3
 bmi.s next
lit:
 move.l (a2)+,(a1)+
 dbra d3,lit
 bra.s next
ref:
 andi.w #0x7fff,d3
 movea.l a1,a3
 adda.w (a2)+,a3
copy:
 move.w (a3)+,(a1)+
 dbra d3,copy
 bra.s next
ramp:
 move.w (a2)+,d4
 bclr #13,d3
 bclr #14,d3
 btst #5,-4(a2)
 bne.s desc
asc:
 move.w d4,(a1)+
 addq.w #1,d4
 dbra d3,asc
 bra.s next
desc:
 move.w d4,(a1)+
 subq.w #1,d4
 dbra d3,desc
 bra.s next
done:
 movem.l (sp)+,d3-d4/a3
 movea.l (sp)+,a2
 jmp 0x2594
"""
    raw,_=assemble(0x100000,code)
    base=lay.add(raw)
    assert raw==assemble(base,code)[0]
    jump(lay.r,0x2580,base)
    print('all title incl decoder',lay.used-start,'hook',hex(base),'streams',list(map(hex,streams.values())))

def relocate(src,lay):
    r = lay.r
    # R20/R24: masks have fixed strides and a biased pointer. Allocate first
    # to avoid fragmentation; both near and far streams use shared entries.
    mask=lay.add(src[0x3a62be:0x3b7e7e])
    assert 0x3a62be+2268==0x3a6b9a and 0x3b7e7e-0x3a62be==16*4540
    put(r,0x1a5072,mask+2268)
    far=longs(src,0x335d5e,4000)
    far_head=lay.add(bytes(16000))
    put(r,0x1a507c,far_head)
    # The stamp reader adds a signed displacement to the dictionary anchor.
    dic=lay.add(src[0x3b8000:0x3bbfff])
    put(r,0x1ad0fa,dic+16384)
    ptrs=longs(src,0x1b0000,1920)
    order=sorted(set(ptrs)-{0})+[0x3ec451]
    assert len(order)==1089 and order[0]==0x3bbfff
    stamps={0:0}
    for a,b in zip(order,order[1:]):
        stamps[a]=lay.add(src[a:b],False)
    put(r,0x1b0000,*(stamps[a] for a in ptrs))
    # Keep offsets and the two coordinate readers together. The second
    # reference is the LAB distance extension, outside visibility.py.
    old=longs(src,VIS,4000)
    roots=sorted(set(old)-{0})
    header=lay.add(src[VIS:roots[0]])
    for site in [0x1a407e,0x1a40a2,0x1a4106,0x1a5128]:
        v,=longs(src,site,1)
        assert v in (VIS,VIS+16000,VIS+24000)
        put(r,site,header+v-VIS)
    put(r,header+24000,*(header+v-VIS for v in longs(src,VIS+24000,8)))
    dest={0:0}
    for a in roots:dest[a]=lay.add(bytes(32))
    put(r,header,*(dest[a] for a in old))
    assert all(bool(p)==bool(q) for p,q in zip(old,far))
    far_locs={0:0}
    extra={}
    for p in far:
        if not p:continue
        far_locs[p]=lay.add(bytes(32))
        for q in longs(src,p,8):
            if q not in extra:
                stop=q
                while src[stop:stop+2]!=b'\xff\xff':stop+=2
                assert 0x335d5e<q<=stop<0x3a62be
                extra[q]=lay.add(src[q:stop+2])
        put(r,far_locs[p],*(extra[q] for q in longs(src,p,8)))
    put(r,far_head,*(far_locs[p] for p in far))
    print('far cells',len(far_locs)-1,'far lists',len(extra),'mask',hex(mask))
    streams={}
    for a in roots:
        for q in longs(src,a,8):
            if q not in streams:
                stop=src.index(255,q)+1
                assert VIS<q<stop<=0x335d5e
                streams[q]=lay.add(src[q:stop],False)
        put(r,dest[a],*(streams[q] for q in longs(src,a,8)))
    print('stamps',len(stamps)-1,'dictionary',hex(dic),'visibility',hex(header),
          'cells',len(roots),'lists',len(streams))


def build(path,out,mode='fast'):
    assert mode in ('fast','max')
    src=Path(path).read_bytes()
    lay=Layout(src)
    titles(src,lay)
    frames(src,lay,mode=='max')
    relocate(src,lay)
    r=lay.r
    r[0x1f98ce:0x1f98d3]=b'lab10' if mode=='fast' else b'l10mx'
    assert r[0x200000:0x220000]==src[0x200000:0x220000] and r[END:]==src[END:]
    assert r[lay.end:END]==fill(lay.end&~1,END)[lay.end&1:]
    print('payload ends at',hex(lay.end),'free',END-lay.end,'lower gaps',
          sum(b-a for a,b in lay.gaps if b<=lay.end))
    struct.pack_into('>H',r,398,sum(v for v, in struct.iter_unpack('>H',r[512:])) & 65535)
    print(out,hashlib.sha256(r).hexdigest())
    Path(out).write_bytes(r)


if __name__=='__main__':
    build(*sys.argv[1:])

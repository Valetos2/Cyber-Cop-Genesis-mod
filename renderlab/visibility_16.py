"""38t15 offline study: no changes to the cartridge. Run with private ROM."""
import struct,sys,hashlib
from pathlib import Path
import numpy as np
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_MEM_READ
from unicorn.m68k_const import UC_CPU_M68K_M68000,UC_M68K_REG_PC,UC_M68K_REG_A7,UC_M68K_REG_SR
from build_lab import F

def floors(rom,with_actors=False):
    assert hashlib.sha256(rom).hexdigest() in (
        "d5cb59ab13e6cc065a86b48fe0d91e985965df2ce8310ad5f0bd9dfc69be018c", # 38t32
        "dc8e8247869106453889e6736680ed47be5a851e4d34337bd72a0c3751e56f8c", # 38t31
        "a8dde913e1cfa0841058729692126921a385209c68e51e9070fda6222a8103cd", # 38t30
        '3c384edb4d4cb06c4c66c8eae35f4f8324fa5dc77d2419a44833b5da861530f3', # 38t29 checks
        'cae112279e8ceeb98fc49423d9efd0ece2eb0d95dee3e844f80c77f4832c299c', # 38t28 checks
        '31ac7b2563fb194479e5ef63115ee832f3b95a61bf5a69754c50617e9fc69262', # 38t27 checks
        '45917243a1cc80f1d55f774b401eaf002cdd0611986fd201e93a6c966a7c2b28', # 38t26 checks
        '3a1b30dc9b2f6b3e233f10ab55791e9b7a848ec71730edf6b37bc70a5505d15c', # 38t25 checks
        'f28a228dad6cb01fb6efabb58ec7cb0f9f6c8e271f7265df5f3087cda45b9a2a', # 38t24 controls
        '88c8a9e7e2c2719ac085b6dd2a1ebca8283ec4fad9e336ced46d38ebb4de9f57',
        'e7398e642917857874b121b032ae808b1d48521fa92668af4bf129bf8dc90de0')
    for c in range(2):
        for f in range(16):
            u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
            u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
            for a,n in ((0,0x400000),(0xffff0000,65536),(0xa00000,0x20000),(0xc00000,65536)):
                u.mem_map(a,n)
            u.mem_write(0,rom)
            u.reg_write(UC_M68K_REG_SR,0x2700)
            u.hook_add(UC_HOOK_MEM_READ,lambda uc,*args:uc.mem_write(0xa11100,b'\0\0'),begin=0xa11100,end=0xa11100)
            for addr in [0x6e98,0x6e86,0x6738,0x150d8]:
                u.mem_write(addr,b'\x4e\x75')
            u.mem_write(F['CAMP'],c.to_bytes(2,'big'))
            for addr in (0x2360,0x2944,0x4832):
                if addr==0x4832:u.mem_write(0xffff2606,f.to_bytes(2,'big'))
                u.reg_write(UC_M68K_REG_A7,0xfffffe00)
                u.mem_write(0xfffffe00,(0x1efff0).to_bytes(4,'big'))
                u.emu_start(addr,0x1efff0,count=3000000)
                assert u.reg_read(UC_M68K_REG_PC)==0x1efff0
            row=(c,f,bytes(u.mem_read(0xffff305a,4000)))
            yield row+(bytes(u.mem_read(0xffff4468,86*33)),) if with_actors else row

def offsets(rom):
    # Multiplicity over 64 sectors for the exact streams used by 38t15.
    weights=np.zeros((8001,5),np.uint8)
    def stream(tab,k,step):
        p=struct.unpack_from('>I',rom,tab+4*k)[0]
        while rom[p:p+2]!=b'\x7f\xff':
            off,t=struct.unpack_from('>hb',rom,p)
            dy=(off-(t+(1 if rom[p+3]>=128 else 0)))//80
            dx=off-80*dy
            assert -38<=dx<=38 and -38<=dy<=38
            yield off
            p+=step
    for sector in range(64):
        near=set(stream(0x2edd9e,((sector+4)&63)//8,4))
        mid=set(stream(0x2edd9e,8+sector,4))
        far=set(stream(0x2edd9e,72+sector,4))
        a=set(stream(0x30bb66,sector,6))
        b=set(stream(0x30bb66,sector+64,6))
        assert not near&(mid|far|a|b) and not (far&a or far&b or a&b)
        for i,s in enumerate((near,near|mid,near|far,near|far|a,near|far|a|b)):
            weights[np.array(list(s))+4000,i]+=1
    return weights

def slices(off):
    x=(off+40)%80-40
    y=(off-x)//80
    side=abs(x)>abs(y)
    c,d=(x,y) if side else (y,x)
    n=abs(c)
    cuts=[]
    for k in range(1,n-1):  # preserve one cell behind a barrier
        m=k if c>0 else -k
        l,h=sorted(((2*k-1)*d,(2*k+1)*d))
        cuts.append(tuple(m+80*t if side else t+80*m
                         for t in range(l//(2*n),1-(-h//(2*n)))))
    return sorted(cuts,key=len)

def mask(raw):
    return int.from_bytes(np.packbits(raw,bitorder='little').tobytes(),'little')

def geometry(weights):
    # 4000 origins per Python int. Suppress row wrap-around.
    ids=np.arange(4000)
    for k in np.flatnonzero(weights.max(1)):
        off=int(k)-4000
        dx=(off+40)%80-40
        bound=mask((ids%80+dx>=0)&(ids%80+dx<80))
        yield off,slices(off),bound

def visible(grid,geom):
    a=grid==129
    origins=mask(~a)
    def shifts(bits):
        return {d:bits>>d if d>=0 else bits<<-d for d in range(-3100,3101)}
    shifted=shifts(mask(a))
    blocks=shifted  # only static masonry may block; doors can open
    out=[bytearray(),bytearray()]
    for off,cuts,valid in geom:
        keep=shifted[off]&origins&valid
        for i,cut in enumerate(cuts):
            if i==2:out[0].extend(keep.to_bytes(500,'little'))
            barrier=blocks[cut[0]]
            for d in cut[1:]:barrier&=blocks[d]
            keep&=~barrier
            if not keep and i>=2:break
        if len(cuts)<=2:out[0].extend(keep.to_bytes(500,'little'))
        out[1].extend(keep.to_bytes(500,'little'))
    for data in out:
        bits=np.unpackbits(np.frombuffer(data,'u1'),bitorder='little').reshape(len(geom),4000)
        i,j=np.nonzero(bits)
        dest=j+np.array([t[0] for t in geom])[i]
        assert a[dest].all()
        yield j,dest

def groups(kind):
    y,x=divmod(np.arange(4000),80)
    if kind=='cell':return np.arange(4000)
    return (y//kind)*((80+kind-1)//kind)+x//kind


def rooms(grid):
    # Split free space into rectangles, stopping at doors and masonry.
    zones=np.full(4000,-1,int)
    occupied=np.isin(grid,[129,132,196])
    k=0
    for i in np.flatnonzero(~(grid==129)):
        if zones[i]>=0:continue
        w,h=1,1
        if not occupied[i]:
            while i%80+w<80 and not occupied[i+w] and zones[i+w]<0:w+=1
            while i//80+h<50:
                s=slice(i+80*h,i+80*h+w)
                if occupied[s].any() or (zones[s]>=0).any():break
                h+=1
        for line in range(h):zones[i+line*80:i+line*80+w]=k
        k+=1
    zones[zones<0]=k
    return zones

def poolsize(r):
    # floor-local row dictionary with 16-bit word offsets
    codes=set(map(bytes,r))
    return len(codes)*((r.shape[1]+1)&~1)+len(r)*2

def pack(r):
    # Independent byte row RLE, 16-bit word offsets, duplicate reuse.
    # Run of 1..128 zeros: run-1. Raw 1..128 bytes: 127+length, payload.
    # Build only in memory. Confirm every decoded row against its mask.
    import re
    def raw(b):
        for i in range(0,len(b),128):
            s=b[i:i+128]
            data.append(127+len(s))
            data.extend(s)
    data=bytearray(2*len(r))
    cache={}
    for i,row in enumerate(map(bytes,r)):
        if row not in cache:
            cache[row]=len(data)//2
            pos=0
            for z in re.finditer(b'\x00{2,128}',row):
                raw(row[pos:z.start()])
                data.append(z.end()-z.start()-1)
                pos=z.end()
            raw(row[pos:])
            if len(data)&1:data.append(0)
        struct.pack_into('>H',data,2*i,cache[row])
    for i,row in enumerate(map(bytes,r)):
        p=2*struct.unpack_from('>H',data,2*i)[0]
        out=bytearray()
        while len(out)<len(row):
            h=data[p]
            p+=1
            if h<128:out.extend(bytes(h+1))
            else:
                out.extend(data[p:p+h-127])
                p+=h-127
        assert out==row
    return bytes(data)

def analyze(grid,geom,weight):
    walls=np.flatnonzero(grid==129)
    slots=np.zeros(4000,int)
    slots[walls]=np.arange(len(walls))
    origin,target=visible(grid,geom)
    a,b=origin
    x,y=target
    j=slots[b]
    assert len(a)>=len(x)
    w=weight[b-a+4000]
    totals=w.sum(0,dtype=np.int64)
    def score(bits):
        selected=np.bincount(b[bits]-a[bits]+4000,minlength=8001)
        return selected@weight
    yield 'live',0,totals
    # Fixed-length masks with no decompression. Dense wall slots variant
    # needs a 16-bit wall index for each map coordinate per floor.
    for n in ('cell',2,4,8,'room'):
        g=rooms(grid) if n=='room' else groups(n)
        lut=8000 if n=='room' else 0
        k=g.max()+1
        table=np.zeros((k,len(walls)),bool)
        table[g[x],slots[y]]=True
        costs=score(table[g[a],j])
        packed=np.packbits(table,axis=1)
        assert np.all(costs<=totals)
        yield f'{n}:wall',packed.size+8000+lut,costs
        if n=='cell':
            import zlib
            raw=packed.tobytes()
            yield 'cell:zip',len(zlib.compress(raw,6))+8000,costs
            yield 'cell:delta',len(zlib.compress((packed^np.roll(packed,1,axis=0)).tobytes(),6))+8000,costs
            yield 'cell:unique',len(set(map(bytes,packed)))*packed.shape[1]+16000,costs
        # Absolute cell address as bit index, no wall-slot lookup.
        yield f'{n}:full',k*500+lut,costs
        if n=='cell':continue
        for m in ((2,3,4,8) if n==4 else (2,4,8)):
            t=groups(m)
            q=t.max()+1
            r=np.zeros((k,q),bool)
            r[g[x],t[y]]=True
            assert np.all(r[g[x],t[y]])
            costs=score(r[g[a],t[b]])
            yield f'{n}:{m}',k*((q+7)//8)+lut,costs
            if (n,m) in [(2,2),(2,4),(4,2),(4,4),(4,3),('room',4)]:
                packed=np.packbits(r,axis=1)
                yield f'{n}:{m}:pool',poolsize(packed)+lut,costs
                rle=len(pack(packed))
                assert rle<=131072
                yield f'{n}:{m}:rle',rle+lut,costs

def study(rom):
    weight=offsets(rom)
    geom=list(geometry(weight))
    sums={}
    observers=0
    for c,f,data in floors(rom):
        grid=np.frombuffer(data,'u1')
        observers+=int((grid!=129).sum())
        for name,size,calls in analyze(grid,geom,weight):
            if name not in sums:sums[name]=np.zeros(6,np.int64)
            sums[name]+=np.array([size,*calls])
        if f==15:print('campaign',c,'finished',flush=True)
    for k,v in sums.items():
        print(k,v[0],*(round(float(x),2) for x in 100*(1-v[1:]/sums['live'][1:])))
    print('base',sums['live'],'observer cells',observers)
if __name__=='__main__':study(Path(sys.argv[1]).read_bytes())

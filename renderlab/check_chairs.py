"""Host-side sprite reuse experiment. Usage: python check_chairs.py RL07.bin lab2.ram
Replays the LAB04 route via Unicorn. No patch. 4bpp cache size is modeled.
"""
import collections, sys, struct
from pathlib import Path
from probe import Replay
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0
import numpy as np
def poses():
    for z in range(2688,6144,16):
        yield 'walk',(3712,z,0,0,3)
    for yaw in range(0,1024,4):
        yield 'turn',(3712,4704,yaw,40,3)
    from random import Random
    from arena import layout,at
    grid=layout()
    rng=Random(437)
    for _ in range(1600):
        while True:
            x,z=rng.randrange(7,22),rng.randrange(9,27)
            if not grid[at(x,z)]:
                break
        yield 'sample',(x*256+rng.randrange(64,193),z*256+rng.randrange(64,193),2*rng.randrange(512),rng.choice([0,40,-40]),rng.randrange(4))

def scaled(rom,key):
    # Reconstruct the entire image in isolation, including the native extra
    # row: DBRA executes h+1 writes. Zero nibbles do not touch the target.
    idx,sw,sh,pw,ph,stride=key
    src=0x8eef0+struct.unpack_from('>I',rom,0x24030c+4*idx)[0]
    row=(np.arange(ph+1)*((sh<<8)//ph))>>8
    col=(np.arange(pw)*((sw<<8)//pw))>>8
    off=np.frombuffer(rom,dtype='>u2',offset=stride,count=sw//2).astype(int)
    byte=np.frombuffer(rom,dtype='u1')[src+off[col//2][None,:]+row[:,None]]
    return ((byte>>((1-(col&1))*4))&15).astype('u1')

def check(path,snapshot):
    r=Replay(path,snapshot)
    rom=Path(path).read_bytes()
    pending=[]
    def on(u,pc,size,user):
        if pc!=0xe81c:
            if pending:
                expected=pending.pop()
                actual=bytes(u.mem_read(0xffff8934,12288))
                assert expected==actual,(group,args,[(i,a,b) for i,(a,b) in enumerate(zip(expected,actual)) if a!=b][:6])
            return
        a=u.reg_read(UC_M68K_REG_A0)&65535
        key=tuple(r.rd(a+i) for i in [32,18,20,22,24])+(r.rd(a+78,4),)
        if not 175<=key[0]<=182:
            return
        l,t,x,y,w,h=[r.rd(0x40ae+i) for i in range(0,12,2)]
        stats['chair']+=1
        stats['over32']+=int(key[3]>32)
        assert not pending
        if key in seen:
            stats['repeat']+=1
            if (x,y,w,h) not in seen[key]:
                stats['different_crop']+=1
            if (x,y,w,h) in seen[key]:
                stats['crop']+=1
                stats['parity']+=int((l&1) in seen[key][x,y,w,h])
            if (0,0,key[3],key[4]) in seen[key]:stats['full_first']+=1
        seen.setdefault(key,{}).setdefault((x,y,w,h),set()).add(l&1)
        if key in cache:
            stats['hit']+=1
            stats['hitEarlierFrame']+=int(key not in seen_before)
            cache.move_to_end(key)
            sprite=cache[key]
        else:
            sprite=scaled(rom,key)
            n=(sprite.size+1)//2+8
            if n<=budget and (x,y,w,h)==(0,0,key[3],key[4]):
                while stats['mem']+n>budget:
                    stats['mem']-=(cache.popitem(last=False)[1].size+1)//2+8
                cache[key]=sprite
                stats['mem']+=n
                stats['insert']+=1
        seen_before.add(key)
        s=sprite[y:y+h+1,x:x+w]
        dst=np.frombuffer(u.mem_read(0xffff8934,12288),dtype='u1').copy()
        X=np.arange(l,l+w)
        Y=np.arange(127-t,127-t+h+1)
        assert Y[-1]<128 and X[-1]<192,(key,l,t,x,y,w,h)
        ix=(X//8)*512+(X%8)//2+4*Y[:,None]
        for parity,shift in ((0,4),(1,0)):
            mask=(s!=0)&(X%2==parity)
            index=ix[mask]
            dst[index]=(dst[index]&(255^(15<<shift)))|(s[mask]<<shift)
        pending.append(dst.tobytes())
    for pc in (0xe81c,0xe996,0x1a606c):
        r.u.hook_add(UC_HOOK_CODE,on,begin=pc,end=pc)
    last=None
    for group,args in poses():
        if group!=last:
            if last:print(last,dict(stats))
            last=group
            stats=collections.Counter()
            cache=collections.OrderedDict()
        budget=2048 if group!='sample' else 0
        seen={}
        seen_before=set()
        r.scene(3,*args,reach=16)
        assert not pending
    print(group,dict(stats))

if __name__=='__main__':check(*sys.argv[1:])

"""Independent 39t04 target for G. Leave CPU selection, depth and doors intact.
At the draw dispatcher start with black and suppress non-wall drawing only.
Use a second, unmodified pass for whole-scene comparisons.
"""
from scene_data import *
from unicorn.m68k_const import UC_M68K_REG_PC
from struct import pack
import time, csv

class Walls:
    def __init__(self,cart,lit=False):
        self.md=Renderer(cart)
        def start(u,pc,size,user):
            if not lit:u.mem_write(BASE+0x8934,bytes(12288))
            # Filter before the distance dispatcher. The far-object path
            # draws directly, so skipping just the final JSR misses it.
            end=int.from_bytes(u.mem_read(BASE+0x4fd4,4),'big')
            slots=u.mem_read(BASE+0x4fd8,end-(BASE+0x4fd8))
            keep=bytearray()
            for i in range(0,len(slots),4):
                ptr=int.from_bytes(slots[i:i+4],'big')
                if u.mem_read(ptr+2,2)==b'\0\1':keep.extend(slots[i:i+4])
            if keep:u.mem_write(BASE+0x4fd8,bytes(keep))
            u.mem_write(BASE+0x4fd4,pack('>I',BASE+0x4fd8+len(keep)))
        self.md.cpu.hook_add(UC_HOOK_CODE,start,begin=0x3dcd40,end=0x3dcd40)

    def test(self,d):
        a=self.md.frame(d)
        walls=[]
        for i in range(0x4fda,word(a,0x4fd6),4):
            k=word(a,i)
            if word(a,k+2)!=1:continue
            bits=sum(1<<j for j in range(4) if word(a,k+14+8*j)<32768)
            walls.append((*a[k+40:k+44],word(a,k),bits,int(word(a,k+6)==0xe3b4)))
        return a,walls

def route(kind):
    if kind in ('walk','motion'):
        for k in range(449):yield 7398+k*16,10006,246
    elif kind=='turn':
        for a in range(0,1024,2):yield 7398,10006,a
    elif kind=='axis':
        for k in range(449):yield 7398+k*16,10006,256
    elif kind=='reverse':
        for k in range(449):yield 7398+k*16,10006,768
    elif kind=='tour':
        for k in range(1152):
            dx=k if k<448 else 448 if k<576 else 1024-k if k<1024 else 0
            rot=0 if k<448 else k-448 if k<576 else 128 if k<1024 else k-896
            yield 7398+dx*16,10006,(246+4*rot)&1023
    elif kind=='probe':
        # Independently scattered positions over the whole controllable strip.
        for k in range(1536):
            m=((k+1)*2654435761)&0xffffffff
            yield 7398+((m>>16)*7169>>16),9728+((m&65535)*768>>16),(m^(m>>11))&1022
    elif kind=='cross':
        for k in range(512):yield 7398+(k*2543%7169),10006+((k*137)%540-200),k*2
    else:raise ValueError(kind)

def view(data,x,z,ang):
    d=pose(data,x,z,ang,pitch=-1)
    return d

def run(cart,save,out,kind,full,lit=False):
    assert __debug__ and digest(cart)==MD and digest(save)==SAVE
    data=save[9336:9336+65536]
    out.mkdir(exist_ok=True,parents=True)
    renderer=Walls(cart,lit=lit)
    if full:other=Renderer(cart)
    start=time.time()
    with (out/(kind+'.ref')).open('wb') as f,(out/(kind+'.csv')).open('w',newline='') as cf:
        log=csv.writer(cf)
        log.writerow('k x z yaw total visible wall_sha depth_sha'.split())
        for k,(x,z,ang) in enumerate(route(kind)):
            d=view(data,x,z,ang)
            if kind=='motion':
                # Shift the first slime in a fresh starting state. The MD
                # renderer still advances it and evaluates contact normally.
                pos=0x4aca
                assert word(d,pos+2)==0x8114 and word(d,pos+12)==10021
                d=bytearray(d)
                offset=128-2*abs(k%128-64)
                d[pos+12:pos+14]=pack(">H",10021+offset)
                d=bytes(d)
            a,rows=renderer.test(d)
            v=planar(a[0x8934:0xb934])
            depth=a[0x40ce:0x418e]
            log.writerow([k,x,z,ang,len(rows),sum(r[-1] for r in rows),digest(v),digest(depth)])
            f.write(pack('>4H',x,z,ang,len(rows)))
            for row in rows:f.write(pack('>4BH2B',*row))
            f.write(v+depth)
            if full:
                original=other.frame(d)
                assert a[0x40ce:0x418e]==original[0x40ce:0x418e]
                f.write(planar(original[0x8934:0xb934]))
    print(kind,k+1,round(time.time()-start,1),digest((out/(kind+'.ref')).read_bytes()),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('md',type=Path)
    p.add_argument('save',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('routes',nargs='+')
    p.add_argument('--full',action='store_true')
    p.add_argument('--lit',action='store_true',help='keep the MD background and lamps under the walls')
    a=p.parse_args()
    for kind in a.routes:run(a.md.read_bytes(),a.save.read_bytes(),a.out,kind,a.full,a.lit)

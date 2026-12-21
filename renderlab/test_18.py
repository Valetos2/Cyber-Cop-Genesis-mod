"""CPU regression checks: 18.bin 18-visual-reference.bin GS0.ram [16.bin samples]."""
from pathlib import Path
import struct,sys,random
from test_14 import draw
from probe import Replay

def queue(s):
    end=s.rd(0x4fd4,4)-0xffff0000
    return bytes(s.u.mem_read(0xffff4fd8,end-0x4fd8))

def sorting(rom,ram):
    s=Replay(rom,ram)
    rng=random.Random(18)
    for n in (0,1,7,13,14,15,33,66,100,131,132,144):
        for kind in range(6):
            keys=[rng.randrange(-32768,32768),0,rng.randrange(0,0x2000),rng.randrange(-4,5)]
            values=[[rng.randrange(-32768,32768) for _ in range(n)],
                    [rng.choice(keys) for _ in range(n)],list(range(n)),list(range(n))[::-1],
                    [0]*n,[rng.randrange(0x1800,0x1900) for _ in range(n)]][kind]
            s.u.mem_write(0xffff0000,s.ram)
            s.write(0x4fd4,0xffff4fd8+4*n,4)
            for i,k in enumerate(values):
                s.write(0x6000+2*i,k)
                s.write(0x4fd8+4*i,0xffff6000+2*i,4)
            s.run(0x3eb0)
            expected=sorted(range(n),key=lambda j:-values[j])
            assert queue(s)==b''.join(struct.pack('>I',0xffff6000+2*i) for i in expected),(n,kind)
            assert bytes(s.u.mem_read(0xffff0e00,256))==s.ram[0xe00:0xf00]
    print('72 stable queue cases')

def maps(cart,reference,ram,v16,count=32):
    from visibility_16 import floors
    rng=random.Random(1801)
    old,now=Replay(reference,ram),Replay(cart,ram)
    base=bytearray(old.ram)
    base[0x1ba0:0x1ba2]=b'\xff\xff'
    base[0x26c:0x26e]=bytes(2)
    base[0x284e:0x2850]=b'\x02\x22'
    total=0
    for c,f,grid in floors(Path(v16).read_bytes()):
        data=bytearray(base)
        struct.pack_into('>H',data,0x800,c)
        struct.pack_into('>H',data,0x2606,f)
        data[0x305a:0x305a+4000]=bytes(k if k==129 else 0 for k in grid)
        old.ram=now.ram=bytes(data)
        clear=[a for a,t in enumerate(grid) if t!=129 and 0<a//80<49 and 0<a%80<79]
        for j in range(count):
            n=rng.choice(clear)
            x,z=(n%80)*256+rng.randrange(1,256),(49-n//80)*256+rng.randrange(1,256)
            yaw=rng.randrange(512)*2
            pitch=rng.choice((-75,-32,0,20,68))
            r=(16,20,24,28,32,24,28,32)[j%8]
            params=(2+(j//4+j)%2,x,z,yaw,pitch,r)
            a=draw(old,*params)
            b=draw(now,*params)
            assert a==b,(c,f,j,params,sum(x!=y for x,y in zip(a,b)),old.rd(0x5724,4),now.rd(0x5724,4))
            assert now.rd(0x5724,4)<=0xffff6bc8 and now.rd(0x4fd4,4)<=0xffff51e8
            total+=1
    print('paired world buffers',total)

if __name__=='__main__':
    sorting(sys.argv[1],sys.argv[3])
    if len(sys.argv)>4:maps(*sys.argv[1:5],int(sys.argv[5]) if len(sys.argv)>5 else 32)

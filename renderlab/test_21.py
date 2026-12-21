"""Private inputs: test_21.py 38t20.bin 38t21.bin mission5f.ram gs1.ram"""
from pathlib import Path
import sys
import numpy as np
from probe import Replay
from test_14 import draw
from test_20 import palettes
from check_seams import pixels

RANGES=(16,20,24,28,32)
ANGLES=((2,0),(3,-36),(3,24))

def contrast(s,buf,args):
    frames=[]
    pal=np.frombuffer(buf[0x284c:0x286c],'>u2')
    for off in (255,0):
        buf[0x108]=off
        s.ram=bytes(buf)
        frames.append(pal[pixels(draw(s,*args))])
    return np.flatnonzero((frames[0]!=frames[1]).any(axis=0))

def corridor(s,base):
    buf=bytearray(base)
    buf[0xf16]=buf[0x107]=buf[0x120]=0
    results=[]
    for mode,pitch in ANGLES:
        ends=[]
        for r in RANGES:
            cols=contrast(s,buf,(mode,0x680,0x2680,256,pitch,r))
            ends.append((max(cols[cols<96]),min(cols[cols>=96])))
        results.append(np.asarray(ends))
    return np.array(results)

def block(s,base,rom):
    b=bytearray(base)
    # Isolate a single face and bypass static PVS as for a changed floor.
    b[0x1ba0:0x1ba2]=(int.from_bytes(b[0x2606:0x2608],'big')<<12).to_bytes(2,'big')
    b[0x305a:0x305a+4000]=bytes(4000)
    b[0x305a+8*80+40]=129
    b[0x26c:0x26e]=bytes(2)
    b[0x4468:0x4f7e]=bytes(0x916)
    b[0x6bc8:0x6bcc]=(0xffff6bcc).to_bytes(4,'big')
    n=0
    colors=sorted(set(palettes(rom)))
    for i,pal in enumerate(colors):
        b[0x284c:0x286c]=pal
        for style in range(5):
            b[0x120]=style%4
            b[0x107]=255 if style==4 else 0
            b[0xf16]=255 if i%2 else 0
            for j,r in enumerate(RANGES):
                mode,pitch=ANGLES[(i+j+style)%3]
                for offset in (-1.25,-0.75,1.25):
                    z=int((41-r-offset)*256)
                    cols=contrast(s,b,(mode,40*256+128,z,0,pitch,r))
                    wall=pixels(bytes(s.u.mem_read(0xffff8934,12288)))[:,96].any()
                    assert wall==(offset<(-1 if r==16 else 0)),(r,offset,wall)
                    assert bool(cols.size)==wall,(pal.hex(),r,offset,pitch,style,cols)
                    n+=1
    print('isolated face: %d cases, %d distinct normal palettes'%(n,len(colors)))

def check(old,new,mission,combat):
    a,b=Replay(old,mission),Replay(new,mission)
    base=a.ram
    before,after=corridor(a,base),corridor(b,base)
    print('Mission 5F PAN, both sides',before[0].tolist(),'->',after[0].tolist())
    assert np.all(np.diff(after[:,:,0],axis=1)>0)
    assert np.all(np.diff(after[:,:,1],axis=1)<0)
    assert np.all(before[:,2:]==before[:,1:2])
    rom=Path(new).read_bytes()
    block(b,base,rom)
    n=exact=0
    for i,pal in enumerate(palettes(rom)+[rom[k:k+32] for k in (0x5202,0x5232,0x5262,0x5292)]):
        buf=bytearray(Path(combat).read_bytes() if i%2 else base)
        pos=(0x2c93,0xec6,1008) if i%2 else (0x680,0x2680,256)
        buf[0x284c:0x286c]=pal
        for j,(h,v) in enumerate(((255,255),(255,0),(0,255),(0,0))):
            buf[0x108],buf[0xf16]=h,v
            buf[0x120]=(i+j)%4
            buf[0x107]=255 if i%5==1 else 0
            m,p=ANGLES[(i+j)%3]
            args=(m,*pos,p,RANGES[(i+j)%5])
            a.ram=b.ram=bytes(buf)
            left,right=draw(a,*args),draw(b,*args)
            for k,size in ((0x23b2,160),(0x2d40,512),(0x40ce,192),(0x4fd4,532),(0x284c,32)):
                addr=0xffff0000+k
                assert a.u.mem_read(addr,size)==b.u.mem_read(addr,size),(hex(k),i,j)
            n+=1
            if h:
                assert left==right,(i,j)
                exact+=1
    print(n,'paired renders;',exact,'byte-identical when horizontal stripe disabled')

if __name__=='__main__':check(*sys.argv[1:])

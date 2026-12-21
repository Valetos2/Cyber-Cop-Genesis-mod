"""Private CPU comparisons. 18.bin 19.bin 13.bin 64k.ram [stress count]."""
import sys,random
from pathlib import Path
from probe import Replay
from check_scale import draw,formats
from build_19 import decode,catalog
from build_10 import columns

def compare(before,after,source,capture,n=64):
    a,b=(Path(p).read_bytes() for p in (before,after))
    ref=Path(source).read_bytes()
    # Full source including padding, using the old layout as an independent oracle.
    frames=catalog(b)
    direct=set()
    size=0
    for i,((_,rr),(_,ss),cc) in enumerate(zip(catalog(a),frames,columns(ref),strict=True)):
        for p,q,col in zip(rr,ss,cc,strict=True):
            assert decode(a,p)[0]==col
            if b[q:q+len(col)]==col:direct.add(i)
            else:assert decode(b,q)[0]==col
            size+=len(col)
    assert size==475520
    print('source bytes',size,'direct frames',len(direct),flush=True)
    old,new=(Replay(p,capture) for p in (before,after))
    rng=random.Random(3819)
    bg=rng.randbytes(12288)
    total=0
    active=0
    for desc in formats(ref):
        i,w,h,_=desc
        rects=[(96,64,w//2,max(4,h//2)),(97,64,w,h),(96,64,w*2,h*2),
               (97,65,w*2+1,h*2+1),(9,109,w*3,h*3),(180,11,w*3+1,h*3),
               (96,64,4,4),(96,64,11,12),(97,64,12,24),(96,64,13,35),
               (96,64,197,320),(3,4,41,127),(190,119,20,128)]
        if 135<=i<=164 or 253<=i<=282:
            for j in range(n):
                y=rng.choice([23,24,25,26,28,97,98,99,100,126,127,128,129,rng.randrange(16,360)])
                x=max(4,round(y*64/98)+rng.randrange(-2,3))
                rects.append((rng.choice([0,5,96,97,154,190,rng.randrange(192)]),
                              rng.choice([1,37,64,97,126,rng.randrange(128)]),x,y))
        for rect in rects:
            left,aim=draw(old,desc,rect,bg)
            right,target=draw(new,desc,rect,bg)
            assert left==right and aim==target,(desc,rect,aim,target)
            assert right[:4]==b'BEGN' and right[-4:]==b'END!'
            assert new.u.mem_read(0xffff0b88,0x378)==new.ram[0xb88:0xf00]
            total+=1
            if right[4:-4]!=bg:active+=1
    print(total,'draws / all 288 sprite slots: identical buffers and targeting entries;',active,'visible')
if __name__=='__main__':compare(*sys.argv[1:5],int(sys.argv[5]) if len(sys.argv)>5 else 64)

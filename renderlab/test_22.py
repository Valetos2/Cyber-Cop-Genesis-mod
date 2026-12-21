"""38t22 safety checks. Input: 21.bin 22.bin 13.bin GS1.ram [pairs, default 6000]."""
import sys,struct,random
from pathlib import Path
from unicorn import UC_HOOK_CODE
from probe import Replay
from build_22 import Update,POSES
from test_14 import draw
from check_scale import formats,draw as single

def scene(s,buf):
    s.u.mem_write(0xffff0000,bytes(buf))
    s.run(0xcf72)
    # Include both sentinels, target list, depth, dispatch entries and actors.
    return tuple(bytes(s.u.mem_read(0xffff0000+k,n)) for k,n in
                 [(0x8930,12296),(0x23b2,160),(0x40ce,192),(0x440e,4),(0x4468,0xda0)])

def test(old,new,desc_source,ram,n=6000):
    a,b=Replay(old,ram),Replay(new,ram)
    build=Update(Path(old).read_bytes())
    build.install()
    assert build.r[512:]==Path(new).read_bytes()[512:]
    # Only BCS after the second endpoint test can bypass draw22 here.
    skip=[0]
    pending=[False]
    def decision(u,pc,size,user):
        if user=='next22' and pending[0]:skip[0]+=1
        pending[0]=(user=='covered_test22')
    for tag in ('covered_test22','draw22','next22'):
        addr=build.symbols[tag]
        b.u.hook_add(UC_HOOK_CODE,decision,tag,begin=addr,end=addr)
    before=draw(a,2,0x2c93,0xec6,1008,-1,24)
    assert before==draw(b,2,0x2c93,0xec6,1008,-1,24)
    print('GS1 skipped pairs',skip[0],flush=True)
    assert skip[0]>0
    rng=random.Random(3822)
    bg=rng.randbytes(12288)
    total=0
    for desc in formats(Path(desc_source).read_bytes()):
        i,w,h,_=desc
        rects=[(96,64,w//2,max(4,h//2)),(97,64,w,h),(96,64,w*2,h*2),
               (97,65,w*2+1,h*2+1),(9,109,w*3,h*3),(180,11,w*3+1,h*3),
               (96,64,4,4),(96,64,11,12),(97,64,12,24),(96,64,13,35),
               (96,64,197,320),(3,4,41,127),(190,119,20,128)]
        if i in POSES:
            for j in range(100):
                y=rng.choice([23,24,25,26,28,97,98,99,100,126,127,128,129,rng.randrange(16,360)])
                x=max(4,round(y*64/98)+rng.randrange(-2,3))
                rects.append((rng.randrange(192),rng.randrange(128),x,y))
        for rect in rects:
            left,aim=single(a,desc,rect,bg)
            right,target=single(b,desc,rect,bg)
            assert left==right and aim==target and left[:4]==b'BEGN' and left[-4:]==b'END!',(i,rect)
            total+=1
    print('single draws and targets',total,flush=True)
    data=bytearray(a.ram)
    data[0x8930:0xb938]=b'BEGN'+bg+b'END!'
    def obj(p,z,index,x,y,w,h):
        data[p:p+86]=bytes(86)
        struct.pack_into('>HHI',data,p,z,0x811a,0xe6e0)
        struct.pack_into('>hhHHHH',data,p+14,x,y,64,98,w,h)
        struct.pack_into('>H',data,p+32,index)
        struct.pack_into('>I',data,p+78,0xf3fc)
    struct.pack_into('>III',data,0x4fd4,0xffff4fe0,0xffff4468,0xffff44be)
    active=0
    for j in range(int(n)):
        f=POSES[j%60];g=POSES[j//60%60]
        w=rng.choice([64,65,66,68,84,86,111,164,255,256,rng.randrange(52,267)])
        h=rng.choice([97,98,99,120,127,129,254,round(w*98/64),rng.randrange(90,405)])
        x=rng.choice([0,1,190,191,rng.randrange(-64,256),96,96])
        y=rng.choice([0,127,56,62,70,rng.randrange(-50,180)])
        wf=rng.randrange(16,65);hf=rng.choice([26,44,55,97,98,99,rng.randrange(20,103)])
        xf=max(0,min(191,x+rng.randint(-w//4,w//4)))
        yf=max(0,min(127,y+rng.randint(-30,30)))
        obj(0x4468,2400,f,xf,yf,wf,hf)
        obj(0x44be,744,g,x,y,w,h)
        data[0x40ce:0x418e]=b'\x7f'*192
        if j%11==0:data[0x40ce:0x418e]=bytes([6])*192
        if j%17==0:data[0x40ce:0x412e]=bytes([1])*96
        prev=skip[0]
        left=scene(a,data);right=scene(b,data)
        assert left==right,(j,f,g,x,y,w,h,xf,yf,wf,hf,[k for k in range(len(left)) if left[k]!=right[k]])
        assert left[0][:4]==b'BEGN' and left[0][-4:]==b'END!'
        if skip[0]>prev:active+=1
    assert active
    print('paired scenes',n,'with skips',active,'skips incl GS1',skip[0],flush=True)
if __name__=='__main__':test(*sys.argv[1:])

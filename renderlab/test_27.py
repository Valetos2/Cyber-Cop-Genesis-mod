"""38t27. test_27.py 26.bin 27.bin 22.gs8 26.gs1 26.gs2 [section ...].
All game inputs are local and private. See TEST_38T27.md.
"""
import struct,sys,tempfile,itertools
from pathlib import Path
from random import Random
from collections import Counter
import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0,UC_M68K_REG_A1
from test_24 import T,scene,read_ram,clean,at,prior
from build_27 import raw26,catalog
from check_scale import draw
from probe import Replay
from check_seams import pixels

def strips():
    old,now=[Path(f).read_bytes() for f in sys.argv[1:3]]
    ref=Replay(sys.argv[2],prior.RAM8)
    ref.u.mem_map(0x600000,0x200000)
    actual=Replay(sys.argv[2],prior.RAM8)
    baseline=Replay(sys.argv[1],prior.RAM8)
    ptr=0x600000
    desc=[]
    strides = {old[p+3]:p for p in range(0xec7c,0xf500,128)}
    strides.update({44:0x241dac,21:0x241d2c,11:0x241cac})
    total=0
    for i,((p,before),(q,after)) in enumerate(zip(catalog(old),catalog(now))):
        assert p==q and len(before)==len(after)
        for j,(u,v) in enumerate(zip(before,after)):
            col=raw26(old,u)
            assert col+b'\0'==now[v:v+len(col)+1],(i,j,hex(v))
            # Independent, uncompressed copy with 136 zero bytes or more
            # after each two-pixel strip. No ROM aliasing or suffix reuse.
            ref.u.mem_write(ptr,col)
            ref.u.mem_write(p+4*j,struct.pack('>I',ptr))
            ptr+=256
            total+=1
        size=len(col)
        h={100:98,62:58,43:42,16:15,27:25}.get(size,size-2)
        desc.append((i,len(before)*2,h,strides[size],size))
    print('Guarded strips:',total,flush=True)
    bg=Random(27).randbytes(12288)
    n=0
    delta=Counter()
    scales_changed=Counter()
    heights={15:27,16:27,38:41,39:41,40:41,41:32,134:41,174:120}
    for lo,hi,value in [(42,50,16),(54,57,100),(57,76,98),(76,116,80),
                        (116,124,32),(125,133,28),(135,165,98),(165,174,45),
                        (175,184,58),(184,187,42),(195,203,81),(203,215,96),
                        (226,250,73),(250,283,98)]:
        heights.update(dict.fromkeys(range(lo,hi),value))
    for i,w,h,stride,size in desc:
        h=heights.get(i,h)
        assert h<=size,(i,h,size)
        scales=[(96,64,max(4,int(w*4/d)),max(4,int(h*4/d)),h)
                for d in (1.5,2,2.5,3,4,5,6,8,10,12,16,24,32)]
        seen=False
        for x,y,width,height,sh in scales+[(96,64,max(4,w//8),max(4,h//8),h),
                (96,64,w//2,max(4,h//2),h),(97,64,w,h,h),(96,64,w*2,h*2,h),
                (97,65,w*2+1,h*2+1,h),(9,109,w*3,h*3,h),(180,11,w*3+1,h*3,h),
                (96,64,4,4,h),(96,64,11,12,h),(97,64,12,24,h),(96,64,13,35,h),
                (96,64,197,320,h),(3,4,41,127,h),(190,119,20,128,h),
                (96,64,77,121,size),(96,64,97,128,size),(96,64,103,116,size)]:
            spec=(i,w,sh,stride)
            rect=(x,y,width,height)
            b,hit=draw(actual,spec,rect,bg)
            assert (b,hit)==draw(ref,spec,rect,bg),(spec,rect)
            a,hit0=draw(baseline,spec,rect,bg)
            assert hit0==hit,(spec,rect,hit0,hit)
            assert b[:4]==b'BEGN' and b[-4:]==b'END!',(spec,rect)
            if a!=b:
                delta[i]+=1
                if (x,y,width,height,sh) in scales:scales_changed[i]+=1
            seen|=b[4:-4]!=bg
            n+=1
        assert seen,i
    print("Distance probes with different pixels from 26",sorted(scales_changed.items()))
    print(n,'draws and hit results vs padded reference OK. Changed vs 26, including synthetic full-height probes:',sum(delta.values()),'on',len(delta),'slots')

def render():
    t=T()
    base=clean(t)
    cell=0x305a+at(40,36)
    def frame(d,reach=32,yaw=0,m=0):
        t.ram=bytes(base)
        return scene(t,m,int((40.5-(d if yaw else 0))*256),
                     int((36.5-(d if not yaw else 0))*256),yaw,reach)
    for mode in (0,2):
        for yaw in (0,256):
            for k in (0x84,0x85,0x86,0x87,0xa2,0xa4):
                base[cell]=k|(64 if yaw else 0)
                for d in [9,15,16,17,19,21,23,24,28,30,31,32]:
                    ar=frame(d,32,yaw,mode)
                    a=t.rd(0x4fd8,4)&65535
                    assert t.rd(a+2)==15
                    assert t.rd(a+4,4)=={0xa2:0xe2c8,0xa4:0xe2be}.get(k,0xe378)
                    if d>=19:assert t.rd(cell,1)==base[cell]
                    if d<=31:assert np.any(ar[:,96]!=ar[:,0])
    print('Doors in both orientations, both visibility modes, 288 poses OK')
    for tile in (0x8a,0x8f,0x93,0x94,0x95,0x96,0x97,0x99,0x9a,0x9c,0x9d,0x9e,0x9f,0xa0,0xa1,0xa3):
        struct.pack_into('>H',base,0x800,int(tile in (0x9c,0x9d,0x9e)))
        for d in [3,4,5,6,7,8,10,12,14,15]:
            base[cell]=0
            blank=frame(d)
            base[cell]=tile
            bottom=np.where(frame(d)!=blank)[0].max()
            assert bottom==57+180//d,(tile,d,bottom)
    print('160 object floor comparisons OK')
    base[cell]=0
    a=0x4468
    actors={}
    for p in (0x4038,0x4144,0x41ce,0x4250,0x432e,0x4438,0x1f0d4a):
        t.write(0x7c98,0xffff7ca0,4)
        t.write(0x7c9c,0xffff4468,4)
        t.u.mem_write(0xffff4468,bytes(86))
        t.run(p)
        actors[t.rd(a+2)&255]=t.buf()[a:a+86]
    ram=prior.RAM8.read_bytes()
    for b in range(a,0x4f7e,86):
        if ram[b+2]&128:actors.setdefault(ram[b+3],ram[b:b+86])
    assert len(actors)==9
    old=T(sys.argv[1])
    for typ,obj in actors.items():
        for d in [4,5,8,12,16,17,22,25,30,31,31.85]:
            for wall in ([False,True] if d>=17 else [False]):
                for x in range(34,47):base[0x305a+at(x,33)]=0x81 if wall else 0
                base[a:a+86]=bytes(86)
                blank=frame(d)
                base[a:a+86]=obj
                for off,v in [(8,40*256+128),(12,36*256+128)]:struct.pack_into('>H',base,a+off,v)
                struct.pack_into('>I',base,a+58,0xbd5e)
                yy=np.where(frame(d)!=blank)[0]
                if d>=17:
                    assert bool(len(yy))!=wall and t.rd(0x23b2)==0,(typ,d,wall)
                    if d>=25:
                        assert np.array_equal(frame(d,24),blank) or wall
                        if not wall and typ==6:frame(d)
                if not wall and typ==6:
                    old.ram=t.ram
                    scene(old,0,int(40.5*256),int((36.5-d)*256),0,32)
                    assert old.rd(a+16)-t.rd(a+16)==2,(d,old.rd(a+16),t.rd(a+16))
                    assert all(old.rd(a+k)==t.rd(a+k) for k in (8,10,12,14,18,20,22,24,46))
                if not wall and typ!=16:
                    assert abs(yy.max()-(57+int(180//d)+2*(typ==6)))<=1,(typ,d,yy.max())
    print('Nine enemy types, floor, range, opaque walls and targeting OK')



def saves27():
    for path in (one,two):
        t1,t2=[T(f,path) for f in sys.argv[1:3]]
        for mode in range(4):
            a,b=[scene(t,mode) for t in (t1,t2)]
            assert t1.buf()[0x40ce:0x418e]==t2.buf()[0x40ce:0x418e]
            yy,xx=np.where(a!=b)
            if path==one:
                assert set(b[yy,xx])=={9}
                assert (len(yy),xx.max())==((738,9) if mode&1 else (714,6))
            else:
                bad=(a==15)&(b==0)
                assert np.count_nonzero(bad)==24 and set(np.where(bad)[0])=={60}
                assert not np.any(b[60,70:110]==15)
            assert t1.rd(0x4fd4,4)==t2.rd(0x4fd4,4)
        print('GS',1 if path==one else 2,'both cameras, V0/V1, depth continuity OK')
    t1,t2=[T(f,prior.RAM8) for f in sys.argv[1:3]]
    for z in range(17,41):
        for mode in (0,2):
            for yaw in (0,512):
                for t in (t1,t2):scene(t,mode,7296,z*256+128,yaw)
                assert t1.buf()[0x40ce:0x418e]==t2.buf()[0x40ce:0x418e]
    print('GS8 corridor depth masks in both directions OK')


def pools():
    old,now=[T(f,two) for f in sys.argv[1:3]]
    for t in (old,now):
        base=bytearray(t.ram)
        base[0x305a+at(57,26)]=0
        t.ram=bytes(base)
    hits=set()
    def radius(u,pc,*_):
        ptr=u.reg_read(UC_M68K_REG_A0)&65535
        if now.rd(ptr)==4:hits.add(now.rd(ptr+8))
    now.u.hook_add(UC_HOOK_CODE,radius,begin=0xd4a0,end=0xd4a0)
    count=0
    for mode in range(4):
        for off in range(-48,49,48):
            for d in [384,385,390,*range(396,890,12)]:
                hits.clear()
                x=56*256+128-d
                z=26*256+128+off
                a,b=[scene(t,mode,x,z,256) for t in (old,now)]
                if not hits or max(hits)<=40:assert np.array_equal(a,b)
                assert np.all(((a==0)|(a==4))[(a!=b)]) and np.all(((b==0)|(b==4))[(a!=b)])
                if mode==2 and off==0 and d==516:
                    widths=(b==4).sum(axis=1)
                    assert 0<widths[101]<widths[113]<widths[126],widths[95:]
                count+=1
    print(count,'lamp positions and view modes. Far spot unchanged, near contour widens towards camera')


def profiles():
    from unicorn.m68k_const import UC_M68K_REG_D3,UC_M68K_REG_A5,UC_M68K_REG_D7
    a,b=[Path(f).read_bytes() for f in sys.argv[1:3]]
    assert a[0x51428:0x52428]==b[0x51428:0x52428]
    assert a[0xf87c:0xf8f4]==b[0xf87c:0xf8f4]
    assert a[0xf948a:0xf9a12]==b[0xf948a:0xf9a12]
    assert a[0x200000:0x220000]==b[0x200000:0x220000]
    from test_23 import T
    captures=[]
    def label(u,pc,*_):
        addr=u.reg_read(UC_M68K_REG_D3)&65535
        n=1+(u.reg_read(UC_M68K_REG_D7)&65535)
        captures.append((addr,bytes(u.mem_read(u.reg_read(UC_M68K_REG_A5),n))))
    old,new=[T(f,one) for f in sys.argv[1:3]]
    for t in (old,new):
        t.u.hook_add(UC_HOOK_CODE,label,begin=0xf948a,end=0xf948a)
        t.write(0x270e,0,1)
    for extra in (0,64):
        for i in range(35):
            captures.clear()
            for t in (old,new):
                t.inventory(i|extra)
                t.write(0x138,255,1)
                t.run(0xf937c)
            assert len(captures)==2
            assert captures[1]==((0xe928,b'pills') if i==22 else captures[0]),(i,captures)
    print('Six 16-byte profiles, HUD font unchanged. 70 item label checks OK')



def jambs(file,mode):
    t=T(file,prior.RAM8)
    base=clean(t)
    # The two new walls have no entry in a retail floor mask.
    # Record the same floor in the high nibble of the edited tile.
    struct.pack_into(">H",base,0x1ba0,(t.rd(0x2606)<<12)|at(40,25))
    wall={}
    def watch(u,pc,*_):
        a=u.reg_read(UC_M68K_REG_A1)&65535
        wall[a]=(t.rd(0x2276)//256,t.rd(0x2278)//256)
    t.u.hook_add(UC_HOOK_CODE,watch,begin=0xcf40,end=0xcf40)
    def pose(b,delta,d,p,k,mode):
        zaxis=(b%512==0)
        s=1 if b<512 else -1
        x=40*256+128+(p if zaxis else -s*d)
        z=25*256+128+(-s*d if zaxis else p)
        base[0x305a+at(40,25)]=k
        for sign in (-1,1):
            base[0x305a+at(40+sign,25)]=0x81 if zaxis else 0
            base[0x305a+at(40,25+sign)]=0 if zaxis else 0x81
        yaw=(b+delta)%1024
        t.u.mem_write(0xffff0000,bytes(base))
        for key,v in ((0x260c,yaw),(0x443a,yaw),(0xf00,mode),(0xf0c,24<<8),(0x2622,x),(0x441a,x),(0x2626,z),(0x441e,z),(0x2240,0),(0x23b0,-1)):
            t.write(key,v)
        wall.clear()
        for entry in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584):
            t.run(entry)
        q=[t.rd(j,4)&65535 for j in range(0x4fd8,t.rd(0x4fd6),4)]
        assert any(t.rd(a+2)==15 for a in q) and wall,(b,delta,d,p,k,mode,wall,q)
        def weight(a):
            if t.rd(a+2)==15:return 1
            X,Z=wall[a]
            return 2 if (X-40 if zaxis else Z-25)*p>128 else 0
        alt=sorted(q,key=weight)
        if file==sys.argv[2]:assert q==alt,(b,delta,d,p,k,q,alt)
        if q==alt:return 0
        state=t.buf()
        t.run(0xcf72)
        first=t.buf()[0x8934:0xb934]
        t.u.mem_write(0xffff0000,state)
        for i,a in enumerate(alt):t.write(0x4fd8+4*i,0xffff0000+a,4)
        t.run(0xcf72)
        second=t.buf()[0x8934:0xb934]
        return int(np.sum(pixels(first)!=pixels(second)))
    count=bad=0
    for b in (0,256,512,768):
        # $CE94 forces both A4 and E4 along Z, matching the real maps.
        types=(0x84,0x85,0x86,0x87,0xa2) if b%512==0 else (0xc4,0xc5,0xc6,0xc7,0xe2,0xa4,0xe4)
        for k in types:
            for delta,d,p in itertools.product((-48,-12,-2,0,2,12,48),(513,868),(-225,-129,-127,-90,0,90,127,129,225)):
                bad+=int(pose(b,delta,d,p,k,mode)>0)
                count+=1
    return count,bad


def doors():
    for mode in (0,1,2,3):
        for version in (1,2):
            n,bad=jambs(sys.argv[version],mode)
            print('38t%d, mode %d. %d / %d discrepancies vs independent ordering'%(25+version,mode,bad,n),flush=True)
            assert n==3024 and (bad==0)==(version==2)


def maps():
    from visibility_16 import floors
    ts=[T(f,prior.RAM8) for f in sys.argv[1:3]]
    counts=Counter()
    included=Counter()
    changed=0
    n=0
    for camp,floor,grid in floors(Path(sys.argv[2]).read_bytes()):
        base=clean(ts[1])
        base[0x305a:0x305a+4000]=grid
        for loc,value in ((0x800,camp),(0x2606,floor),(0x1ba0,65535)):
            struct.pack_into('>H',base,loc,value)
        for t in ts:t.ram=bytes(base)
        for idx,c in enumerate(grid):
            if c not in (0x84,0xc4,0xa2,0xe2,0xa4,0xe4):continue
            plus=c in (0x84,0xa2)
            step=1 if plus else 80
            assert grid[idx-step]==grid[idx+step]==0x81
            counts[c]+=1
            X,Z=idx%80,49-idx//80
            for sign,depth in itertools.product((-1,1),(353,513)):
                # Adjacent and two cells out. This setup surveys
                # geometry, not object residency or player collision.
                x=X*256+128+sign*(90 if plus else -depth)
                z=Z*256+128+sign*(-depth if plus else -90)
                yaw=(2 if plus else 258)+(512 if sign<0 else 0)
                a,b=[scene(t,2,x,z,yaw,24) for t in ts]
                assert ts[0].buf()[0x40ce:0x418e]==ts[1].buf()[0x40ce:0x418e],(camp,floor,idx,sign)
                assert ts[0].rd(0x4fd4,4)==ts[1].rd(0x4fd4,4)
                n+=1
                changed+=int(np.any(a!=b))
                t=ts[1]
                q=[t.rd(j,4)&65535 for j in range(0x4fd8,t.rd(0x4fd6),4)]
                tags={(X<<8|Z)+k*(256 if plus else 1) for k in (-1,1)}
                for a in q:
                    if t.rd(a+2)==15 and {t.rd(a+32),t.rd(a+36)}==tags:
                        included[c]+=1
                        break
    assert sum(counts.values())==763 and included==Counter({c:4*k for c,k in counts.items()})
    print('Door records, all 32 floor maps',dict(counts))
    print('Target doors submitted',dict(included))
    print(n,'viewpoints in real maps, equal queue sizes and 192-byte depth masks,',changed,'changed frames')



if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        saves=[]
        for i,k in enumerate(sys.argv[3:6]):
            f=Path(tmp)/str(i)
            f.write_bytes(read_ram(k))
            saves.append(f)
        prior.RAM8,one,two=saves
        for name in sys.argv[6:] or ['strips','render','saves27','doors','pools','profiles','maps']:
            globals()[name]()

"""Private: python test_14.py ROM path-to-64K-lab-RAM [5F0 5F1 TM01 TM02]"""
from probe import Replay
from check_edges import edge,spikes
import sys
import struct
from random import Random


def bands(s):
    s.u.mem_write(0xffff0000,s.ram)
    count=0
    for m in (2,3):
        s.write(0xf00,m)
        for eye in [0,64,160,196,220,256,320,448,512]:
            for p in range(-100,101):
                s.write(0xf38,eye)
                s.write(0xf1a,p)
                s.write(0x23b0,-1)
                s.u.mem_write(0xffff2d3c,bytes([0xa5])*520)
                s.run(0x4ae8)
                strip=struct.unpack('>130I',s.u.mem_read(0xffff2d3c,520))
                assert strip[0]==strip[-1]==0xa5a5a5a5
                def boundary(h,d):
                    t=int((h-eye)/d)
                    if m==2:return 54-p-t
                    return 54-int((p+t)*16384/((65536-p*t)//4))
                cuts=[boundary(512,d) for d in range(12,30,2)]
                cuts+=[boundary(0,d) for d in range(28,10,-2)]
                ramp=list(range(4,13))+[16]+list(range(20,29))
                for i,row in enumerate(strip[1:-1]):
                    tone=ramp[sum(i>=j for j in cuts)]
                    k,t=divmod(tone,4)
                    b=k*17+([0,1,1,17] if i%2==0 else [0,0,16,16])[t]
                    assert row==b*0x01010101,(m,eye,p,i,hex(row),hex(b))
                count+=1
    print(count,'guarded backgrounds OK')


def mouse(s):
    for selected in (4,9,15):
        for y in range(120,128):
            s.u.mem_write(0xffff0000,s.ram)
            s.write(0x119,selected,1)
            s.write(0x1a4,160)
            s.write(0x1a6,y)
            s.write(0xf18,0,1)
            s.run(0x183bba)
            assert s.rd(0xf18,1)==255 and s.rd(0x119,1)==15
            s.run(0x183bba)
            assert s.rd(0xf18,1)==0 and s.rd(0x119,1)==15
    print('debug HUD: 48 mouse transitions OK')


def draw(s,mode,x,z,y,p,r):
    s.u.mem_write(0xffff0000,s.ram)
    for k,v in [(0xf00,mode),(0x2622,x),(0x2626,z),(0x441a,x),(0x441e,z),
                (0x443a,y),(0x260c,y),(0x1a8,p),(0x1c0,p+70),(0x23b0,-1),
                (0xf0c,r*256),(0x2240,0)]:
        s.write(k,v)
    for pc in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):
        s.run(pc)
    return bytes(s.u.mem_read(0xffff8934,12288))


def compare(i,s):
    rng=Random(87)
    choices=[((k%80)*256+128,(49-k//80)*256+128) for k,b in
             enumerate(s.ram[0x305a:0x305a+4000])
             if not b and 0<k%80<79 and 0<k//80<49]
    for j in range(144):
        x,z=rng.choice(choices) if j>=12 else ((0x680,0x2b94) if i<2 else (0xe80,0xc94))
        # Yaw is a *byte offset* into the sine table, never an odd number.
        params=(x,z,rng.randrange(1024)&~1,rng.choice((0,-42,68,33)),rng.choice((16,20,24)))
        assert draw(s,j%2,*params)==draw(s,2+j%2,*params),(i,j,params)
    print('map',i,144,'identical culling pairs')


if __name__=='__main__':
    s=Replay(*sys.argv[1:3])
    s.ram=s.ram[:0x26c]+b'\1\2'+s.ram[0x26e:]
    mouse(s)
    bands(s)
    count=sum(spikes(edge(s.scene(3,8320,3200,y,p,reach=20)))
              for y in range(0,1024,8) for p in (-40,-12,12,40))
    print('narrow peaks over 512 views',count)
    assert count==0
    for i,path in enumerate(sys.argv[3:]):compare(i,Replay(sys.argv[1],path))

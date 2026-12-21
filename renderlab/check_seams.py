"""Compare against LAB06 using a private 64KiB big-endian gallery snapshot."""
import sys
import numpy as np
from probe import Replay
from check_edges import spikes,edge

def pixels(frame):
    t = np.frombuffer(frame,dtype='u1').reshape(24,128,4).transpose(1,0,2)
    return np.stack((t>>4,t&15),axis=-1).reshape(128,192)

def verify(old,new,ram):
    a,b = [Replay(f,ram) for f in (old,new)]
    for h,v in [(0,255),(255,255),(0,0),(255,0)]:
        for r in (a,b):
            t=bytearray(r.ram)
            t[0x108],t[0xf16]=h,v
            r.ram=bytes(t)
        count=changed=0
        for yaw in range(0,1024,8):
            for mode,pitch in [(2,0),(2,40),(3,0),(3,-40),(3,-12),(3,12),(3,40)]:
                u,z=[r.scene(mode,8320,3200,yaw,pitch,reach=20) for r in (a,b)]
                count+=1
                if v:
                    assert u==z,(h,v,yaw,mode,pitch)
                    continue
                x,y=pixels(u),pixels(z)
                assert np.array_equal(x!=0,y!=0),(h,v,yaw,mode,pitch)
                mask=x!=y
                assert np.all((y[mask]==9)|(y[mask]<x[mask]))
                assert spikes(edge(z))==spikes(edge(u))
                changed+=int(mask.sum())
        assert bool(changed)==(v==0)
        print('disable H,V',h,v,'views',count,'pixels changed',changed)
if __name__=='__main__':
    verify(*sys.argv[1:])

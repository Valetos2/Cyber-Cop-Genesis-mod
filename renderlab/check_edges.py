"""LAB05 and LAB06. Private lab2.ram at boot (camera height 220)."""
import sys
from probe import Replay
import numpy as np
def edge(b):
 a=np.frombuffer(b,dtype='u1').reshape(24,128,4).transpose(1,0,2).reshape(128,96)
 a=np.stack([a>>4,a&15],axis=-1).reshape(128,192)
 return np.where(a,np.arange(128)[:,None]+1,0).max(0)
def spikes(v):
 return sum(int(np.sum((v[:-k-1]==v[k+1:]) & (v[1:-k]==v[:-k-1]+1) & (v[k:-1]==v[1:-k]))) for k in (1,2))

def compare(before,after,ram):
    a,b=[Replay(f,ram) for f in (before,after)]
    assert int.from_bytes(a.ram[0x2624:0x2626],'big')==220
    for p in (40,-40,15):
        for r in (a,b):
            y=edge(r.scene(3,8320,3200,150,p,reach=20))
            assert (spikes(y)>0 if r is a else spikes(y)==0)
    # Detected peaks include real corners. A proxy, not a count of bugs.
    total=[0,0]
    samples=0
    for yaw in range(0,1024,8):
        for pitch in (-40,-12,12,40):
            for i,r in enumerate((a,b)):
                total[i]+=spikes(edge(r.scene(3,8320,3200,yaw,pitch,reach=20)))
            samples+=1
        for mode,pitch in ((3,0),(2,40)):
            assert a.scene(mode,8320,3200,yaw,pitch,reach=20)==b.scene(mode,8320,3200,yaw,pitch,reach=20)
    print(samples,'views, 1px high peaks (width 1..2)',total)
    assert total[1]<total[0]

if __name__=='__main__':
    compare(*sys.argv[1:])

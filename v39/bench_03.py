"""Genesis Plus GX 1.0.2 CPU replay. bench_03.py ROM GX-core.so snapshot.ram
Reuses the core and its hash guard from renderlab/profile_15.py.
Compare identical views, excluding input, game logic, HUD and VDP transfers.
"""
import contextlib
import io
from pathlib import Path
from statistics import mean
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'renderlab'))
import profile_15 as gx
from test_24 import T, clean, at
from test_robot_blue import level, palette

def room(slot,game,lab=False):
    data=clean(T(game,sys.argv[3]))
    geom=bytearray(level(game,sys.argv[3],slot))
    if lab:
        geom=bytearray(4000)
        for x in range(13,28):
            for z in range(10,27):
                if x in (13,27) or z in (10,26):
                    geom[at(x,z)]=0x81
                elif x in (16,18,22,24) and z in (16,18,20,22):
                    geom[at(x,z)]=0x93
    data[0x305a:0x305a+4000]=geom
    pal=palette(Path(game).read_bytes(),slot)
    data[0x284c:0x286c]=pal[:32]
    data[0x288e:0x289c]=pal[32:]
    for k,n in [(0x800,1),(0x2606,slot),(0x1ba0,0),(0xf00,2),(0xf0c,8192)]:
        struct.pack_into('>H',data,k,n)
    data[0x108]=data[0xf16]=0
    return data


def measure(data,x,z,y,pitch=0):
    for k,n in [(0x441a,x),(0x441e,z),(0x443a,y)]:
        struct.pack_into('>H',data,k,n)
    gx.r.ram=bytes(data)
    with contextlib.redirect_stdout(io.StringIO()):
        gx.measure(x=x,z=z,yaw=y,reach=32,m=2,pitch=pitch,styles=0)
    return gx.tick.value//7,gx.v[3],gx.v[1]


if __name__=='__main__':
    for slot,label,x,z in [(7,'Warehouse',21,4),(8,'L1',59,6),(9,'L2',21,12),(9,'chairs16',20,11)]:
        data=room(slot,sys.argv[1],label=='chairs16')
        assert data[0x305a+at(x,z)] in (0,0x82)
        if label=='chairs16':
            samples=[measure(data,x*256+128,11*256+i*16,0) for i in range(64)]
        else:
            samples=[measure(data,x*256+128,z*256+128,i*16) for i in range(64)]
        ticks,draws,hits=zip(*samples)
        print(label,'mean',round(mean(ticks),2),'peak',max(ticks),'maxSprites',max(draws),
              'cacheHits',sum(hits),flush=True)

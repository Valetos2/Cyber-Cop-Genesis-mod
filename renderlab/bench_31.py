"""bench_31.py ROM GX 29gs0.ram. Same 64 KiB format as profile_15."""
import profile_15 as gx
import contextlib, io, struct
from statistics import mean
r=gx.r.ram
for case,p,m,inside in [('GS0',0,2,False),('Room',0,2,True),('PanUp',-100,2,False),
                        ('TiltUp',-100,3,False),('Tilt',-25,3,False),('Down',70,2,False)]:
    costs=[]
    for y in [738,*range(0,1024,16)]:
        data=bytearray(r)
        struct.pack_into('>H',data,0x443a,y)
        if inside:
            for a,x in [(0x2622,3),(0x2626,29),(0x441a,3),(0x441e,29)]:
                struct.pack_into('>H',data,a,256*x+128)
        gx.r.ram=bytes(data)
        with contextlib.redirect_stdout(io.StringIO()):
            gx.measure(yaw=y,m=m,pitch=p)
        costs.append(gx.tick.value//7)
    print(case,'yaw738',costs[0],'mean64',round(mean(costs[1:]),2),flush=True)

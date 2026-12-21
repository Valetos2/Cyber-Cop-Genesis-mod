"""38t23 corridor replay. Run with ROM, pinned GX core and 64 KiB GS8 RAM, in this order.
Produces whitespace-separated rows for the same positions, independent of host timing.
The header is omitted. See docs/reverse-engineering/TEST_38T23.md.
"""
import contextlib
import io
import re
import sys
import profile_15 as gx
from probe import Replay

s=Replay(sys.argv[1],sys.argv[3])
s.u.mem_write(0xffff0000,s.ram)
for key in (0xfe,0xfd):
    for i in range(220):
        s.write(4,key)
        s.write(6,key)
        x,z=s.rd(0x2622),s.rd(0x2626)
        if not i or (x,z)!=last:
            gx.r.ram=bytes(s.u.mem_read(0xffff0000,65536))
            row=[key,i,x,z]
            phases=[]
            for mode in (2,0):
                with contextlib.redirect_stdout(io.StringIO()) as capture:
                    arr=gx.measure(m=mode)
                times=re.search(r'visibility (\d+) draw (\d+)',capture.getvalue())
                phases.extend(map(int,times.groups()))
                kinds,_,_=gx.count()
                row.extend([gx.tick.value//7,kinds[1],sum(kinds.values())-kinds[1]-kinds[0],gx.v[6]])
                if mode==2:
                    first=arr
                else:
                    row.append(sum(a!=b for a,b in zip(first[0x8934:0xb934],arr[0x8934:0xb934])))
            print(*row,*phases,flush=True)
        elif i>15:
            break
        last=x,z
        for pc in (0x3b46,0xac1e,0x3b7c,0xb428):
            s.run(pc)

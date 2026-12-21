"""Private: profile_19.py cart.bin gx.so current.ram previous0.ram previous1.ram 17.bin 18.bin
Use each cartridge in a separate process. See RENDER_38T19.md.
"""
import csv,hashlib,sys,contextlib,io,struct
from pathlib import Path
import profile_15 as gx
from profile_18 import walk

def row(name,index,data,**controls):
    gx.r.ram=data
    with contextlib.redirect_stdout(io.StringIO()):
        arr=gx.measure(**controls)
    digest=hashlib.sha256(arr[0x8934:0xb934]+arr[0x23b2:0x2452]).hexdigest()
    return (name,index,gx.tick.value//7,gx.count()[0][1],gx.v[6],gx.v[7],digest)

def palette(buf):
    # The two previous captures predate D.
    buf=bytearray(buf)
    for p in (0x296e,0x284e):
        if buf[p:p+2]==b'\0\x0e':buf[p:p+2]=b'\x02\x22'
    return bytes(buf)

if __name__=='__main__':
    out=csv.writer(sys.stdout)
    out.writerow('scene index clocks walls sprite_entries edge_pairs hash'.split())
    view=Path(sys.argv[3]).read_bytes()
    out.writerow(row('current',0,view))
    for reach in (16,20,24,28,32):
        out.writerow(row('range',reach,view,reach=reach))
    for i,buf in enumerate(walk(sys.argv[7],sys.argv[3],32)):
        out.writerow(row('combat',i,buf))
    for i in range(128):
        b=bytearray(view)
        yaw=(8*i+1008)%1024
        for p in (0x260c,0x443a):struct.pack_into('>H',b,p,yaw)
        out.writerow(row('pan',i,bytes(b),m=2))
        out.writerow(row('tilt',i,bytes(b),m=3,pitch=(i*17%111)-55))
    for i,buf in enumerate(walk(sys.argv[6],sys.argv[4])):
        out.writerow(row('walk',i,palette(buf),reach=24))
    for reach in (16,20,24,28,32):
        out.writerow(row('hall',reach,palette(Path(sys.argv[5]).read_bytes()),reach=reach))

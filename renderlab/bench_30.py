"""bench_30.py ROM GX GS1.ram. Same core as profile_15.py. No HUD or DMA."""
import contextlib,io,sys,hashlib
import profile_15 as gx
from probe import Replay

def one(key,**kw):
    with contextlib.redirect_stdout(io.StringIO()):
        arr=gx.measure(**kw)
    k,_,_=gx.count()
    digest=hashlib.sha256(arr[0x8934:0xb934]+arr[0x40ce:0x418e]+arr[0x23b2:0x2454]).hexdigest()
    print(key,gx.tick.value//7,k[1],sum(k.values()),gx.v[4],gx.v[6],digest,flush=True)
one('saved')
for i in range(0,1024,4):
    one('rotate'+str(i),yaw=i)
for p in range(-100,101,20):
    for y in range(0,1024,32):
        one('tilt%d_%d'%(p,y),yaw=y,pitch=p,m=3)
for i in [16,20,24,28,32]:
    for j in [0,1,2,3]:
        one('r%d_s%d'%(i,j),reach=i,styles=j)
s=Replay(sys.argv[1],sys.argv[3])
s.u.mem_write(0xffff0000,s.ram)
for key in (254,253):
    for i in range(80):
        s.write(4,key)
        s.write(6,key)
        gx.r.ram=bytes(s.u.mem_read(0xffff0000,65536))
        one('move%d_%d_%d_%d'%(key,i,s.rd(0x2622),s.rd(0x2626)))
        for pc in (0x3b46,0xac1e,0x3b7c,0xb428):s.run(pc)


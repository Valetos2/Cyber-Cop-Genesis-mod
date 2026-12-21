"""GX 1.0.2 world-only replay: python time_08.py RL07.bin core.so lab2.ram"""
import hashlib,subprocess
from pathlib import Path
import sys
import numpy as np
from check_chairs import poses
assert hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest()=='c9298fda5b6d3d9ea09d8c34655e249458cf38a478f95fea6cbd20cd41474694'
exec(Path(__file__).with_name('bench.py').read_text().split("if '--menus'")[0])
frames(7)
b=c.cast(core.retro_run,V).value-0x3f06c0
get=c.CFUNCTYPE(I,I)(b+0x3b8ea0)
put=c.CFUNCTYPE(None,I,I)(b+0x3b90a0)
step=c.CFUNCTYPE(None,I)(b+0x3b9410)
pc=I.from_address(b+0x1203680+0x2854)
tick=I.from_address(b+0x1203680+0x280c)
assert pc.value==get(16)
with tempfile.TemporaryDirectory() as td:
    dest=td+'/run.so'
    subprocess.run(['cc','-x','c','-O3','-shared','-fPIC','-o',dest,'-'],input=b"""
    typedef unsigned U;
    int go(U *pc, U *clock, void (*step)(U), U *v){
        for(int i=0;i<600000;i++){
            U a=*pc;
            if(a==0x1efff0)return 1;
            if(a==0x1ad0bc)v[0]++; /* ROM: number of column pairs */
            if(a==0x1ad0ac)v[1]++; /* RAM: fills; ROM: individual stamps */
            if(a==0x1ad14c)v[2]++; /* RAM: cached and filled */
            if(a==0xe81c)v[3]++;
            step(*clock+1);
        }
        return 0;
    }
    """,check=True)
    go=c.CDLL(dest).go
    go.argtypes=[V]*4
r=Replay(sys.argv[1],sys.argv[3])
def wr(a,v,n):
    for i,b in enumerate(v.to_bytes(n,'big')):c.c_ubyte.from_address(base+((a+i)^1)).value=b
def run(start):
    if start==0x3b46:
        buf=bytes(r.u.mem_read(0xffff0000,65536))
        c.memmove(base,np.frombuffer(buf,np.uint16).byteswap().tobytes(),65536)
        for i in range(15):put(i,0)
        put(17,0x2700)
        tick.value=0
    put(15,0xfffffe00);wr(0xfe00,0x1efff0,4)
    put(16,start)
    assert go(c.byref(pc),c.byref(tick),step,v),hex(pc.value)
r.run=run
last=None
def log():
    if rom[0x1f98ce:0x1f98d3]==b'l08ra':
        stats={'miss':v[1],'hit':v[2]-v[1]}
    else:stats={'ROM stamps':v[1],'column pairs':v[0]}
    print(last,len(t),sum(t),round(np.mean(t),1),stats,v[3],digest.hexdigest()[:16],flush=True)
for group,args in poses():
    if group!=last:
        if last:log()
        digest=hashlib.sha256()
        t=[];v=(I*4)()
        r.ram=Path(sys.argv[3]).read_bytes()
        last=group
    r.scene(3,*args,reach=16)
    digest.update(c.string_at(base+0x8934,12288))
    digest.update(c.string_at(base+0x23b2,160))
    t.append(tick.value//7)
    if group!='sample':
        buf=np.frombuffer(c.string_at(base+0x1000,2050),np.uint16).byteswap().tobytes()
        r.ram=r.ram[:0x1000]+buf+r.ram[0x1802:]
log()
core.retro_unload_game()
core.retro_deinit()

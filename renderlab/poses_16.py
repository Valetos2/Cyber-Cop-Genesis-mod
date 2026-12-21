"""Private cross-check. python poses_16.py 15.bin gs0.ram gs1.ram"""
import sys
import numpy as np
from pathlib import Path
from probe import Replay
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A3,UC_M68K_REG_PC
from visibility_16 import offsets,geometry,visible,groups

def compare(rom,ram,geom):
    s=Replay(rom,ram)
    grid=np.frombuffer(s.ram[0x305a:0x305a+4000],'u1')
    (a,b),(x,y)=visible(grid,geom)
    def camera(k):
        return s.ram[k]
    origin=camera(0x2622)+(49-camera(0x2626))*80
    all_live=set(b[a==origin])
    full=set(y[x==origin])
    filters={}
    for n,m in ((4,4),(2,4),(4,2),(2,2)):
        g,t=groups(n),groups(m)
        mask=np.zeros(t.max()+1,bool)
        mask[t[y[g[x]==g[origin]]]]=True
        filters[str(n)+':'+str(m)]=set(np.flatnonzero(mask[t]))
    filters['cell']=full
    def select(u,pc,size,user):
        idx=(u.reg_read(UC_M68K_REG_A3)&65535)-0x305a
        assert idx in all_live,(idx,origin)
        if idx in allow:kept.append(idx)
        else:u.reg_write(UC_M68K_REG_PC,0xcf70)
    s.u.hook_add(UC_HOOK_CODE,select,begin=0xcf02,end=0xcf02)
    for distance in (16,20,24,28,32):
        stats=[]
        for name,allow in [('live',all_live),*filters.items()]:
            kept=[]
            s.u.mem_write(0xffff0000,s.ram)
            s.write(0x2240,0)
            s.write(0x23b0,-1)
            s.write(0xf0c,distance<<8)
            for pc in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):s.run(pc)
            frame=s.u.mem_read(0xffff8934,12288)
            if name=='live':ref=frame
            assert frame==ref,(name,distance)
            stats.append((name,len(kept),(s.rd(0x5724,4)-0xffff5728)//44))
        print(distance,*stats)
if __name__=='__main__':
    geom=list(geometry(offsets(Path(sys.argv[1]).read_bytes())))
    for ram in sys.argv[2:]:compare(sys.argv[1],ram,geom)

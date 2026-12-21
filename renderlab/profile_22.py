"""Measure 451 world passes on the same GX core as profile_19.py.
Run in fresh processes. ROM GX GS1.ram old0.ram old1.ram 17.bin 21.bin stats.csv
The original per-scene CSV goes to stdout. Only executed 68000 PCs are decoded.
"""
from pathlib import Path
import sys,ctypes as ct,subprocess,tempfile,csv,runpy,collections,hashlib
import numpy as np
from capstone import Cs,CS_ARCH_M68K,CS_MODE_BIG_ENDIAN,CS_MODE_M68K_000
import profile_15 as gx

def main():
    ver=hashlib.sha256(gx.rom).hexdigest()
    stats=sys.argv[8]
    with tempfile.TemporaryDirectory() as td:
        dest=td+'/trace.so'
        subprocess.run(['cc','-x','c','-O3','-shared','-fPIC','-o',dest,'-'],input=b"""
        typedef unsigned U;
        static U pc_hits[0x200000];
        U *counts(void){ return pc_hits; }
        int go(U *pc, U *clock, void (*step)(U), U *v){
            for(int i=0;i<600000;i++){
                U a=*pc;
                if(a==0x1efff0)return 1;
                if(a>=0x400000 || (a&1))return 0;
                pc_hits[a>>1]++;
                if(a==0xe754)v[6]++;
                if(a==0x1ac11c)v[7]++;
                step(*clock+1);
            }
            return 0;
        }
        """,check=True)
        so=ct.CDLL(dest)
        gx.go=so.go
        gx.go.argtypes=[ct.c_void_p]*4
        so.counts.restype=ct.POINTER(ct.c_uint)
        counts=np.ctypeslib.as_array(so.counts(),shape=(0x200000,))
    runpy.run_path(str(Path(__file__).with_name('profile_19.py')),run_name='__main__')
    md=Cs(CS_ARCH_M68K,CS_MODE_BIG_ENDIAN|CS_MODE_M68K_000)
    ops=collections.Counter()
    sites=collections.Counter()
    nops={}
    for i in np.flatnonzero(counts):
        pc=int(i)*2
        ins=next(md.disasm(gx.rom[pc:pc+16],pc,count=1))
        m=ins.mnemonic.split('.')[0]
        assert ins.id and m!='dc',hex(pc)
        ops[m]+=int(counts[i])
        sites[m]+=1
        if m=='nop':nops[hex(pc)]=int(counts[i])
    with open(stats,'w',newline='') as f:
        out=csv.writer(f)
        out.writerow(('mnemonic','unique_addresses','executions'))
        for m in sorted(ops):out.writerow((m,sites[m],ops[m]))
    print(ver,'total/PCs/mnemonics',sum(ops.values()),sum(sites.values()),len(ops),file=sys.stderr)
    print('NOP',ops['nop'],nops,file=sys.stderr)
    if gx.rom[0x1f98ce:0x1f98d3]==b'38t21':
        print('MOVEQ at 3BBB6A',int(counts[0x3bbb6a//2]),file=sys.stderr)

if __name__=='__main__':main()

"""Private CPU microbenchmark. Requires GX core as in profile_15.
python cost_16.py 15.bin gx_libretro.so gs0.ram [gs1.ram ...]
NO playable ROM produced. Host supplies one decoded row per pose.
"""
from pathlib import Path
import tempfile,hashlib,struct,sys,contextlib,io,subprocess
import numpy as np
from visibility_16 import offsets,geometry,visible,groups,pack
from build_lab import assemble,jump

def micro(rom,group,cold):
    # Table of 4000 words -> (byte of mask << 8) | bit. The header in
    # the test setup is only a single pointer, zero means bypass.
    data=bytearray(rom)
    table=0x340000
    where=0x343000
    code,_=assemble(where,f"""
 move.l 0xffff0f90,d0
 beq.s keep
 move.w a3,d0
 add.w d0,d0
 lea {table-2*0x305a},a5
 move.w (a5,d0.w),d1
 move.w d1,d0
 lsr.w #8,d0
 movea.l 0xffff0f90,a5
 btst d1,(a5,d0.w)
 beq.s skip
keep: jmp 0xf3124
skip: rts
""")
    assert data[0xcf02:0xcf08].hex()=='4ef9000f3124'
    jump(data,0xcf02,where)
    data[where:where+len(code)]=code
    t=groups(group)
    data[table:table+8000]=((t//8)*256+t%8).astype('>u2').tobytes()
    if cold:
        # Simulate entering a new viewer block on *every* frame. The
        # destination below is emulator-only, not claimed free on hardware.
        addr=where+128
        decode,_=assemble(addr,"""
 movea.l 0xffff0f90,a0
 lea 0xfffff200,a1
 move.l a1,0xffff0f90
next:
 moveq #0,d1
 move.b (a0)+,d1
 bmi.s raw
zeros:
 clr.b (a1)+
 dbra d1,zeros
 bra.s check
raw:
 andi.w #127,d1
copy:
 move.b (a0)+,(a1)+
 dbra d1,copy
check:
 cmpa.l #0xfffff27d,a1
 blo.s next
 move.l #0xffff5284,0xffff5280
 jmp 0x3b50
""")
        jump(data,0x3b46,addr)
        data[addr:addr+len(decode)]=decode
    return data

def row(ram,geom,n,m):
    grid=np.frombuffer(ram[0x305a:0x305a+4000],'u1')
    _,(x,y)=visible(grid,geom)
    src=ram[0x2622]+(49-ram[0x2626])*80
    g,t=groups(n),groups(m)
    mask=np.zeros(t.max()+1,bool)
    mask[t[y[g[x]==g[src]]]]=True
    return np.packbits(mask,bitorder='little').tobytes()

def capture(rams,mode):
    import profile_15 as gx
    for i,ram in enumerate(rams):
        gx.r.ram=ram
        for reach in (16,20,24,28,32):
            with contextlib.redirect_stdout(io.StringIO()):
                data=gx.measure(reach=reach)
            print(i,reach,mode,gx.v[4],gx.tick.value//7,hashlib.sha256(data[0x8934:0xb934]).hexdigest())

def run():
    rom=Path(sys.argv[1]).read_bytes()
    rams=[Path(f).read_bytes() for f in sys.argv[3:]]
    with tempfile.TemporaryDirectory() as folder:
        def child(file,label):
            args=[sys.executable,'-P',__file__,str(file),sys.argv[2],*sys.argv[3:],label]
            return subprocess.check_output(args,text=True).splitlines()
        ref=child(sys.argv[1],'baseline')
        geom=list(geometry(offsets(rom)))
        for n,m,cold in ((4,4,0),(4,2,0),(4,2,1),(2,4,0)):
            data=micro(rom,m,cold)
            for i,ram in enumerate(rams):
                mask=row(ram,geom,n,m)
                if cold:mask=pack(np.frombuffer(mask,'u1').reshape(1,-1))[2:]
                assert len(mask)<=256
                addr=0x344000+i*256
                data[addr:addr+len(mask)]=mask
            path=Path(folder,'trace.bin')
            path.write_bytes(data)
            test=child(path,'table')
            assert len(test)==len(ref)==len(rams)*5
            for line,base in zip(test,ref):
                i,r,_,a,c1,h1=base.split()
                j,q,_,b,c2,h2=line.split()
                assert (i,r,h1)==(j,q,h2)
                print(n,m,cold,i,r,c1,c2,round(100*(1-int(c2)/int(c1)),2))
if __name__=='__main__':
    if sys.argv[-1] in ('baseline','table'):
        mode=sys.argv.pop()
        rams=[bytearray(Path(p).read_bytes()) for p in sys.argv[3:]]
        for i,b in enumerate(rams):
            if mode=='table':struct.pack_into('>I',b,0xf90,0x344000+i*256)
        capture(list(map(bytes,rams)),mode)
    else:run()

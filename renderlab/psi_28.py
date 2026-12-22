"""Exercise the actual PSI selection and 222 -> Eye -> contact -> hit chain, offline.
Inputs are a personal Genesis cartridge and a personal unpacked Atari ST MAIN.
The test does not run the display, audio or tile destruction."""
from pathlib import Path
import sys
import hashlib
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A0,
                                UC_M68K_REG_A7, UC_M68K_REG_SR)


def exercise(path,st):
    u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0,0x400000)
    u.mem_map(0xffff0000,65536)
    data=Path(path).read_bytes()
    print('ST' if st else 'MD',hashlib.sha256(data).hexdigest())
    u.mem_write(0x1000 if st else 0,data)
    def write(a,value,n=2):
        u.mem_write(a,value.to_bytes(n,'big'))
    def read(a,n=2):
        return int.from_bytes(u.mem_read(a,n),'big')
    def run(pc):
        sp=0x1e0000 if st else 0xfffffe00
        u.reg_write(UC_M68K_REG_SR,0x2700)
        u.reg_write(UC_M68K_REG_A7,sp)
        write(sp,0x1efff0,4)
        u.emu_start(pc,0x1efff0,count=10000)
        assert u.reg_read(UC_M68K_REG_PC)==0x1efff0
    if st:
        assert hashlib.sha256(data).hexdigest()=='d4598fa2cf67cabed47b886dd108ed1c412313c0ba92702f734ce00dff7c15df'
        p,size,free,psi,entry,step,hit,w=0x13b34,72,0x16ecc,0x136cc,0x5ae0,52,68,38
        calls=[0x62f6,0x17088,0x9a74]
        robot,crab=0xb076,0xb710
    else:
        p,size,free,psi,entry,step,hit,w=0xffff4412,86,0xffff7c98,0xffff2a34,0x6ac2,58,74,44
        calls=[0x724e,0x150d8]
        assert read(0x7678,6)==0x4ef9000f8d24
        u.mem_write(0x7678,bytes.fromhex('4e71')*3)
        robot,crab=0xc296,0xc874
    for pc in calls:write(pc,0x4e75)
    # Confirm the complete selection, the threshold and cancellations.
    # No invisible area can be allocated in this first test (empty pool).
    write(free,free+4,4)
    if st:
        assert read(psi)==32
        write(0x4fee,255,1)
        # Stop just before drawing each of the two panels.
        write(0x5d78,0x4e75)
        write(0x59f4,0x4e75)
        from unicorn import UC_HOOK_CODE
        allowed=[]
        u.hook_add(UC_HOOK_CODE,lambda *_:allowed.append(1),begin=0x5d78,end=0x5d78)
    for charge in (29,30,31,32):
        for index in range(-1,8):
            write(psi,charge)
            if st:
                allowed.clear()
                run(0x5d62)
                assert bool(allowed)==(charge>=30)
                if allowed:
                    for j,offset in enumerate((0x5942,0x597c,0x59b6)):
                        write(offset,0 if index<0 else 4+4*(index>>j&1))
                    run(0x59b8)
            else:
                write(0xffff0f14,0,1)
                for j in range(3):write(0xffff0893+j,0 if index<0 else 1+(index>>j&1),1)
                run(0x1f9782)
            assert read(psi)==(charge if charge<30 or index<0 else 0),(charge,index,read(psi))
    print('Gate 29/30, cancelled selection, eight choices at 30, 31, 32 OK')
    counter,regen=(0x1358e,0x22d8) if st else (0xffff29ac,0x32e0)
    write(psi,0)
    for tick in range(1,64*33+1):
        write(counter,tick)
        run(regen)
        assert read(psi)==min(32,tick//64)
    print('Counter ticks 1..2112, first ready tick 1920 from phase zero, capped at 32')
    if not st:
        write(0xffff0f14,255,1)
        write(psi,30)
        run(entry)
        assert read(psi)==32
        write(0xffff0f14,0,1)
        print('Unlimited PSI keeps 32 after the attack')
    area=p+3*size
    for charge in (30,31,32):
        for dx,dz in ((256,0),(1280,0),(1280,1280),(1281,0),(0,1281)):
            u.mem_write(p,bytes(size*30))
            write(free,free+8,4)
            write(free+4,area,4)
            write(psi,charge)
            for i,(kind,life,handler) in enumerate(((0x8002,100,robot),(0x8006,20,robot),(0x811b,25,crab))):
                a=p+size*i
                for off,v in [(2,kind),(8,0x2280+(dx if i else 0)),(10,196),
                              (12,0x2280+(dz if i else 0)),(26,life),(w,128),(w+2,196)]:
                    write(a+off,v)
                write(a+step,0x1000,4)
                write(a+hit,handler,4)
            run(entry)
            assert read(psi)==0 and read(area+2)==0x8015 and read(area+26)==25
            assert read(area+w)==1152 and read(area+w+2)==512
            u.reg_write(UC_M68K_REG_A0,area)
            run(read(area+step,4))
            hp=[read(p+size*i+26) for i in range(3)]
            inside=max(dx,dz)<=1280
            assert hp==([100,65531,0] if inside else [100,20,25]),(dx,dz,hp)
            assert (read(p+size+step,4)!=0x1000)==inside
            assert read(p+2*size+step,4)==0x1000
        print(charge,'-> 0, power 25, robot 20 -> -5 (death), crab 25 -> 0 (alive),',
              'player unaffected, contact at (1280,1280), no contact at (1281,0)/(0,1281)')


if __name__=='__main__':
    exercise(sys.argv[1],False)
    if len(sys.argv)>2:exercise(sys.argv[2],True)

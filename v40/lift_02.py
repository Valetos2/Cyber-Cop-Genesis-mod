"""MC68000 unit tests. Run alongside the two real panel journeys in verify_02."""
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_READ
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_SR,
    UC_M68K_REG_A0, UC_M68K_REG_A7, UC_M68K_REG_D0, UC_M68K_REG_D3)
from build import ptr,word
from build_02 import FILES
from pathlib import Path
import sys

def test(cart,mars):
    uc=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    for p,n in [(0,len(cart)),(0xffff0000,65536),(0xa00000,0x20000)]:
        uc.mem_map(p,n)
    uc.mem_write(0,cart)
    wr=uc.mem_write
    reg=uc.reg_write
    def read(address,size=2):
        return int.from_bytes(uc.mem_read(address,size),'big')
    def bus(uc,action,addr,size,value,data):
        wr(0xa11100,word(0))
    uc.hook_add(UC_HOOK_MEM_READ,bus,begin=0xa11100,end=0xa11101)
    def call(pc,end=0x1efff0,d0=0):
        reg(UC_M68K_REG_SR,0x2700)
        reg(UC_M68K_REG_A7,0xfffffd00)
        reg(UC_M68K_REG_D0,d0)
        wr(0xfffffd00,ptr(end))
        uc.emu_start(pc,end,count=600)
        assert uc.reg_read(UC_M68K_REG_PC)==end,hex(uc.reg_read(UC_M68K_REG_PC))
    view,indicator=0xffff26b8,0xffff7dca
    loop,queue,pwm,pcm=0xffff0804,0xffff7d46,0xa15122,0xa00e6e
    wr(0xffff7d20,ptr(0xa00e58))
    for accept in (0x1f2440,0x3bd168):
        for tile in (0xb2,0xb1):
            wr(view,ptr(0x8d42))
            wr(queue,word(37))
            wr(loop,b'\xff')
            wr(0xa01f30,b'\xff')
            wr(pwm,word(0))
            reg(UC_M68K_REG_A0,indicator)
            reg(UC_M68K_REG_D3,tile)
            call(accept,accept+8)
            assert read(indicator)==tile
            quiet=tile==0xb1
            assert read(queue)==(0 if quiet else 37)
            assert read(loop,1)==(0 if quiet else 255)
            if mars:assert read(pwm)==(0x138 if quiet else 0)
            else:assert read(0xa01f30,1)==(0 if quiet else 255)
    count=0
    for panel,tile in [(0x8d42,0xb1),(0x8d42,0xb2),(0x8d42,0xb3),(0x2106,0xb1),(0x2106,0)]:
        wr(view,ptr(panel))
        wr(indicator,word(tile))
        mute=(panel,tile)==(0x8d42,0xb1)
        def empty():
            wr(queue,word(0))
            wr(pwm,word(0))
            wr(pcm,b'\x00')
        def check_fx(fx):
            if mute:assert read(queue)==read(pwm)==0
            elif mars and fx!=0x34:assert read(pwm)==0x100+fx and not read(queue)
            else:assert read(queue)==fx+1 and not read(pwm)
        for orient in (0,0x40):
            empty()
            wr(0xffff21ae,word(0))
            wr(0xffff21b0,ptr(0xffff3230))
            wr(0xffff2446,word(0x24))
            wr(0xffff3230,bytes([orient+8]))
            call(0x9d00,0x9d3a)
            assert read(0xffff3230,1)==0xa4+orient
            check_fx(0x24)
            count+=1
        for fx in range(0x24,0x36):
            empty()
            wr(0xffff7d1c,word(fx))
            call(0x150d8)
            check_fx(fx)
            count+=1
        for sample in (0x1c00,0x1e00,0x1800):
            empty()
            call(0x155b2,d0=sample)
            if mute:assert read(pwm)==read(pcm,1)==0
            elif mars and sample!=0x1800:assert read(pwm)==(0x136 if sample==0x1c00 else 0x137)
            else:assert read(pcm,1)==255
            count+=1
        wr(0xffff7d2c,word(0))
        call(0x150b4,d0=0x21)
        assert read(0xffff7d2c)==0x22
        count+=1
    print('PASS',count,'audio calls, 4 panel decisions', '32X' if mars else 'MD')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions must be enabled')
    for platform,(_,_,file) in enumerate(FILES):
        test((Path(sys.argv[1])/file).read_bytes(),platform)

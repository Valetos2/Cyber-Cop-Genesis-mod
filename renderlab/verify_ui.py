"""Compare sleep framebuffer, including overlays, against private 38t13."""
from pathlib import Path
import sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A7, UC_M68K_REG_SR

def machine(path):
    u = Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0,0x400000)
    u.mem_write(0,Path(path).read_bytes())
    u.mem_map(0xffff0000,65536)
    u.reg_write(UC_M68K_REG_SR,0x2700)
    return u

def draw(u,i,sel,mouse):
    def w(a,v,n=1):
        u.mem_write(0xffff0000+a,v.to_bytes(n,'big'))
    for b,a in enumerate((0x2710,0x2711,0x107,0x108,0x856,0x104,0x105,0x106,0x12c)):
        w(a,255 if i>>b&1 else 0)
    w(0x119,sel)
    w(0x120,i//2%4)
    w(0x26bc,i%8*32,2)
    w(0x226,int(mouse>0),2)
    w(0x200,int(mouse==2),2)
    w(0x1a2,i%9,2)
    u.mem_write(0xffff8934,b'\xa5'*12288)
    u.reg_write(UC_M68K_REG_A7,0xfffffe00)
    w(0xfe00,0x1efff0,4)
    u.emu_start(0xf7166,0x1efff0,count=90000)
    assert u.reg_read(UC_M68K_REG_PC)==0x1efff0
    return bytes(u.mem_read(0xffff8934,12288))

if __name__ == '__main__':
    old,new = map(machine,sys.argv[1:3])
    for i in range(512):
        sel = i%12 if i<256 else 4+i%5
        a,b = [draw(u,i,sel,(i//7)%3) for u in (old,new)]
        if a != b:
            raise AssertionError((i,sel,[(k//512*8,k%512//4,a[k],b[k]) for k in range(len(a)) if a[k]!=b[k]][:12]))
    print('PASS 512 sleep frames')

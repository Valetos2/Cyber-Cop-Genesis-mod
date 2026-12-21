"""Check 68k render primitives with private images. No OS, interrupts or DMA."""
from pathlib import Path
import struct,sys,hashlib
from unicorn import Uc,UC_ARCH_M68K,UC_MODE_BIG_ENDIAN,UC_HOOK_MEM_WRITE
from unicorn.m68k_const import (UC_CPU_M68K_M68000,UC_M68K_REG_PC,UC_M68K_REG_SR,
                                UC_M68K_REG_A7,UC_M68K_REG_A6,UC_M68K_REG_A0)
def verify(am,st,md):
    assert [hashlib.sha256(r).hexdigest()[:16] for r in (am,st,md)]==[
        '196078352d87e9c9','6bf2063fc28f8dbd','bb13928e4c45e2ec']
    assert am[0x13d00:0x14202]==st[0x104dc:0x109de]
    assert am[0x14222:0x15f1e]==st[0x109fe:0x126fa]
    assert am[0x1771c:0x17fca]==st[0x12cd0:0x1357e]
    for i in range(29*4):
        assert struct.unpack_from('>I',am,0x1754c+4*i)[0]-struct.unpack_from('>I',st,0x12b00+4*i)[0]==0x4a4c
    for name,r,cam,yaw,actor,start in [
        ('Amiga',am,0x8704,0x86f6,0x1b000,0x7166),
        ('Atari',st,0x4f42,0x4f34,0x1b000,0x39a8),
        ('LAB07',md,0xffff261a,0xffff260c,0xffff4468,0x44ec)]:
        u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        u.mem_map(0,0x400000)
        u.mem_map(0xdff000,0x1000)
        u.mem_map(0xffff0000,65536)
        u.mem_write(0,r)
        u.reg_write(UC_M68K_REG_SR,0x2700)
        u.reg_write(UC_M68K_REG_A6,0xdff000)
        def put(a,v,n=2):
            u.mem_write(a,v.to_bytes(n,'big'))
        def read(a,n=2):
            return int.from_bytes(u.mem_read(a,n),'big')
        def run(pc):
            put(0xfffffe00,0x3ffff0,4)
            u.reg_write(UC_M68K_REG_A7,0xfffffe00)
            u.emu_start(pc,0x3ffff0,count=50000)
            assert u.reg_read(UC_M68K_REG_PC)==0x3ffff0
        put(yaw,0)
        put(cam+8,1024);put(cam+10,220);put(cam+12,1024)
        u.mem_write(actor,bytes(0x54))
        put(actor+2,9);put(actor+8,1024);put(actor+10,116)
        put(actor+18,32);put(actor+20,58)
        dims=[]
        for dz in [2049,1025,513,257]:
            put(actor+12,1024+dz)
            u.reg_write(UC_M68K_REG_A0,actor)
            run(start)
            dims.append((read(actor),read(actor+22),read(actor+24)))
        print(name,'depth, width, height',dims)
        if r is md:
            assert dims[-2:]==[(512,64,116),(256,128,232)]
            for camp in (0,1):
                palettes=[]
                for slot in range(16):
                    put(0xffff0800,camp)
                    put(0xffff2606,slot)
                    run(0x50f4)
                    assert read(0xffff296c+18)==0
                    palettes.append(len({read(0xffff296c+i*2) for i in range(2,7)}))
                print('campaign',camp,'distinct base shades',palettes)
            put(0xffff23b0,65535)
            run(0x4ae8)
            colors=[read(0xffff2d40+4*i,4) for i in range(128)]
            assert set(colors)=={i*0x11111111 for i in range(1,8)}
            print(name,'background bands', [i for i in range(128) if not i or colors[i]!=colors[i-1]])
            continue
        assert dims==[(2048,16,29),(1024,32,58),(512,32,116),(256,32,116)]
        if r is am:
            put(0x17fd6,0x1709e,4)
            run(0x77bc)
            bounds=[read(0x171d6+8*i,1)-44 for i in range(11)]
            run(0x7988)
            put(0x17fd2,0x70920,4)
            regs=[]
            def blits(u,kind,addr,size,val,ptr):
                regs.append((read(0xdff040),read(0xdff044),read(0xdff046),read(0xdff054,4),val))
            u.hook_add(UC_HOOK_MEM_WRITE,blits,begin=0xdff058,end=0xdff059)
        else:
            put(0x13c4,0x1458,4)
            run(0x3fba)
            bounds=[];pos=0
            for i in range(7):
                pos+=read(0x1458+i*10)
                bounds.append(pos)
            run(0x41a0)
            put(0x13586,0x70300,4)
        print(name,'bands, camera height 220:',bounds)
        for left,right in [(30,96),(96,162)]:
            data=[0x500,1,0,0]
            for i,x in enumerate((left,right,right,left)):
                data.extend((x,30,110,0x500 if i==0 else 0x8500))
            u.mem_write(actor,struct.pack('>20H',*data))
            u.reg_write(UC_M68K_REG_A0,actor)
            run(0x103d2 if r is am else 0xd0ca)
        if r is am:
            assert len(regs)==10
            for i,(op,first,last,dest,size) in enumerate(regs):
                assert op==[0x30a,0x30a,0x3fa,0x3fa,0x30a][i%5]
                assert (first,last,size)==[(3,0x8000,81*64+6),(0xffff,0xe000,81*64+5)][i//5]
            print('Amiga: 2 rectangles x 5 planes; masks overlap at X=96')
        else:
            def pixel(x,y):
                a=0x70300+read(0x13594+2*y)+8*(x//16)
                return sum(((read(a+2*i)>>(15-(x%16)))&1)<<i for i in range(4))
            assert all(pixel(x,y)==(5 if 30<=x<=162 and 30<=y<=110 else 0)
                       for y in range(140) for x in range(192))
            print('ST: uniform rectangle X=30..162, Y=30..110')
if __name__=='__main__':verify(*(Path(arg).read_bytes() for arg in sys.argv[1:]))

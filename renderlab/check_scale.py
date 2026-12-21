"""Invoke the native sprite entry with the lab pointer table and clipped boxes."""
from pathlib import Path
import struct
import sys
from random import Random
from unicorn.m68k_const import UC_M68K_REG_A0
from probe import Replay


def formats(rom):
    ptrs = struct.unpack_from('>288I', rom, 0x24030c)
    strides = {rom[p+3]:p for p in range(0xec7c,0xf500,128)}
    for index in range(288):
        if index >= 283:
            stride = (44,21,11,21,11)[index-283]
            yield index,32,stride-2,{44:0x241dac,21:0x241d2c,11:0x241cac}[stride]
        else:
            size = 3200 if index == 252 else ptrs[index+1]-ptrs[index]
            # Derive a descriptor for testing from frame size. Not every
            # pose is necessarily used or spawned with this exact crop.
            width = 64 if size in (3200,864,2400) else 32
            stride = size*2//width
            h = {100:98,62:58,43:42,16:15,27:25}.get(stride,stride-2)
            yield index,width,h,strides[stride]


def draw(r, desc, rect, background):
    index,w,h,stride = desc
    x,y,width,height = rect
    r.u.mem_write(0xffff0000,r.ram)
    r.u.mem_write(0xffff40ce,b'\x7f'*192)
    r.u.mem_write(0xffff8930,b'BEGN'+background+b'END!')
    addr = 0x4468
    for off,value in [(0,400),(2,5),(14,x),(16,y),(18,w),(20,h),(22,width),(24,height),(32,index)]:
        r.write(addr+off,value)
    r.write(addr+0x4e,stride,4)
    r.write(0x23b2,0)
    r.u.reg_write(UC_M68K_REG_A0,0xffff0000+addr)
    r.run(0xe754)
    return bytes(r.u.mem_read(0xffff8930,12296)),bytes(r.u.mem_read(0xffff23b2,6))


def verify(before, after, snapshot):
    old,new = [Replay(path,snapshot) for path in (before,after)]
    bg = Random(404).randbytes(12288)
    count=0
    for spec in formats(Path(before).read_bytes()):
        idx,w,h,stride=spec
        # Small, unity, enlargement, odd alignment, crop at each edge,
        # minimum dimensions, and both low/high sides of pair threshold.
        cases=[(96,64,w//2,max(4,h//2)),(97,64,w,h),(96,64,w*2,h*2),
               (97,65,w*2+1,h*2+1),(9,109,w*3,h*3),(180,11,w*3+1,h*3),
               (96,64,4,4),(96,64,11,12),(97,64,12,24),(96,64,13,35),
               (96,64,197,320),(3,4,41,127),(190,119,20,128)]
        changed=False
        for rect in cases:
            a,hit=draw(old,spec,rect,bg)
            b,new_hit=draw(new,spec,rect,bg)
            assert a==b and hit==new_hit, (spec,rect,[(k,v,t) for k,(v,t) in enumerate(zip(a,b)) if v!=t][:6])
            assert b[:4]==b'BEGN' and b[-4:]==b'END!',(spec,rect)
            changed |= a[4:-4]!=bg
            count+=1
        assert changed, spec
    print(count,'draws / all 288 sprite slots: identical buffers and targeting entries')


if __name__ == '__main__':
    verify(*sys.argv[1:4])

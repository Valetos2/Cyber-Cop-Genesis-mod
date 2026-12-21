"""Check every address-bearing resource of LAB10 against its LAB09 input."""
import sys
import struct
from pathlib import Path
from build_10 import TITLES, END, VIS, longs, fill, columns
from probe import Replay
from unicorn.m68k_const import (UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_A0)


def title(before,after,ram):
    src=Path(before).read_bytes()
    machines=[Replay(file,ram) for file in (before,after)]
    for p,n in list(TITLES.items())+[(0x30716,0xa00)]:
        results=[]
        for t in machines:
            u=t.u
            u.mem_write(0x249c,b'\x4e\x75')  # stop at actual DMA dispatch
            u.mem_write(0xffff0000,t.ram)
            u.mem_write(0xffff8930,b'BEGN'+b'\xa5'*n+b'END!')
            for i in range(8):
                u.reg_write(UC_M68K_REG_D0+i,0x76540000+i)
                if i<7:u.reg_write(UC_M68K_REG_A0+i,0x12340000+i)
            u.reg_write(UC_M68K_REG_D0,0x12340000+n)
            u.reg_write(UC_M68K_REG_D1,0xc000)
            u.reg_write(UC_M68K_REG_A0,p)
            t.run(0x2580)
            assert u.mem_read(0xffff8930,n+8)==b'BEGN'+src[p:p+n]+b'END!',hex(p)
            regs=[u.reg_read(base+j) for base in (UC_M68K_REG_D0,UC_M68K_REG_A0) for j in range(8)]
            results.append((regs,u.mem_read(0xffff0016,8)))
        assert results[0]==results[1],(hex(p),results)
    print('68000: 6 title transfers + font control; guards, registers, DMA arguments match')


def visible(src,r):
    h,=longs(r,0x1a407e,1)
    assert longs(r,0x1a40a2,1)==(h+24000,)
    for a in (0x1a4106,0x1a5128):assert longs(r,a,1)==(h+16000,)
    assert src[VIS+16000:VIS+24000]==r[h+16000:h+24000]
    assert [v-h for v in longs(r,h+24000,8)]==[v-VIS for v in longs(src,VIS+24000,8)]
    assert src[VIS+24032:0x2b6bfa]==r[h+24032:h+0x6bfa]
    mask=longs(r,0x1a5072,1)[0]-2268
    assert r[mask:mask+16*4540]==src[0x3a62be:0x3b7e7e]
    for width,old,new in [(1,VIS,h),(2,0x335d5e,longs(r,0x1a507c,1)[0])]:
        checked=0
        for a,b in zip(longs(src,old,4000),longs(r,new,4000)):
            assert bool(a)==bool(b) and not b%2
            if not a:continue
            for p,q in zip(longs(src,a,8),longs(r,b,8)):
                end=p
                assert not q%width
                while src[end:end+width]!=b'\xff'*width:end+=width
                assert src[p:end+width]==r[q:q+end+width-p]
                checked+=1
        assert checked==824*8
    print('all near/far streams and R20/R24 masks match')


def compare(before,after,ram):
    src,r=(Path(p).read_bytes() for p in (before,after))
    assert len(r)==0x400000 and r[0x200000:0x220000]==src[0x200000:0x220000]
    assert r[END:]==src[END:] and src[:398]==r[:398] and src[400:512]==r[400:512]
    assert struct.unpack_from('>H',r,398)[0]==sum(t[0] for t in struct.iter_unpack('>H',r[512:]))&65535
    dense=r[0x1f98ce:0x1f98d3]==b'l10mx'
    tail=0x2d6d35 if dense else 0x2f8a9f
    assert r[tail:END]==fill(tail-1,END)[1:]
    title(before,after,ram)
    visible(src,r)
    anchor=longs(r,0x1ad0fa,1)[0]
    assert r[anchor-16384:anchor-1]==src[0x3b8000:0x3bbfff]
    stamps=longs(src,0x1b0000,1920)
    order=sorted(set(stamps)-{0})+[0x3ec451]
    length={p:q-p for p,q in zip(order,order[1:])}
    for p,q in zip(stamps,longs(r,0x1b0000,1920)):
        assert bool(p)==bool(q)
        if p:assert src[p:p+length[p]]==r[q:q+length[p]]
    assert src[0x1af000:0x1af780]==r[0x1af000:0x1af780]
    index=longs(r,0xe826,1)[0]
    for i,cols in enumerate(columns(src)):
        ptr=longs(r,index+4*i,1)[0]
        for s,q in zip(cols,longs(r,ptr,len(cols))):
            if dense:
                data=bytearray()
                while r[q]:
                    if r[q]<128:
                        count=r[q]
                        data+=r[q+1:q+1+count]
                        q+=count+1
                    else:
                        v=0x8eafc+(int.from_bytes(r[q:q+2],'big')&32767)
                        data+=r[v+1:v+1+r[v]]
                        q+=2
                    assert len(data)<=120
            else:
                data=r[q:q+len(s)]
            assert s==data,(i,hex(q))
    print(after,'all 475520 bytes incl. padding + 1088 chair records, header, SRAM OK')


if __name__=='__main__':
    compare(*sys.argv[1:4])

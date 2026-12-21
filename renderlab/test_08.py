"""Bit-exact comparison against LAB07. Replay captured RAM plus direct actors."""
from check_chairs import poses
from probe import Replay
from unicorn.m68k_const import UC_M68K_REG_A0
from unicorn.m68k_const import UC_M68K_REG_A4
import struct,sys
def verify(paths,snapshot):
    ref,*tests=[Replay(p,snapshot) for p in paths]
    last=None
    for group,args in poses():
        if group!=last:
            last=group
            print(group,flush=True)
            for s in tests:s.ram=ref.ram
        expected=ref.scene(3,*args,reach=16)
        for t in tests:
            pix=t.scene(3,*args,reach=16)
            assert pix==expected,(paths[tests.index(t)+1],group,args,sum(x!=y for x,y in zip(pix,expected)))
            assert t.u.mem_read(0xffff23b2,0xa0)==ref.u.mem_read(0xffff23b2,0xa0)
            if group!='sample':t.ram=t.ram[:0x1000]+bytes(t.u.mem_read(0xffff1000,2049))+t.ram[0x1801:]
    print('2072 views OK')
    ram=bytearray(ref.ram)
    ram[0x40ce:0x418e]=b'\xff'*192
    ram[0x8934:0xb934]=bytes(range(256))*48
    for s in [ref]+tests:s.u.mem_write(0xffff0000,bytes(ram))
    n=0
    for w,h in sorted({(32768//d,59392//d) for d in range(512,4097) if 32768//d<=32}):
        for idx in range(175,183):
            for par in range(2):
                for i,s in enumerate([ref]+tests):
                    s.u.mem_write(0xffff8934,bytes(ram[0x8934:0xb934]))
                    s.u.reg_write(UC_M68K_REG_A0,0xffff4468)
                    s.u.reg_write(UC_M68K_REG_A4,0xffff40ae)
                    s.u.mem_write(0xffff40ae,struct.pack('>6H',73+par,101,0,0,w,h))
                    for ofs,val in ((18,32),(20,58),(22,w),(24,h),(32,idx)):
                        s.write(0x4468+ofs,val)
                    s.write(0x4468+78,0xf1fc,4)
                    s.run(0xe81c)
                    p=s.u.mem_read(0xffff8934,12288)
                    if i==0:exp=p
                    else:assert p==exp,(paths[i],idx,w,h,par)
                n+=1
    print(n,'independent full images OK')
if __name__=='__main__':verify(sys.argv[2:],sys.argv[1])

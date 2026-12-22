"""Private shop inputs. See TEST_38T26.md.
weapons_26.py Genesis.bin Atari_MAIN.bin Amiga_code.bin CORP.EXE [26.bin]
Only the weapon locking section of each 68000 shop runs. For DOS, drive
real shop init, selection, purchase, pocket allocation and billing in 16-bit
mode. Skip hardware/refresh calls and stop the selection display after setup.
"""
import sys
import hashlib
from pathlib import Path
from unicorn import Uc,UC_ARCH_M68K,UC_ARCH_X86,UC_MODE_BIG_ENDIAN,UC_MODE_16
from unicorn.m68k_const import UC_M68K_REG_PC,UC_CPU_M68K_M68000
from unicorn.x86_const import (UC_X86_REG_CS,UC_X86_REG_DS,UC_X86_REG_SS,
                               UC_X86_REG_IP,UC_X86_REG_SP)

def shop68k(data,kind):
    load,start,stop,choice,table={
        'Genesis':(0,0xfd60,0xfd82,0xffff4412,0xffff441c),
        'ST':(0x1000,0xdc14,0xdc34,0xe200,0xe38a),
        'Amiga':(0,0x111a2,0x111c2,0x118da,0x11a64)
    }[kind]
    u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0,0x400000)
    u.mem_map(0xffff0000,65536)
    u.mem_write(load,data)
    def w(addr,v,n=2):u.mem_write(addr,v.to_bytes(n,'big'))
    def rd(addr,n=2):return int.from_bytes(u.mem_read(addr,n),'big')
    # The Genesis shop creates the offer pointers in work RAM.
    if kind=='Genesis':
        for i in range(6):w(table+4*i,0xffff4800+10*i,4)
        assert data[0x9f24:0x9f29]==b'\x3f'*5
    entries=[rd(table+4*i,4) for i in range(6)]
    assert len(set(entries))==6
    for i in range(5):
        for addr in entries:w(addr,1)
        w(choice,i)
        u.emu_start(start,stop,count=100)
        assert u.reg_read(UC_M68K_REG_PC)==stop
        assert [rd(a) for a in entries]==[65535]*5+[1]
    print(kind,'5/5 purchases lock all five gun offers, sentinel preserved')

def dos(data):
    u=Uc(UC_ARCH_X86,UC_MODE_16)
    u.mem_map(0,0x100000)
    base=0x10000
    u.mem_write(base,data[0x400:])
    rw=u.reg_write
    rw(UC_X86_REG_CS,(base+0x1ce30-0x400)>>4)
    rw(UC_X86_REG_DS,base>>4)
    rw(UC_X86_REG_SS,0x7000)
    def w(k,v):u.mem_write(base+k,v.to_bytes(2,'little'))
    def rd(k):return int.from_bytes(u.mem_read(base+k,2),'little')
    def run(p,end=0x2ce2e):
        rw(UC_X86_REG_SP,0xfefe)
        u.mem_write(0x7fefe,b'\xfe\xff')
        u.emu_start(base+p-0x400,base+end-0x400,count=50000)
        assert u.reg_read(UC_X86_REG_IP)==end-0x1ce30
    for p,n in [(0x1fc1a,5),(0x28347,5),(0x2834c,3),(0x28355,3),(0x28358,3),
                (0x283ee,3),(0x1fd8f,3),(0x1fd92,3),(0x1fd95,3)]:
        u.mem_write(base+p-0x400,b'\x90'*n)
    u.mem_write(base+0x1fc46-0x400,b'\xc3')
    w(0x3781,1)
    w(0x1947,1)
    run(0x1f5f7,0x1f621)
    run(0x1fc12)
    assert rd(0x3ad1)==1200 and not any(u.mem_read(base+0x378b,5))
    for i,balance in enumerate((1000,750,450,100,100)):
        assert rd(0x372f)==i
        run(0x1feee)
        bag=[v+1 for j in range(15) for v in u.mem_read(base+0x2b63+j*16,4) if v<5]
        count=min(i+1,4)
        assert bag==list(range(1,count+1)) and rd(0x3ad1)==balance
        flags=bytes(u.mem_read(base+0x378b,5))
        assert flags==bytes([255])*count+bytes(5-count)
        print('DOS Gun',i+1,'owned',bag,'flags',flags.hex(),'balance',balance)

if __name__=='__main__':
    expected=[
        '98838ed8d69349ab64a99e4a4e0ea72843d47b175b69fda36957283932f0aba9',
        'd4598fa2cf67cabed47b886dd108ed1c412313c0ba92702f734ce00dff7c15df',
        'ecb73452a3d35a2d0d1c324741481559e41688de0b1743979079998d3f1e96a3',
        '63dbd42ce299142e7328867ba5060f67f6982034ecf08177f4bf80668fff4097']
    inputs=[Path(p).read_bytes() for p in sys.argv[1:]]
    assert len(inputs) in (4,5)
    assert [hashlib.sha256(d).hexdigest() for d in inputs[:4]]==expected
    for k,data in zip(['Genesis','ST','Amiga'],inputs):shop68k(data,k)
    dos(inputs[3])
    if len(inputs)==5:
        assert inputs[4][0xfd60:0xfd84]==inputs[0][0xfd60:0xfd84]
        shop68k(inputs[4],'Genesis')

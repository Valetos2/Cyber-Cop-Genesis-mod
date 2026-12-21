"""Trace DOS wall-only VGA writes. Input: user's DOS CORP.EXE. No DOS startup."""
import struct,sys,hashlib
from pathlib import Path
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16,UC_HOOK_MEM_WRITE,UC_HOOK_INSN,UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_CS,UC_X86_REG_SS,UC_X86_REG_SP,UC_X86_REG_IP,
                              UC_X86_INS_OUT,UC_X86_REG_AX)
CS=0x1ca30

def trace(path):
    r=Path(path).read_bytes()
    assert hashlib.sha256(r).hexdigest()=='63dbd42ce299142e7328867ba5060f67f6982034ecf08177f4bf80668fff4097'
    u=Uc(UC_ARCH_X86,UC_MODE_16)
    u.mem_map(0,0x100000)
    u.mem_write(0,r[0x400:])
    u.reg_write(UC_X86_REG_CS,CS>>4)
    u.reg_write(UC_X86_REG_SS,0x5000)
    def w(a,v):
        u.mem_write(a,struct.pack('<H',v))
    def rd(a):
        return int.from_bytes(u.mem_read(a,2),'little')
    def run(pc,stop=0xfef0):
        u.reg_write(UC_X86_REG_SP,0xfffc)
        w(0x5fffc,stop)
        u.emu_start(CS+pc,CS+stop,count=2000000)
        assert u.reg_read(UC_X86_REG_IP)==stop,hex(u.reg_read(UC_X86_REG_IP))
    run(0x4a8,0x4c0)
    assert not rd(0x1915)
    run(0x9907)
    for level in range(16):
        w(0x1915,level)
        run(0x9eb6)
        assert rd(0xacd2)==(0 if level&1 else 65535)
    w(0x1915,0)
    run(0x5bf)
    assert rd(0xacd2)==65535
    for i in range(256):w(0x3c45+i*2,i*40)
    for i in range(64):
        if i!=1:w(0xac10+i*2,0x8552)
    for dst,src in ((0xab14,0x29fc),(0xab16,0x29ea),(0xab18,0x29ee)):
        w(dst,rd(src))
    w(0xab1a,0) # eye at mid-height; no bob
    mask=0
    calls=[]
    def port(u,addr,size,value,unused):
        nonlocal mask
        if addr==0x3ce and (value&255)==8:mask=value>>8
    def line(u,pc,size,unused):
        calls.append(u.reg_read(UC_X86_REG_AX))
    def vga(u,typ,addr,size,color,unused):
        y,b=divmod(addr-0xa0000-0xf8,40)
        assert 0<=b<24 and 0<=y<138 and size==1,(b,y,size)
        for k in range(8):
            if mask&(128>>k):pixels[y*192+8*b+k]=color&15
    u.hook_add(UC_HOOK_INSN,port,None,1,0,UC_X86_INS_OUT)
    u.hook_add(UC_HOOK_CODE,line,begin=CS+0x3ff5,end=CS+0x3ff5)
    u.hook_add(UC_HOOK_MEM_WRITE,vga,begin=0xa0000,end=0xaffff)
    for yaw in (128,112,96,144,160,192,256,0):
        w(0xab14,yaw)
        run(0x8216,0x824e)
        pair=[]
        for flag in [0,65535]:
            w(0xacd2,flag)
            pixels=bytearray(192*138)
            calls.clear()
            run(0x81f4)
            pair.append(pixels)
        diff={i%192 for i,(a,b) in enumerate(zip(*pair)) if a!=b}
        valid=[x for x in calls if x<192]
        assert diff<=set(valid)
        if yaw==128:
            assert sorted(valid)==[11,11,54,54,96,96] and diff=={11,54,96}
            assert [(pair[0][69*192+x],pair[1][69*192+x]) for x in sorted(diff)]==[(6,5),(5,4),(6,5)]
        print(yaw,'calls',valid,'X',sorted(diff))
    w(0x1915,1)
    run(0x9eb6)
    assert not rd(0xacd2)

if __name__=='__main__':trace(sys.argv[1])

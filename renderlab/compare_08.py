"""Run wall passes on identical input. Private executable data only."""
import struct,sys,hashlib
from pathlib import Path
import numpy as np
from unicorn import UC_ARCH_M68K,UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC,UC_M68K_REG_SR,
                                UC_M68K_REG_A7,UC_M68K_REG_A6,UC_M68K_REG_A0)
from probe import Replay

def ppm(name,frame):
    frame=frame.astype('u1')
    Path(name+'.ppm').write_bytes(('P6\n192 %d\n255\n'%len(frame)).encode()+frame.tobytes())

def palette(raw,addr,n,maxv):
    c=np.frombuffer(raw,'>u2',n,addr).astype(int)
    return (((c[:,None]>>np.array([8,4,0]))&15)*255//maxv)

def computer(raw,am,grid,x,z,yaw,eye):
    u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0,0x400000)
    u.mem_map(0xdff000,0x1000)
    u.mem_map(0xffff0000,65536)
    u.mem_write(0,raw)
    u.reg_write(UC_M68K_REG_SR,0x2700)
    u.reg_write(UC_M68K_REG_A6,0xdff000)
    def put(a,v,n=2):
        u.mem_write(a,v.to_bytes(n,'big'))
    def read(a,n=2):
        return int.from_bytes(u.mem_read(a,n),'big')
    def run(pc):
        put(0xfffffe00,0x3ffff0,4)
        u.reg_write(UC_M68K_REG_A7,0xfffffe00)
        u.emu_start(pc,0x3ffff0,count=700000)
        assert u.reg_read(UC_M68K_REG_PC)==0x3ffff0,hex(u.reg_read(UC_M68K_REG_PC))
    cam,ang,level=(0x8704,0x86f6,0x3ea9e) if am else (0x4f42,0x4f34,0x3e47e)
    put(ang,yaw);put(cam+8,x);put(cam+10,eye);put(cam+12,z)
    u.mem_write(level,grid)
    for i in range(50):put(level+4000+i*2,(49-i)*80)
    if am:
        put(0x17fd6,0x1709e,4)
        run(0x77bc)
        bounds=[read(0x171d6+8*i,1)-44 for i in range(11)]
        run(0x7988)
        put(0x17fd2,0x70920,4)
        planes=np.zeros(0x8000,dtype=np.uint16)
        def blit(u,kind,addr,size,val,p):
            ctrl=read(0xdff040)
            assert ctrl in (0x30a,0x3fa,0x7ca),hex(ctrl)
            dest=(read(0xdff054,4)-0x70920)//2
            start=read(0xdff04c,4)
            count=val&63
            mask=np.full(count,65535,np.uint16)
            mask[0]&=read(0xdff044);mask[-1]&=read(0xdff046)
            for _ in range(val>>6):
                b=read(start) if ctrl==0x7ca else 65535 if ctrl==0x3fa else 0
                row=planes[dest:dest+count]
                row[:] = (row & ~mask) | (b & mask)
                start+=2*count+read(0xdff062)
                dest+=count+read(0xdff066)//2
        u.hook_add(UC_HOOK_MEM_WRITE,blit,begin=0xdff058,end=0xdff059)
    else:
        put(0x13c4,0x1458,4)
        run(0x3fba)
        bounds=np.cumsum([read(0x1458+i*10) for i in range(7)])
        run(0x41a0);put(0x13586,0x70300,4)
        u.mem_write(0x70300,bytes(32000))
    for pc in ([0x66de,0x6714,0x6acc,0x69e2,0xf406] if am else [0x2ff6,0x302c,0x330e,0x3224,0xbe0a]):run(pc)
    if am:
        pix=np.zeros((140,192),int)
        for i in range(5):
            words=planes[0x15e0//2*i:0x15e0//2*(i+1)].reshape(140,20)
            pix+=np.unpackbits(words[:,4:16].astype('>u2').view('u1'),axis=1)<<i
        pal=np.vstack([np.zeros((8,3),int),palette(raw,0x12eba,24,15)])
        bg=palette(raw,0x12eea,11,15)
    else:
        def pixel(x,y):
            a=0x70300+read(0x13594+2*y)+8*(x//16)
            return sum(((read(a+2*i)>>(15-(x%16)))&1)<<i for i in range(4))
        pix=np.array([[pixel(x,y) for x in range(192)]for y in range(140)])
        pal=palette(raw,0xf79e,16,7)
        bg=palette(raw,0xf7be,7,7)
    print(am, bounds,np.unique(pix,return_counts=True),pix[70,::8])
    return pix,pal,bg,bounds
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16,UC_HOOK_MEM_WRITE,UC_HOOK_INSN,UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_CS,UC_X86_REG_SS,UC_X86_REG_SP,UC_X86_REG_IP,
                              UC_X86_INS_OUT,UC_X86_REG_AX)
CS=0x1ca30

def dos(path,x,z,yaw):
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

    # Matched 32 x 58 test header in the 2-part actor projection.
    from unicorn.x86_const import UC_X86_REG_DI, UC_X86_REG_DX
    for d in (2048,1024,768,512,256):
        a=0xb200
        w(a+0x2e,0x6000);w(a+0x30,0x200);w(0x60200,0x6240)
        w(a+4,256)
        u.reg_write(UC_X86_REG_DI,a);u.reg_write(UC_X86_REG_DX,d);u.reg_write(UC_X86_REG_AX,0)
        run(0x85e5,0x8663)
        assert [rd(a+0x2c),rd(a+0x3c)]==[(n*256-1)//(d>>2) for n in (64,98)]
        print("DOS",d,rd(a+0x2c),rd(a+0x3c))
    run(0x3d5d,0x3d80)
    w(0xab14,yaw//2);w(0xab16,x);w(0xab18,z)
    grid=b''.join(bytes([b if b==129 else 0 for b in u.mem_read(rd(0x1963+2*i),80)]) for i in range(50))
    pixels=bytearray(192*138)
    run(0x5301)
    sky=np.frombuffer(bytes(pixels),'u1').reshape(138,192)
    pixels=bytearray(192*138)
    run(0x8216,0x824e);run(0x81f4)
    pix=np.frombuffer(pixels,'u1').reshape(138,192)
    pal=np.frombuffer(u.mem_read(0x3e8d,48),'u1').astype(int).reshape(-1,3)*255//63
    print('dos background',np.unique(sky,return_counts=True))
    ppm('dos8_bg',pal[np.where(pix,pix,sky)])
    return grid,pix,pal

def genesis(path,ram,grid,x,z,yaw,eye):
    r=Replay(path,ram)
    r.u.mem_write(0xffff0000,r.ram)
    r.u.mem_write(0xffff305a,grid)
    for a,v in [(0x2606,0),(0x2622,x),(0x2624,eye),(0x2626,z),(0x441a,x),(0x441c,eye),
                (0x441e,z),(0x260c,yaw),(0x443a,yaw),(0x23b0,-1)]:
        r.write(a,v)
    for pc in (0x50f4,0x3b46,0x3b7c,0x4ae8,0xb428,0x3eb0,0x3e3a,0xdf6a,0x4584,0xcf72):r.run(pc)
    a=np.frombuffer(r.u.mem_read(0xffff8934,12288),'u1').reshape(24,128,4).transpose(1,0,2)
    pix=np.stack((a>>4,a&15),axis=-1).reshape(128,192)
    pal=palette(r.u.mem_read(0xffff296c,48),0,24,14)[:,::-1]
    bg=np.array([r.rd(0x2d40+i*4,4)&15 for i in range(128)])
    print('md',np.unique(pix,return_counts=True),pix[64,::8],np.flatnonzero(np.diff(bg)))
    return pix,pal,bg


def actors(am,st,md):
    assert [hashlib.sha256(r).hexdigest()[:16] for r in (am,st,md)]==[
        '196078352d87e9c9','6bf2063fc28f8dbd','98838ed8d69349ab']
    for name,r,source,cam,yaw,actor,start in [
        ('Amiga',am,0x6cfe,0x8704,0x86f6,0x1b000,0x7166),
        ('Atari',st,0x3540,0x4f42,0x4f34,0x1b000,0x39a8),
        ('Genesis',md,0x404c,0xffff261a,0xffff260c,0xffff4468,0x44ec)]:
        assert r[source:source+12].hex()=='317c00400012317c00620014'
        u=Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        u.mem_map(0,0x400000)
        u.mem_map(0xffff0000,65536)
        u.mem_write(0,r)
        u.reg_write(UC_M68K_REG_SR,0x2700)
        def put(a,v,n=2):
            u.mem_write(a,v.to_bytes(n,'big'))
        def read(a):
            return int.from_bytes(u.mem_read(a,2),'big')
        put(yaw,0)
        put(cam+8,1024);put(cam+10,220);put(cam+12,1024)
        u.mem_write(actor,bytes(0x54))
        put(actor+2,6);put(actor+8,1024);put(actor+10,196)
        put(actor+18,64);put(actor+20,98)
        dims=[]
        last=(0,0)
        for d in range(2048,127,-1):
            put(actor+12,1025+d)
            u.reg_write(UC_M68K_REG_A0,actor)
            put(0xfffffe00,0x3ffff0,4)
            u.reg_write(UC_M68K_REG_A7,0xfffffe00)
            u.emu_start(start,0x3ffff0,count=1000)
            assert u.reg_read(UC_M68K_REG_PC)==0x3ffff0
            assert read(actor)==d
            pair=read(actor+22),read(actor+24)
            assert all(x>=y for x,y in zip(pair,last))
            want=(65536//d,100352//d)
            if r is not md:want=(min(64,want[0]),min(196,want[1]))
            assert pair==want
            if d in (2048,1024,768,512,256):dims.append((d,*pair))
            last=pair
        print(name,dims)

if __name__=='__main__':
    folder=Path(sys.argv[1])
    actors((folder/'d2.bin').read_bytes(),(folder/'game.bin').read_bytes(),Path(sys.argv[2]).read_bytes())
    pos=tuple(map(int,sys.argv[4:7]))
    grid,pix,pal=dos(folder/'dos.bin',*pos)
    pos=(pos[0],50*256-pos[1],pos[2])
    ppm('dos8',pal[pix])
    for name in ('game','d2'):
        pix,pal,bg,bounds=computer((folder/(name+'.bin')).read_bytes(),name=='d2',grid,*pos,256)
        ppm(name+'8',pal[pix])
        # Screen begins six rows after the visible bitplane switch on
        # Amiga, ST timer data have had 5 rows subtracted already.
        cuts=np.asarray(bounds)-(6 if name=='d2' else 1)
        band=np.clip(np.searchsorted(cuts,np.arange(140),side='right')-1,0,len(bg)-1)
        ppm(name+'8_bg',np.where(pix[:,:,None]>0,pal[pix],bg[band,None,:]))
    pix,pal,bg=genesis(sys.argv[2],sys.argv[3],grid,*pos,256)
    ppm('md8',pal[pix])
    ppm('md8_bg',pal[np.where(pix,pix,bg[:,None]+16)])

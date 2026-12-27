"""Genesis Plus GX libretro. Boot, then set the same view at a fixed render count.
python renderlab/gx_robot_blue.py ROM CORE Mission_38t28.gst SLOT OUTPUT [ntsc] [bench]
Use SLOT 7, 8 or 9. Use a separate output directory for each run.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import sys
import ctypes as c
import numpy as np
from PIL import Image
from test_23 import read_ram
from test_robot_blue import level

lab=Path(__file__).parent
slot=int(sys.argv[4])
assert slot in (7,8,9)
out=Path(sys.argv[5])
out.mkdir(parents=True,exist_ok=True)
composite='ntsc' in sys.argv[6:]
snapshot=read_ram(sys.argv[3])
assert snapshot[0x446a:0x446c]==b'\x80\x1d'
with TemporaryDirectory() as tmp:
    ram=Path(tmp)/'snapshot.ram'
    ram.write_bytes(snapshot)
    grid=level(sys.argv[1],ram,slot)


def video(ptr,w,h,stride):
    global frame
    if ptr and w>=320 and h==224:
        frame=np.frombuffer(c.string_at(ptr,h*stride),np.uint16).reshape(h,-1)[:,:w]


bench=(lab/'bench.py').read_text().split('def cycle():')[0]
bench=bench.replace('lambda *a: None','video').replace(
    "v[1] = options.get(v[0],b'disabled')",
    "v[1] = (b'composite' if composite else b'disabled') "
    "if v[0]==b'genesis_plus_gx_blargg_ntsc_filter' else options.get(v[0],b'disabled')")
exec(bench)


def send(addr,data):
    c.memmove(base+addr,np.frombuffer(data,'<u2').byteswap().tobytes(),len(data))


def wr(addr,v):
    send(addr,struct.pack('>H',v&65535))


def cap(j):
    assert frame.shape==(224,640 if composite else 320)
    pic=frame.astype(np.uint32)
    fields=[(pic>>n&m)*255//m for n,m in [(11,31),(5,63),(0,31)]]
    Image.fromarray(np.stack(fields,axis=2).astype('uint8')).save(out/f'{j}.png')


def pos(x,z,yaw,pitch):
    for a,v in ((0x441a,x),(0x2622,x),(0x441e,z),(0x2626,z),
                (0x260c,yaw),(0x443a,yaw),(0x1a8,pitch),(0x1c0,pitch+70)):
        wr(a,v)


core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(5,25)
press(0,105)
press(0,240)
assert word(0x26b8)*65536+word(0x26ba)==0x2106 and word(0x800)==1
# One actor, no saved program counter, stack, video memory or old palette.
send(0x4468,snapshot[0x4468:0x4468+86]+bytes(86*32))
for k in (0x1ba0,0x441c,0x2624,0x1c0,0x4440,0x443c,0x4442,0x108,0x106,0x120,0xf16):
    send(k,snapshot[k:k+2])
wr(0xf00,2)
wr(0xf0c,8192)
wr(0xf12,8192)
wr(0xf18,0)
send(0x305a,grid)
wr(0x2606,slot)
p=struct.unpack_from('>I',rom,0x22850c+4*slot)[0]
palette=rom[p:p+32]+bytes(2)+rom[p+32:p+46]
send(0x296c,palette)
send(0x284c,palette[:32])
send(0x288c,palette[32:])
wr(0x2702,0xffff)
wr(0x4468+8,29*256+128)
wr(0x4468+12,21*256+128)
press(3,56)
wr(0x1a0,1)
wr(0x1a4,90)
wr(0x1a6,55)
coords={7:[(22,19),(22,20),(22,21),(23,8),(23,7),(21,8),(21,7),(27,28),(27,27),(27,26)],
        8:[(31,9),(32,10),(32,9),(31,8),(60,8),(59,9),(59,8),(33,12),(32,11),(30,8)]}
poses=[(253,856),(257,856),(277,856),(278,856),(258,990),
       (259,1354),(257,1900),(261,880),(257,1025),(257,1330)]
for j,(pp,dist) in enumerate(poses):
    xx,zz=(29,24 if j==6 else 21) if slot==9 else coords[slot][j]
    if slot!=9:
        pp,dist=(257,856)
    robot_z=zz*256+128
    wr(0x4468+8,xx*256+128)
    wr(0x4468+32,pp)
    wr(0x4468+12,robot_z)
    pos(xx*256+128,robot_z-dist,0,-8)
    start=word(0xf04)
    for _ in range(240):
        frames(1)
        if ((word(0xf04)-start)&65535)>=7:
            break
    else:
        raise RuntimeError('frame stuck')
    assert word(0x446a)==0x801d and word(0x4488)==pp and word(0x2606)==slot
    cap(j)
    if 'bench' in sys.argv[6:] and j in [1,6]:
        a=word(0xf04)
        frames(600)
        print('drawn',j,(word(0xf04)-a)&65535)
core.retro_unload_game()
core.retro_deinit()

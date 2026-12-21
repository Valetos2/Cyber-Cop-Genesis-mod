"""On native video callbacks. python renderlab/gx_16.py ROM gx_libretro.so [1 for Mission]"""
import sys,ctypes as c
from pathlib import Path
import numpy as np
from build_16 import BASE
import hashlib

def video(ptr,w,h,stride):
    global frame
    if ptr and w==320 and h==224:
        frame=np.frombuffer(c.string_at(ptr,h*stride),np.uint16).reshape(h,-1)[:,:w]

exec(Path(__file__).with_name('bench.py').read_text().split('def cycle():')[0].replace('lambda *a: None','video'))
new=hashlib.sha256(rom).hexdigest()!=BASE
camp=int(sys.argv[3]) if len(sys.argv)>3 else 0
core.retro_set_controller_port_device(1,2)
def byte(offset):return c.c_ubyte.from_address(base+(offset^1)).value
def view():return word(0x26b8)*65536+word(0x26ba)
def click(key,wait=36):
    mouse[key]=1
    frames(2)
    mouse[key]=0
    frames(wait)
def sweep(dx,dy,n,area):
    mouse[0],mouse[1]=dx,dy
    images=[]
    for _ in range(n):
        frames(1)
        images.append(frame[area].copy())
    mouse[0],mouse[1]=0,0
    frames(20)
    return sum(not np.array_equal(a,b) for a,b in zip(images,images[1:]))
def go(x,y):
    # No RAM writes; send actual packets.
    for _ in range(10):
        dx=x-word(0x1a4)
        dy=y-word(0x1a6)
        if dx==dy==0:return
        mouse[0],mouse[1]=(max(-35,min(35,a)) for a in (dx,dy))
        frames(1)
        mouse[0]=mouse[1]=0
        frames(16)
    assert (word(0x1a4),word(0x1a6))==(x,y)

frames(900)
press(3,120)
if camp:press(5,25)
press(0,105)
press(0,200)
assert word(0x800)==camp and view()==0x2106 and word(0x200)==1
click(5,40)
assert word(0x1a0)==1
changes=sweep(1,0,65,np.s_[50:90,145:238])
print('world: changes in 64 intervals',changes, 'end',word(0x1a4))
assert word(0x1a4)==225
if new:assert changes==64
# Leave the world for the right HUD, then reverse direction.
go(289,80)
assert byte(0x29ca)==9 and word(0x29ce)==289+116
go(164,80)
assert byte(0x29ca)==5 and word(0x29ce)==164+120
press(3,60)
assert view()==0x7070
press(5,30)
assert byte(0x862) and word(0x29c8)==0
frames(12)
assert word(0x29c8)==0
go(155,76)
assert not byte(0x862) and word(0x29c8)==76+124
changes=sweep(1,0,41,np.s_[63:100,145:222])
print('sleep: changes in 40 intervals',changes)
if new:assert changes==40
press(3,90)
assert view()==0x2106 and word(0x1a0)==1
# One short click on a stationary HUD square, one short click on an eye.
go(27,20)
click(2)
assert byte(0x890)==255
go(288,40)
click(2)
assert byte(0x893)==1
go(27,20)
click(2)
assert not byte(0x890)
click(5)
assert not word(0x1a0)
yaw=word(0x260c)
mouse[0]=4
frames(15)
mouse[0]=0
frames(22)
assert word(0x260c)!=yaw and not word(0x1a0)
print('HUD crossings, mouse/pad/sleep, single clicks and mouselook OK')
core.retro_unload_game()
core.retro_deinit()

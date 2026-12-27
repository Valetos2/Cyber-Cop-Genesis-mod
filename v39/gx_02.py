"""Genesis Plus GX. python v39/gx_02.py 39t02.bin gx.so 39t01.gs1
Boot the cartridge, transplant the Parking scene, then hold pad Down.
The GST CPU/VDP state and stack are deliberately not imported.
"""
from pathlib import Path
import struct
import sys

lab=Path(__file__).resolve().parents[1]/'renderlab'
sys.path.insert(0,str(lab))
from test_23 import read_ram

if not __debug__:
    raise SystemExit('Enable assertions for the test suite')

ram=read_ram(sys.argv[3])
sys.argv[3]='0'
__file__=str(lab/'gx_24.py')
exec(Path(__file__).read_text().split('if camp==5:')[0])


def saved(k):
    return struct.unpack_from('>H',ram,k)[0]


def place():
    # Saved yaw is the wall pass yaw. The character can be facing
    # the opposite way temporarily while taking a backward step.
    for a,b in [(0x441a,0x2622),(0x441e,0x2626),(0x260c,0x443a)]:
        wr(a,saved(a))
        wr(b,saved(a))


assert saved(0x1ba0)==0x636c and saved(0x800)==0 and saved(0x2606)==6
core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(0,105)
press(0,240)
assert view()==0x2106 and word(0x800)==0
for a,n in [(0x305a,4000),(0x4468,86*33),(0x296c,48),(0x284c,32),(0x288c,16)]:
    c.memmove(base+a,np.frombuffer(ram[a:a+n],'<u2').byteswap().tobytes(),n)
for a in (0x2606,0x1ba0,0x441c,0x2624,0x1a8,0x1c0,0x4440,0x443c,
          0x4442,0x108,0x106,0x120,0xf16,0xf00,0xf0c):
    wr(a,saved(a))
wr(0x2702,0xffff)
wr(0xf12,saved(0xf0c))
wr(0xf18,0)
place()
frames(65)
place()
frames(25)
hits=set()
for _ in range(1024):
    frames(1,5)
    assert view()==0x2106 and word(0x1ba0)==0x636c
    x=word(0xf20)
    if not 0x4700<=x<0x4e00:
        continue
    assert not byte(0xe84)
    objects={(byte(p+8),byte(p+12)) for p in range(0x6bcc,word(0x6bca),86)
             if word(p+2)==7 and word(p+32)==184}
    if {(54,44),(54,48)} <= objects:
        hits.add(x>>8)
print('backward x',hex(word(0x441a)),'cells with both distant barrels',sorted(hits))
assert word(0x441a)>0x4d00 and set(range(71,78))==hits
core.retro_unload_game()
core.retro_deinit()

"""Run from a private folder, with a Genesis Plus GX libretro core."""
import ctypes as c
from pathlib import Path
import sys
import tempfile
from probe import Replay, verify

rom = Path(sys.argv[1]).read_bytes()
core = c.CDLL(sys.argv[2])
V,I,B,L,H,P = c.c_void_p,c.c_uint,c.c_bool,c.c_size_t,c.c_int16,c.c_char_p


class Game(c.Structure):
    _fields_ = [('path',P),('data',P),('size',L),('meta',P)]


pad = ()
mouse = [0]*16


def input_state(i,d,j,k):
    if i == 1 and d == 2 and k < len(mouse):
        return mouse[k]
    return int(i == 0 and k in pad)


log = c.CFUNCTYPE(None,I,P)(lambda x,y: None)
options = {}


def env(k,p):
    if k==16:
        v = c.cast(p,c.POINTER(P))
        i = 0
        while v[i]:
            options[v[i]] = v[i+1].split(b'; ')[-1].split(b'|')[0]
            i += 2
        return True
    if k==27:
        c.cast(p,c.POINTER(V))[0] = c.cast(log,V)
        return True
    if k==10:
        return True
    if k in (3,17):
        c.c_bool.from_address(p).value = False
        return True
    if k in (9,30,31):
        c.cast(p,c.POINTER(P))[0] = b'.'
        return True
    if k==15:
        v = c.cast(p,c.POINTER(P))
        v[1] = options.get(v[0],b'disabled')
        return True
    return False


refs = []
for name,types,fn in [
        ('environment',(B,I,V),env),
        ('input_poll',(None,),lambda: None),
        ('input_state',(H,I,I,I,I),input_state),
        ('video_refresh',(None,V,I,I,L),lambda *a: None),
        ('audio_sample_batch',(L,V,L),lambda buf,n:n),
        ('audio_sample',(None,H,H),lambda a,b:None)]:
    cb = c.CFUNCTYPE(*types)(fn)
    refs.append(cb)
    getattr(core,'retro_set_'+name)(cb)
core.retro_init()
game = Game(str(Path(sys.argv[1]).resolve()).encode(),rom,len(rom),None)
assert core.retro_load_game(c.byref(game))
core.retro_set_controller_port_device(0,513)
core.retro_get_memory_data.restype = V
base = core.retro_get_memory_data(2)
assert base and core.retro_get_memory_size(2)==65536 and sys.byteorder=='little'


def word(a):
    return H.from_address(base+a).value & 65535


def frames(n,*buttons):
    global pad
    pad = buttons
    for _ in range(n):
        core.retro_run()


def press(button,n):
    frames(9,button)
    frames(n)


def cycle():
    frames(15,1)
    frames(9,1,11)
    frames(70)


def measure(name,y,p,x=14.5,z=12.5,reach=16):
    n = core.retro_serialize_size()
    snap = c.create_string_buffer(n)
    assert core.retro_serialize(snap,n)
    for m in (range(4) if p else (0,2)):
        assert core.retro_unserialize(snap,n)
        for adr,v in [(0x441a,int(x*256)),(0x441e,int(z*256)),(0x260c,y),(0x443a,y),
                      (0x1a8,p),(0x1c0,p+70),(0x23b0,-1),(0xf00,m),(0xf0c,reach<<8)]:
            H.from_address(base+adr).value = v
        frames(85)
        assert word(0xf00)==m and word(0x1a8)==p&65535
        a,b = word(0xf04),word(0x2798)
        frames(600)
        assert (word(0x2798)-b)&65535 == 600
        assert word(0xf0c)==reach<<8
        print(name,m,(word(0xf04)-a)&65535)
    assert core.retro_unserialize(snap,n)


def menus():
    def click(x,y,button=2):
        for offset,value in [(0x1a4,x),(0x1a6,y),(0x1a0,1)]:
            H.from_address(base+offset).value = value
        frames(10)
        mouse[button] = 1
        frames(14)
        mouse[button] = 0
        frames(17)

    core.retro_set_controller_port_device(1,2)
    frames(900)
    press(3,120)
    for _ in range(3): press(5,25)
    press(0,100)
    def style():
        return (word(0x108)>>8,word(0xf16)>>8)
    for _ in range(4): press(5,15)
    assert style()==(0,0)
    for key,expected in [(6,(255,255)),(7,(0,0)),(0,(255,0))]:
        press(key,20)
        assert style()==expected,(key,style())
    for _ in range(2): press(5,15)
    assert word(0x4416)==6
    press(0,15)
    press(5,15)
    press(7,15)
    assert word(0x4416)==7 and word(0xf12)==0x1800
    press(3,120)
    for _ in range(3): press(4,20)
    press(0,180)
    assert (word(0xf00),word(0xf0c))==(2,0x1800)
    assert style()==(255,0)
    press(2,30)
    press(0,35)
    for row in (1,2,3,11,12,13,14,10,4):
        press(5,20)
        assert word(0x118)&255==row
        if row==3:
            press(7,20)
            assert style()==(0,255),style()
            press(6,20)
            assert style()==(255,0),style()
            click(180,55)
            assert style()==(0,255),style()
            click(180,55,3)
            assert style()==(255,0),style()
    press(4,20)
    assert word(0x118)&255==10
    press(5,20)
    click(180,50)
    assert word(0xf14)>>8==255 and word(0x104)==0
    click(180,34)
    assert word(0xf14)>>8==255 and word(0x104)>>8==255
    press(5,20)
    press(0,20)
    assert word(0xf14)>>8==0 and word(0x104)>>8==255
    press(4,20)
    press(4,20)
    assert word(0x118)&255==10
    click(198,78)
    assert word(0xf00)==3
    click(198,90)
    assert word(0xf0c)==0x1000
    click(198,106)
    assert not word(0x200)
    click(198,106)
    assert word(0x200)
    click(198,122)
    assert word(0x1a2)==7
    press(3,60)
    assert word(0x26ba)==0x2106 and word(0xf0c)==0x1000
    print('PASS options, launch, sleep, cheat navigation, mouse, slider, resume')


if '--menus' in sys.argv:
    menus()
    core.retro_unload_game()
    core.retro_deinit()
    sys.exit()

frames(900)
press(3,120)
press(0,180)
assert word(0x26c)==0x100 and word(0x0f00)==3
with tempfile.TemporaryDirectory() as folder:
    data = c.string_at(base,65536)
    ram = bytearray(len(data))
    ram[::2],ram[1::2] = data[1::2],data[::2]
    path = Path(folder,'private.ram')
    path.write_bytes(ram)
    verify(Replay(sys.argv[1],path))
assert word(0xf0c)==0x1400 and word(0x441a)==0x2080
for length in (20,24,16):
    measure('gallery'+str(length),0,0,x=32.5,reach=length)
    measure('tilt'+str(length),0,40,x=32.5,reach=length)
    frames(75,8)
    frames(40)
    assert word(0xf0c)=={16:20,20:24,24:16}[length]<<8
frames(15,1)
frames(13,1,10)
frames(80)
assert word(0x441a)==0xe80 and word(0xf0c)==0x1400
measure('start',0,0)
measure('yaw',48,40)
measure('corner',66,-60,14.5,15)
measure('up',64,-80)
cycle()
assert word(0x3a18)>>8==0 and word(0x38d8)>>8==0x84
measure('one',0,0)
cycle()
assert word(0x3a18)>>8==word(0x38d8)>>8==0
measure('two',0,0)
measure('chairs',100,40,14.5,18.3)
core.retro_unload_game()
core.retro_deinit()

"""Genesis Plus GX libretro: gx_25.py 25.bin ./gx.so CASE
0..2 Screen 1..3 with B, 3 manual Scanman, 4 Y, 5 mouse, 6 shot,
7 three jumps on L4 (one temporary crate in RAM), 8..10 Mission pad,
11..12 Drink and Medi Kit, 13 manual Scanman after closing Screen 3.
Equipment / map setup is injected. Gameplay uses the input callbacks.
"""
from pathlib import Path
from arena import at
exec(Path(__file__).with_name('gx_24.py').read_text().split('if camp==5:')[0])

if camp not in (5,7):core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
if 8<=camp<=10:press(5,25)
press(0,105)
press(0,200)
assert view()==0x2106 and word(0x800)==int(8<=camp<=10)


def equipment(ids,slot):
    for i in range(52):wr(0x2f50+i,ids[i] if i<len(ids) else 255,1)
    wr(0x2740,slot)
    wr(0x21ba,ids[slot])
    wr(0x202a,0x56a8,4)
    wr(0x138,255,1)
    frames(24)


def jump_demo():
    from visibility_16 import floors
    frames(14)
    grid=bytearray(next(d for a,b,d in floors(rom) if (a,b)==(0,11)))
    assert grid[at(20,25)]==0
    grid[at(20,25)]=0x99
    def send(p,data):
        c.memmove(base+p,np.frombuffer(data,'<u2').byteswap().tobytes(),len(data))
    send(0x305a,grid)
    send(0x4468,bytes(0x4f7e-0x4468))
    for p,v in [(0x800,0),(0x2606,11),(0x441a,5580),(0x2622,5580),
                (0x441e,6528),(0x2626,6528),(0x260c,768),(0x443a,768),
                (0x1a8,0),(0x1c0,70),(0xf00,0)]:wr(p,v)
    frames(40)
    def report(where,height):
        pos=[word(a) for a in (0x441a,0x441e,0x441c,0x2624)]
        print(where,pos)
        assert pos[2]==height and word(0x243e)==0 and pos[3]<=511
    mouse[1]=76
    frames(1)
    mouse[1]=0
    frames(60)
    report('floor',110)
    for x,name,y in [(5415,'crate',223),(5160,'desk',239),(4908,'chair',343)]:
        frames(13,1)
        for _ in range(100):
            if word(0x441a)<=x:break
            frames(1,4)
        frames(86)
        report(name,y)
    for i in range(24):
        mouse[0]=16
        frames(1)
        mouse[0]=0
        frames(9)
    frames(91)
    assert word(0x443a)==128 and word(0x1a8)==76
    report('after turning',343)
    # Walk to a coordinate. A fixed number of video fields may end
    # one simulation tick earlier or later when rendering cost changes.
    def walk_to(x):
        for _ in range(100):
            if word(0x441a)>=x:return
            frames(1,4)
        raise AssertionError(('did not reach',x,word(0x441a)))
    walk_to(4920)
    frames(85)
    report('back on desk',239)
    walk_to(5050)
    frames(100)
    report('back on floor',110)


if camp==7:
    jump_demo()
elif camp in (11,12):
    press(3,40)
    equipment([18,20,19,21,0,6],camp-11)
    gauge=0x272e if camp==11 else 0x272c
    row=frame[144:152,120:232].copy()
    assert byte(0xf3c)==word(gauge)==3
    expiry=word(0x13a)
    press(0,45)
    assert view()==0x2106 and word(0x13a)==expiry!=0
    assert byte(0xf3c)==word(gauge)==2
    assert not np.array_equal(row,frame[144:152,120:232])
elif camp==13:
    press(3,40)
    equipment([25,26,27,6,28],2)
    press(0,45)
    assert word(0x217e)==20 and word(0x202c)==0x5a0a
    for k in (4,4,0,3,3):press(k,28)
    assert view()==0x2106
    equipment([25,26,27,6,28],4)
    press(0,45)
    assert word(0x21ba)==25 and word(0x2178)*65536+word(0x217a)==0
    press(0,45)
    assert word(0x217e)==0 and word(0x202c)==0x5a0a and word(0x2180)==8
elif camp==6:
    equipment([0,18,20,6],0)
    assert word(0x2a2e)==byte(0xf3c)==127
    expiry=word(0x13a)
    name=frame[144:152,160:208].copy()
    digits=frame[144:152,208:232].copy()
    press(0,24)
    assert word(0x2a2e)==byte(0xf3c)==124
    assert word(0x13a)==expiry!=0
    assert np.array_equal(name,frame[144:152,160:208])
    assert not np.array_equal(digits,frame[144:152,208:232])
else:
    assert camp in (0,1,2,3,4,5,8,9,10)
    if camp not in (4,5):press(3,40)
    slot=camp if camp<=3 else camp-8 if camp>=8 else 2
    equipment([25,26,27,28,6],slot)
    if camp==5:
        click(5,32)
        go(225,160)
        click(2,70)
    else:
        press(9 if camp==4 else 0,45)
        if camp==3:
            assert word(0x21ba)==25
            press(0,45)
            slot=0
    assert view()==0x87c8 and word(0x1ca)==0x597e
    assert word(0x21ba)==slot+25 and word(0x217e)==slot*10
    assert word(0x2178)*65536+word(0x217a)==(0x2483dc if camp>=8 else 0x792f4)
    assert byte(0xf3d)==0 and word(0x217c)==4 and word(0x2180)==8
    if camp==5:
        go(148,114)
        click(2,52)
    else:
        assert word(0x202c)==0x5a0a
        for k,node in [(4,0x5a32),(4,0x5a6e),(0,0x5a6e),(4,0x5a82),
                       (0,0x5a82),(5,0x5a6e),(5,0x5a32),(6,0x5a46),(0,0x5a46)]:
            press(k,26)
            assert word(0x202c)==node
            if k==0:assert word(0x2180)==(6 if node==0x5a6e else 8)
    assert word(0x217c)==6
print('Case',camp,'OK')

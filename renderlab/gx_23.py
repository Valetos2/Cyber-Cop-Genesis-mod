"""Genesis Plus GX libretro. Usage: gx_23.py 23.bin gx.so CASE
CASES 0-1 reproduce pad issues, 2-4 sleep pages, 5 built-in cheat, 6-7 PSI.
Uses the actual controller callbacks after injecting equipment or mouse mode.
"""
from pathlib import Path
exec(Path(__file__).with_name('gx_16.py').read_text().split('frames(900)')[0])


def wr(a, v, n=2):
    for i,x in enumerate(v.to_bytes(n,'big')):
        c.c_ubyte.from_address(base+((a+i)^1)).value=x


def select(item):
    wr(0x2f50,item,1)
    wr(0x21ba,item)
    wr(0x2740,0)
    wr(0x202a,0x56a8,4)


if camp==5:
    frames(135,4,7,0,8)
    assert byte(0x270f)==255
    frames(450)
    press(3,200)
    press(0,105)
    press(0,220)
    frames(80)
    assert byte(0x270f)==255 and word(0x26bc)==0xe0
    print('P1 Up+Right+B+C OK')
    raise SystemExit
if camp<=2:
    core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(0,105)
press(0,200)
assert view()==0x2106
if camp in (0,1):
    press(3,40)
    if camp==0:
        select(13)
        frames(14)
        frames(10,0)
        frames(8,7)
        frames(25)
        assert byte(0x26e4) and word(0x202c)==0x56bc
    else:
        select(0)
        wr(0x2f51,6,1)
        wr(0x2a2e,1)
        frames(16)
        press(0,40)
        assert view()==0x8680
        for i in range(10):
            frames(4,0)
            frames(3)
            if view()==0x2106:
                break
        frames(50)
        assert view()==0x2106 and word(0x2a2e)==127
        press(0,30)
        assert word(0x2a2e)==124
elif camp in (2,3,4):
    if camp==3:
        wr(0x200,0)
    press(2 if camp!=4 else 3,60)
    if camp!=4:
        press(0,60)
    assert view()==0x7070 and byte(0x119)==0
    rows=[15,9,8,7,6,5,4,[13,14,10][camp-2]]
    for key,order in ((4,rows),(5,rows[-2::-1]+[0])):
        for index in order:
            press(key,28)
            assert byte(0x119)==index,(key,index,byte(0x119))
elif camp in (6,7):
    click(5,40)
    go(27,20)
    click(2)
    assert byte(0x890) and word(0x7d1c)==42
    for (x,y),n in zip([(288,40),(280,56),(296,56)],(2,2,2) if camp==7 else (1,1,2)):
        go(x,y)
        for _ in range(n):
            click(2)
    go(290,116)
    mouse[2]=1
    frames(2)
    mouse[2]=0
    colors=[]
    for _ in range(40):
        frames(1)
        if word(0x2702):
            colors.append(word(0x28cc))
    assert not byte(0x890) and (0x60 if camp==7 else 0x600) in colors,colors
else:
    raise ValueError('Choose case 0..7')
print('Case',camp,'OK')

"""Genesis Plus GX libretro. Usage: gx_24.py 24.bin gx.so CASE
CASES 0-1 reproduce pad issues, 2-4 sleep pages, 5 built-in cheat, 6-13 PSI, 14-15 terminal, 16-17 GS2.
Pass 38t23.gs2 as the fourth argument to cases 16 and 17 (x86-64 GX core in notes).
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
if camp<=2 or camp>=14:
    core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(0,105)
press(0,200)
assert view()==0x2106
if camp in (0,1):
    press(3,40)
    if camp==0:
        select(14)
        frames(14)
        frames(10,0)
        frames(8,7)
        frames(25)
        assert byte(0x26de) and word(0x202c)==0x56bc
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
elif 6<=camp<=13:
    click(5,40)
    go(27,20)
    click(2)
    assert byte(0x890) and word(0x7d1c)==42
    for (x,y),n in zip([(288,40),(280,56),(296,56)],tuple(1+((camp-6)>>i&1) for i in range(3))):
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
    assert not byte(0x890) and not byte(0x270a) and view()==0x2106
    if camp in (7,10,13):
        assert {7:0xccc,10:0x600,13:0x60}[camp] in colors,colors
    if camp==6:
        assert byte(0x26e5) and word(0x441c)==260
elif camp in (14,15):
    press(3,40)
    for i,k in enumerate([29,6,0]):
        wr(0x2f50+i,k,1)
    wr(0x2a26,256)
    wr(0x2a2e,1)
    # Enter the native terminal handler on the next game update.
    wr(0x26b8,0x7b86,4)
    frames(76)
    def slot(i):
        wr(0x2740,i)
        wr(0x21ba,byte(0x2f50+i))
        wr(0x202a,0x56a8,4)
        frames(16)
    slot(0)
    frames(9,0)
    frames(45)
    assert view()==0x7c42 and word(0x7e62)==0x9a and word(0x21ba)==6
    if camp==15:
        slot(2)
        frames(9,0)
        frames(45)
        assert view()==0x8680
        frames(9,0)
        frames(110)
        assert view()==0x7c42 and word(0x7e62)==0x9a and word(0x21ba)==6
        assert word(0x2a26)==130 and word(0x2a2e)==127
    frames(9,0)
    frames(85)
    assert view()==0x2106 and word(0x2a26)==512 and word(0x2a2e)==127
elif camp in (16,17):
    # Gens RAM and CPU registers only. Pinned GX mapped address of m68k_set_reg.
    from hashlib import sha256
    assert sha256(Path(sys.argv[2]).read_bytes()).hexdigest()=="c9298fda5b6d3d9ea09d8c34655e249458cf38a478f95fea6cbd20cd41474694"
    put=c.CFUNCTYPE(None,I,I)(c.cast(core.retro_run,V).value-0x3f06c0+0x3b90a0)
    data=Path(sys.argv[4]).read_bytes()
    ram=data[0x2478:0x12478]
    assert len(ram)==65536
    c.memmove(base,np.frombuffer(ram,'<u2').byteswap().tobytes(),65536)
    def g(p,n=4):return int.from_bytes(data[p:p+n],'little')
    put(17,g(0xd0,2))
    for k in range(16):put(k,g(0x80+4*k))
    put(16,g(0xc8))
    frames(18)
    assert word(0x21ba)==21 and word(0x202c)==0x5694
    frames(10,7)
    frames(24)
    assert word(0x202c)==0x56a8 and word(0x272c)==3
    if camp==17:wr(0x272c,2)
    frames(9,0)
    frames(45)
    assert view()==(0x8476 if camp==17 else 0x2106) and word(0x21ba)==21
    if camp==17:
        assert word(0x272c)==2
        frames(9,0)
        frames(45)
        assert view()==0x2106 and word(0x272c)==3
else:
    raise ValueError('Choose case 0..17')
print('Case',camp,'OK')

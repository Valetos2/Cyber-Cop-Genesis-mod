"""Genesis Plus GX libretro. gx_26.py 26.bin gx.so CASE
0 = front, 1 = sleep, 2 = 3F (optional PNG folder after CASE). Test actual mouse button packets. D-pad sets
the front highlight. Sleep pointer positioning uses RAM for repeatability.
"""
from pathlib import Path
exec(Path(__file__).with_name('gx_24.py').read_text().split('if camp==5:')[0])

def state():
    return (byte(0x2710),byte(0x2711),word(0x10a),
            0 if byte(0x107) else byte(0x120)+1,
            int(bool(byte(0x108)))+2*int(bool(byte(0xf16))),byte(0x856),
            word(0xf00)&1 if camp else byte(0xf10),
            word(0xf0c if camp else 0xf12)>>8,word(0x200),word(0x1a2))

def position(x,y):
    wr(0x1a4,x)
    wr(0x1a6,y)
    wr(0x1a0,1)
    frames(16)

def step(i,button):
    old=state()
    click(button,32 if camp else 22)
    result=state()
    assert all(v==old[j] for j,v in enumerate(result) if j!=i),(i,old,result)
    return result[i]

def corridor():
    from visibility_16 import floors
    from arena import at
    import struct
    # The original 3F layout and one actual crab in its own slot.
    # Do not let the other actors advance into the comparison.
    _,_,data,actors=next(r for r in floors(rom,True) if r[:2]==(0,2))
    grid=bytearray(data)
    crab=bytearray(len(actors))
    i=next(i for i in range(0,len(actors),86) if actors[i+2:i+4]==b'\x81\x1b')
    crab[i:i+86]=actors[i:i+86]
    assert grid[at(52,17)]==0x91
    def send(addr,data):
        c.memmove(base+addr,np.frombuffer(data,'<u2').byteswap().tobytes(),len(data))
    core.retro_set_controller_port_device(1,1)
    frames(900)
    press(3,120)
    press(0,105)
    press(0,230)
    # $50F4 normal floor palette, main campaign, slot 2.
    p=struct.unpack_from('>I',rom,0x10b8c+8)[0]
    palette=rom[p:p+32]+bytes(2)+rom[p+32:p+46]
    send(0x296c,palette)
    send(0x284c,palette[:32])
    send(0x288c,palette[32:])
    wr(0x2702,0xffff)
    def take(x,z,r,active,name):
        grid[at(52,17)]=0x91 if active else 0xd1
        send(0x305a,grid)
        send(0x4468,crab)
        for k,v in [(0x800,0),(0x2606,2),(0x441a,x),(0x2622,x),
                    (0x441e,z),(0x2626,z),(0x260c,256),(0x443a,256),
                    (0x1a8,0),(0x1c0,70),(0xf00,2),(0xf0c,r<<8),(0xf12,r<<8)]:
            wr(k,v)
        frames(84)
        a=0x4468+i
        assert word(a+2)==0x811b and word(a+32) in (57,58,59)
        assert word(a)==word(a+8)-x-1
        print(name,'depth',word(a),'range',word(0xf0c),'frame',word(a+32))
        if len(sys.argv)>4:
            from PIL import Image
            out=Path(sys.argv[4])
            out.mkdir(parents=True,exist_ok=True)
            pic=frame.astype(np.uint32)
            fields=[(pic>>n&m)*255//m for n,m in [(11,31),(5,63),(0,31)]]
            Image.fromarray(np.stack(fields,axis=2).astype('uint8')).save(out/(name+'.png'))
    take(10880,3660,16,True,'3F_R16')
    take(10880,3660,32,True,'3F_R32')
    take(10880,3660,32,False,'3F_R32_real')
    take(9088,3686,32,True,'3F_R32_both_28')
    take(9088,3686,32,False,'3F_R32_real_28')
    print('3F crab and projector PASS')

if camp==2:
    corridor()
    raise SystemExit

assert camp in (0,1)
frames(900)
press(3,120)
if not camp:
    for _ in range(3):press(5,25)
    press(0,100)
else:
    press(0,105)
    press(0,200)
    press(3,70)
    assert view()==0x7070

# All new ordered options belong here. Include the two named renderer
# modes. Preserve old mouse handling on switches and old pad directions.
ordered={2:(0,25,1),3:(0,4,1),4:(0,3,1),6:(0,1,1),7:(16,32,4),9:(0,8,1)}
count=0
for i,y in enumerate((22,34,None,46,58,70,82,94,106,124)):
    if camp:
        if y is None:continue
        position(180,y)
    else:
        assert word(0x4416)==i
    v=state()[i]
    if i in ordered:
        lo,hi,inc=ordered[i]
        for button,end,sign in [(2,hi,1),(3,lo,-1),(2,hi,1)]:
            for j in range(abs(v-end)//inc+1):
                v=max(lo,min(hi,v+sign*inc))
                got=step(i,button)
                count+=1
                assert v==got,(i,button,v,got)
        print('ordered row',i,'bounds',lo,hi,'OK')
    else:
        # In front the mouse leaves toggle rows alone. In sleep both
        # mouse buttons toggle. Check identical starting and ending state.
        assert step(i,2)==(v^(1 if i==8 else 255) if camp else v)
        assert step(i,3)==v
        print('switch',i,'OK')
    if not camp:press(5,25)
if camp:
    # A click near the opposite end at the upper stop cannot jump there.
    position(100,124)
    assert step(9,2)==8
    for start,finish,target in [(181,98,0),(98,217,8)]:
        position(start,124)
        mouse[2]=1
        frames(15)
        assert word(0x240)>1
        position(finish,124)
        assert word(0x240)==1
        mouse[2]=0
        frames(35)
        assert not word(0x240) and state()[9]==target,(state(),target)
    print('sleep tap and both slider drag endpoints OK')
else:
    assert word(0x4416)==10
print('case',camp,'ordered mouse actions',count,'PASS')

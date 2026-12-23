"""gx_32.py ROM gx.so profile [capture-dir]. Profile selects injected PSI timing test."""
from pathlib import Path
import sys
import test_24
__file__=str(Path(test_24.__file__).with_name("gx_24.py"))
exec(Path(__file__).read_text().split("if camp==5:")[0])
core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(0,105)
press(0,200)
assert view()==0x2106
frames(50)
if len(sys.argv)>4:
    from PIL import Image
    for item,p,name,base_x,chars in [(18,0x272e,'Drink',160,5),(20,0x272c,'Medi_Kit',152,8)]:
        for count in (3,2,1,0):
            select(item)
            wr(p,count)
            wr(0x138,255,1)
            frames(24)
            idx=base_x+chars*8
            assert byte(0xf3c)==count and word(0x13a)
            assert np.all(frame[144:152,idx:idx+16]==frame[144:152,idx:idx+1])
            assert np.any(frame[144:152,idx+16:idx+24]!=frame[144:152,idx:idx+1])
            if count==3:
                rgb=np.stack([(frame.astype('uint32')>>i&31)*255//31 for i in (11,6,0)],axis=-1).astype('uint8')
                Image.fromarray(rgb).save(Path(sys.argv[4])/(name+'.png'))
            print(name,count,'X',base_x,'digit',idx+16)
    core.retro_unload_game()
    core.retro_deinit()
    raise SystemExit
wr(0x2a38,camp)
wr(0x2a34,0)
wr(0xf98,0)
wr(0x29ac,1)
wr(0x0f14,0,1)
old=1
steps=0
last=0
events=[]
for i in range(26000):
    frames(1)
    tick=byte(0x29ad)
    if tick!=old:
        assert tick==(old+1)%256
        steps+=1
        old=tick
    if word(0x2a34)!=last:
        last=word(0x2a34)
        events.append((i+1,steps,last))
        if last==32:break
assert last==32,(steps,last,events[:3],hex(view()))
print(camp,len(events),events[:4],events[-3:],'(video frames, world counter increments, points)')
core.retro_unload_game()
core.retro_deinit()

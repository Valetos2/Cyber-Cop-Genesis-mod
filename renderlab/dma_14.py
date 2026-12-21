"""GX libretro: python dma_14.py 38t14.bin core.so
Check each emitted half against the corresponding settled image, using
the same controller and 16-bit GX pixel format as the laboratory bench.
"""
from pathlib import Path
import numpy as np


def video(p,w,h,stride):
    global frame
    if p and w==320 and h==224:
        a=np.frombuffer(c.string_at(p,h*stride),np.uint16).reshape(h,-1)
        frame=a[8:136,64:256].copy()


bench=Path(__file__).with_name('bench.py').read_text().split("if '--menus'")[0]
exec(bench.replace("('video_refresh',(None,V,I,I,L),lambda *a: None)",
                   "('video_refresh',(None,V,I,I,L),video)"))
frames(900)
press(3,120)
press(0,105)
for _ in range(8):press(5,20)
press(0,195)
assert word(0x26c)==0x102 and word(0xf00)==3 and word(0xf18)>>8==255
press(2,30)
press(0,35)
for _ in range(15):
    press(5,17)
    if word(0x118)&255==15:break
assert word(0x118)&255==15
press(0,25)
press(3,110)
assert word(0xf18)>>8==0 and word(0x26ba)==0x2106
for slope in (40,80,-80,-40,0)*2:
    frames(36)
    old=frame
    phase=[]
    for i in range(50):
        if i<9:frames(1,10)
        else:frames(1)
        phase.append(frame)
    assert word(0x1a8)==slope&65535
    new=phase[-1]
    split=np.concatenate((new[:,:96],old[:,96:]),axis=1)
    different=[a for a in phase if not np.array_equal(a,new) and not np.array_equal(a,old)]
    assert not np.array_equal(old,new)
    assert len(different)==1 and np.array_equal(different[0],split),slope
for key,mode in ((9,2),(11,0),(9,1),(11,3)):
    press(key,45)
    assert word(0xf00)==mode
print('GX: 10 two-part transitions, pad HUD switch and all four modes matched')
core.retro_unload_game()
core.retro_deinit()

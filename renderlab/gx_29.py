"""GX profile selection and HUD item test. gx_29.py ROM gx.so CASE output-directory (0 profiles, 1 gun).
The inputs are pad presses except for test inventory, charge and panel setup.
"""
from pathlib import Path
import sys
exec(Path(__file__).with_name('gx_24.py').read_text().split('if camp==5:')[0])

def capture(tag):
    if len(sys.argv)>4:
        from PIL import Image
        rgb=np.stack([(frame.astype('uint32')>>i&31)*255//31 for i in (11,6,0)],axis=-1).astype('uint8')
        Image.fromarray(rgb).save(Path(sys.argv[4])/(tag+'.png'))

core.retro_set_controller_port_device(1,1)
frames(900)
press(3,120)
press(0,105)
if camp==0:
    press(5,92)
    press(0,92)
    for j,(i,name) in enumerate([(3,'Allen'),(4,'Jaxxon'),(5,'Carter'),
                                        (0,'Droid1'),(1,'Droid2'),(2,'Summer'),
                                        (3,'Allen')]):
        if j==1:press(7,92)
        if j:press(0,92)
        assert word(0x2a38)==i and word(0x2a34)==32
        assert len(np.unique(frame[65:72,206:296]))==1
        capture('Card_'+name)
        print(i,name,'no extra row, PSI',word(0x2a34))
    press(6,80)
    press(0,180)
    assert word(0x802)==2 and word(0x2a38)==3
    capture('Shop')
    assert len(np.unique(frame[65:72,206:296]))==1
    print('Shop label cleared')
    press(3,240)
    print("game",word(0x802),hex(view()),word(0x2606))
    frames(25)
    select(22)
    wr(0x138,255,1)
    frames(24)
    capture('PILLS')
    print('HUD item',word(0x21ba),'time',word(0x13a))
    assert word(0x802)==0 and view()==0x2106 and word(0x21ba)==22 and word(0x13a)
    raise SystemExit
assert camp==1
press(0,200)
assert view()==0x2106
select(0)
wr(0x2a2e,127)
wr(0x138,255,1)
frames(24)
assert byte(0xf3c)==127
capture('Gun_127')
row=frame[144:152,160:240].copy()
assert np.all(row[:,40:56]==row[:,40:41]) and len(np.unique(row[:,72:]))>1
press(0,24)
print('after B',word(0x2a2e),byte(0xf3c),hex(view()),word(0x21ba))
assert word(0x2a2e)==byte(0xf3c)==124
assert np.array_equal(frame[144:152,160:232],row[:,:72])
assert not np.array_equal(frame[144:152,232:240],row[:,72:])
for n in [100,99,10,9,0]:
    wr(0x2a2e,n)
    wr(0x138,255,1)
    frames(18)
    assert byte(0xf3c)==n and word(0x13a)
    end=216+8*len(str(n))
    assert np.array_equal(frame[144:152,160:216],row[:,:56])
    assert np.all(frame[144:152,end:240]==row[:,40:41])
    capture('Gun_'+str(n))
wr(0x2a2e,127)
wr(0x138,255,1)
frames(18)
assert np.array_equal(frame[144:152,160:240],row)
select(18)
wr(0x138,255,1)
frames(20)
assert np.all(frame[144:152,232:240]==row[:,40:41])
capture('Drink')
select(0)
wr(0x138,255,1)
frames(20)
assert np.array_equal(frame[144:152,160:240],row)
frames(650)
assert not word(0x13a) and np.all(frame[144:152,160:240]==row[:,40:41])
capture('Expiry')
print('Gun shot, reduced counts, switch to drink and expiry OK')
wr(0x26b8,0x8a74,4)
frames(65)
wr(0x260a,0)
frames(50)
assert view()==0x8b08
capture('Lift')
print('panel',hex(view()))
core.retro_unload_game()
core.retro_deinit()

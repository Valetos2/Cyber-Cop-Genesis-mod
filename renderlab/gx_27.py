"""GX profile selection and HUD item test. gx_27.py ROM gx.so 0 [output-directory].
The inputs are pad presses except for the assignment of the test inventory.
"""
from pathlib import Path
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
press(5,92)
press(0,92)
values={}
for j,(i,name,rating) in enumerate([(3,'Allen','25'),(4,'Jaxxon','20'),(5,'Carter','32'),
                                    (0,'Droid1','NA'),(1,'Droid2','NA'),(2,'Summer','20'),
                                    (3,'Allen','25')]):
    if j==1:press(7,92)
    if j:press(0,92)
    assert word(0x2a38)==i and word(0x2a34)==32
    # Check borders and the equality classes of the actual rendered values.
    row=frame[64:73,204:297].copy()
    assert np.all(row[0,:]==row[0,0]) and np.all(row[-1,:]==row[0,0])
    assert np.all(row[:,0]==row[0,0]) and np.all(row[:,-1]==row[0,0])
    if not j:label=row[:,:42].copy()
    assert np.array_equal(label,row[:,:42])
    number=row[2:7,73:82].copy()
    assert len(np.unique(number))>1
    for other,image in values.items():assert np.array_equal(image,number)==(other==rating)
    values[rating]=number
    capture('PSI_'+name)
    print(i,name,rating,word(0x2a34))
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

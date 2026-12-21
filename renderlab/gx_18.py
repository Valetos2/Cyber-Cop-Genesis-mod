"""Native input in both menus: GX libretro, mouse port 2, no RAM injection."""
from pathlib import Path
src=Path(__file__).with_name('gx_16.py').read_text()
exec(src.split('frames(900)')[0])
def check():
    for k,target in [(2,28),(2,32),(2,32),(3,28),(3,24),(3,20),(3,16),(3,16),(2,20)]:
        mouse[k]=1
        frames(24)
        mouse[k]=0
        frames(22)
        result=word(0xf12)>>8
        assert result==target,(k,result,target,hex(view()),word(0x4416),byte(0x119))
    for k,target in [(6,16),(6,16),(7,20),(7,24)]:
        press(k,28)
        assert word(0xf12)==target<<8,(k,target,word(0xf12)>>8)
frames(900)
press(3,120)
for _ in range(3):press(5,25)
press(0,90)
for _ in range(7):press(5,20)
check()
print('front ok')
press(3,100)
for _ in range(3):press(4,24)
press(0,105)
press(0,200)
assert view()==0x2106,hex(view())
press(3,60)
assert view()==0x7070
go(165,91)
check()
print('sleep ok')

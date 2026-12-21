"""One-frame LMB then leave the PSI hitbox. No state injection or CPU pokes.
Usage: gx_17.py ROM core.so [1 for Mission]"""
from pathlib import Path
src=Path(__file__).with_name('gx_16.py').read_text()
exec(src.split('changes=sweep(1,0,65')[0])
old=rom[0x1f98ce:0x1f98d3]==b'38t16'
print('reach',word(0xf0c)>>8)
assert word(0xf0c)==(0x1400 if old else 0x1800)
if not old:assert byte(0xe84)==255
def flick(x,y,dx,dy):
    go(x,y)
    mouse[2]=1
    frames(1)
    mouse[2]=0
    mouse[0],mouse[1]=dx,dy
    frames(1)
    mouse[0],mouse[1]=0,0
    frames(25)
    assert (word(0x1a4),word(0x1a6))==(x+dx,y+dy)
    return bool(byte(0x890))

ok=0
for k in range(16):
    before=bool(byte(0x890))
    frames(k%7)
    if flick(27,20,19,8)!=before:ok+=1
print('press on head, leave on next VBlank:',ok,'/ 16')
if not old:assert ok==16
inv=0
for k in range(12):
    before=bool(byte(0x890))
    frames(k%5)
    if flick(46,28,-19,-8)!=before:inv+=1
print('press outside, enter on next VBlank:',inv,'/ 12')
if not old:assert not inv
if byte(0x890):go(27,20);click(2)
go(27,20)
click(2)
assert byte(0x890)
for k in range(9):
    flick(288,40,-18,0)
    if not old:assert byte(0x893)==(k+1)%3
print('eye counter after 9 flicks', byte(0x893))
core.retro_unload_game()
core.retro_deinit()

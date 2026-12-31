"""Controller and video check on a retail-format Genesis ROM, with a GX mouse on port 2.
Usage: python -B v40/gx_09.py rom.bin gx_libretro.dll out [en]
"""
from pathlib import Path
import sys

from build_09 import FILES, sleep_key
from verify_09 import depressed

harness = Path(__file__).with_name('gx_03.py').read_text(encoding='utf-8')
exec(harness.split('\ndef state():')[0])

ru = 'en' not in sys.argv[4:]
fixed = sha(rom) != FILES[0][1]
native, local, _ = sleep_key(rom)
expect = depressed(rom, local if ru and fixed else native)
frames(40)
frames(10, *((3, 7) if ru else (3,)))
frames(810)
press(3, 125)
press(0, 100)
press(0, 300)
assert word(0x26ba) == 0x2106 and bool(word(0x8a0)) == ru
start = save()
info = dict(sha=sha(rom), core=sha(Path(sys.argv[2]).read_bytes()), ru=ru, keys={})

# Set coordinates only. The actual press and release come from libretro.
for key, x in [(4,154), (6,198), (7,209), (8,226), (9,250), (1,90)]:
    load(start)
    pos(x, 165)
    if key == 1:
        capture('idle')
    mouse[2] = 1
    held = []
    for t in range(1, 41):
        frames(1)
        if word(0x218) == key:
            held.append(t)
        if t == 4:
            assert word(0x218) == key
            buf = np.frombuffer(c.string_at(base+0x300, 192), '<u2').byteswap().tobytes()
            info['keys'][str(key)] = [sha(buf), sha(pixels[152:168].tobytes())]
            if key == 1:
                assert word(0x1b6) == 0x561c and buf == expect
                capture('down')
        if t == 13:
            mouse[2] = 0
    assert held and not word(0x218)
info['pressed'] = held
assert word(0x26ba) == 0x7070
frames(48)
capture('pause')
pos(90, 165)
mouse[2] = 1
frames(13)
mouse[2] = 0
frames(70)
assert word(0x26ba) == 0x2106
capture('wake')

# Take the in-game lift to Original slot 3. No map, sprite or palette edits.
load(start)
for a, n in [(0x200, 0), (0x26bc, 224), (0x26b8, 0), (0x26ba, 0x8c78)]:
    wr(a, n)
frames(78)
wr(0x26ea, 255)
frames(70)
wr(0x218e, 6)
wr(0x7dca, 0xb1)
byte(0x26eb).value = 0
frames(540)
assert word(0x2606) == 3 and word(0x800) == 0
for x, z in [(14,47), (15,47), (70,46)]:
    assert byte(0x305a+(49-z)*80+x).value == 0x99
wr(0x200, 1)
pos(310, 142)
for tag, x, z, yaw, pitch in [
        ('near',14.5,46,0,95), ('group',15,45.1,0,70), ('right',69.5,45.5,128,95),
        ('left',71.5,45.5,896,95), ('back',70.5,47.8,512,96), ('again',14.5,46,0,95)]:
    for a, v in [(0x441a,x*256), (0x2622,x*256), (0x441e,z*256), (0x2626,z*256),
                 (0x260c,yaw), (0x443a,yaw), (0x1a8,pitch), (0x1c0,pitch+70)]:
        wr(a, int(v))
    frames(42)
    capture(tag)
    info[tag] = sha(pixels[8:136,64:256].tobytes())
core.retro_unload_game()
core.retro_deinit()
(out/'gx09.json').write_text(json.dumps(info, indent=2))
print('PASS GX', out.name, info['pressed'])

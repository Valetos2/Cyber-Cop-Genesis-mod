"""40t09. Localized pressed sleep key and stencilled crate faces. Requires both 40t08 inputs."""
import argparse
import json
from pathlib import Path

from build import assemble, checksum, l, ptr, sha, w, word

FILES = (
    ('Cyber-Cop_v40_test08.bin',
     'b991e5b11f7fae7e5f2f6ddbd20c92efa3b883bea939ddd673cf9e39fa582e2e',
     'Cyber-Cop_v40_test09.bin'),
    ('Cyber-Cop_40t08_32X_08.32x',
     'e1273508b9620af82212544c5c35e99f9aff229f8945e8e91b7adf0464b5bcdd',
     'Cyber-Cop_40t09_32X_09.32x'),
)
# See TEST_40T09 for provenance and the input-specific address checks below.
HUD, MAP, OVERLAYS = 0x35f7e, 0x38a9e, 0x244efe
PRESS, BEVEL = 0x18425a, 0x194800
START, LIMIT = 0x3ee314, 0x3ee400
SPARE, END = 0x3ee872, 0x3eea00
CAT, BIND, SCALE = 0x34adc, 0xe836, 0xc38cc
OLD_NAMES, OLD_END = 0x49bc8, 0x49de4
BASE, FIRST, COUNT = 0xbf8cc, 128, 3

def sleep_key(src):
    # Reapply the same 40t01 sparse HUD delta as dma_ready40 at build time.
    # The input tile IDs are in plane order, not sprite order.
    bank = bytearray(src[HUD:MAP])
    assert len(bank) == w(src, HUD-2)
    p = OVERLAYS
    while l(src, p) != MAP:
        assert l(src, p)
        p += 10
    assert w(src, p+4)*2 == len(bank)
    p = l(src, p+6)
    while w(src, p) != 0xffff:
        d, n = w(src, p), (w(src, p+2)+1)*2
        assert d+n <= len(bank)
        bank[d:d+n] = src[p+4:p+4+n]
        p += n+4
    ids = [w(src, MAP+128*y+2*x) for y in (19, 20) for x in (9, 10, 11)]
    assert ids == [0x12c, 0x12d, 0x12b, 0x142, 0x143, 0x144]
    def gather(b):
        return b''.join(b[(t-40)*32:(t-39)*32] for t in ids)
    native, ru = gather(src[HUD:MAP]), gather(bank)
    changes = b''.join(word(i)+ru[i:i+2] for i in range(0, 192, 2)
                       if native[i:i+2] != ru[i:i+2])
    assert len(changes) == 21*4
    return native, ru, changes

def hooks(changes):
    # The following native routine resets d0,d7,a1 before use. Preserve
    # its 33 bevel swaps, write to VRAM and button-specific corrections.
    return assemble(f"""
.text
.globl entry
entry:
    tst.w 0xffff08a0
    beq.s done
    cmpi.w #1,0xffff0202
    bne.s done
    lea ink(pc),a0
    lea 0xffff0300,a1
    moveq #{len(changes)//4-1},d7
1:  move.w (a0)+,d0
    move.w (a0)+,(a1,d0.w)
    dbra d7,1b
done:
    lea {BEVEL},a0
    rts
crate:
    | All three catalogues share these contiguous lists of 16 ROM
    | pointers. Redirect the selected list before the 32X cache sees it.
    cmpa.l #{BASE},a1
    blo.s bind
    cmpa.l #{BASE+64*COUNT},a1
    bhs.s bind
    tst.w 0xffff08a0
    beq.s bind
    adda.l #{OLD_NAMES-BASE},a1
bind:
    move.l a1,12(a4)
    jmp {SCALE}
ink:
    .incbin "ink.bin"
""", START, {'ink.bin': changes})

# Each stencil row runs from left to right. Only the ink is new. Read
# the wood grain, lid and nail heads from the owner's actual cartridge.
FRONT = (
    "####. ##### ####. #...#",
    "#...# #.... #...# #...#",
    "#...# #.... #...# .#.#.",
    "####. ####. ####. ..#..",
    "#...# #.... #.... .#.#.",
    "#...# #.... #.... #...#",
    "####. ##### #.... #...#",
)
EDGE = (
    "##. ## ##. #.#",
    "#.# #. #.# #.#",
    "##. ## ### .#.",
    "#.# #. #.. #.#",
    "##. ## #.. #.#",
)
UP = ("...#...", "..###..", ".#####.", "#######", "..###..", "..###..", "..###..")
SIDE = ("..#..", ".###.", "#####", "..#..", "..#..", "..#..", "..#..")

def columns(src, frame):
    tab = l(src, CAT+4*frame)
    assert l(src, CAT+4*(frame+1)) == tab+64
    return [l(src, tab+4*i) for i in range(16)]

def stencil(src, frame):
    # Restore exposed planks using the matching unmarked side of the
    # same sprite. Only the old paint (index 8) may be removed.
    raw = [bytearray(src[p:p+30]) for p in columns(src, frame)]
    clean = columns(src, {128:126, 129:131, 130:132}[frame])
    for j, pair in enumerate(raw):
        assert pair[27:] == bytes(3)
        for y, old in enumerate(pair[:27]):
            for shift in (0, 4):
                if old >> shift & 15 == 8:
                    wood = src[clean[j]+y] >> shift & 15
                    assert wood in (9, 10)
                    pair[y] ^= (8 ^ wood) << shift

    def mark(rows, left, top, slope=0):
        for dy, row in enumerate(rows):
            for dx, bit in enumerate(row):
                if bit != '#':
                    continue
                x = left+dx
                y = top+dy+slope*((dx+2)//5)
                shift = 0 if x & 1 else 4
                col = raw[x//2]
                assert col[y] >> shift & 15 in (9, 10)
                col[y] = (col[y] & ~(15 << shift)) | (8 << shift)
    if frame == 129:
        mark(UP, 13, 7)
        mark(FRONT, 5, 15)
    elif frame == 128:
        mark(SIDE, 5, 7)
        mark(EDGE, 2, 15, 1)
    else:
        mark(SIDE, 22, 7)
        mark(EDGE, 16, 18, -1)
    return list(map(bytes, raw))

def build09(src, mars):
    assert sha(src) == FILES[mars][1] and checksum(src) == w(src, 0x18e)
    assert src[PRESS:PRESS+6] == word(0x41f9)+ptr(BEVEL)
    assert src[BIND:BIND+10] == bytes.fromhex('2949000c4ef9')+ptr(SCALE)
    assert l(src, 0x3ed5ec) == BIND
    # In 40t03, the shop and HUD both stopped using the 45 old records.
    # Check all dictionary entries and the only remaining (dead) reference.
    assert l(src, 0xf942c) == 0x3ef928
    assert src[0x3ef928:0x3ef946].hex() == (
        '4a79ffff08a067104bf900246c1adac07e0b4ef9000f94344ef9003ef27e')
    assert l(src, 0x3ef28e) == OLD_NAMES and src.count(ptr(OLD_NAMES)) == 1
    assert all(l(src, 0x244fc8+i*12) == 0x2469fe+i*12 for i in range(45))
    for p, q in [(START, LIMIT), (SPARE, END)]:
        assert src[p:q] == word(0x511e)*((q-p)//2)
    r = bytearray(src)
    # Give the old unreachable RU branch a valid destination as well.
    r[0x3ef28c:0x3ef292] = word(0x4ef9)+ptr(0x3ef928)
    _, _, changes = sleep_key(src)
    code, symbols = hooks(changes)
    assert START+len(code) <= LIMIT
    r[START:START+len(code)] = code
    r[PRESS:PRESS+6] = word(0x4eb9)+ptr(symbols['entry'])
    r[BIND:BIND+10] = word(0x4ef9)+ptr(symbols['crate'])+word(0x4e71)*2

    # Store only changed pairs. Keep all three source catalogues and
    # unmodified shared columns in place, including the transparent guard.
    slots = [(OLD_NAMES+64*COUNT, OLD_END), (SPARE, END), (START+len(code), LIMIT)]
    free = iter(p for a, end in slots for p in range(a, end-29, 30))
    shared = {src[p:p+30]: p for f in range(125, 133) for p in columns(src, f)}
    copies = {}
    for i in range(COUNT):
        f = FIRST+i
        for cat in (CAT, 0x3e529c, 0x3ecc84):
            assert l(src, cat+4*f) == BASE+64*i
        for j, (p, pair) in enumerate(zip(columns(src, f), stencil(src, f), strict=True)):
            if pair != src[p:p+30]:
                p = shared.get(pair)
            if p is None:
                if pair not in copies:
                    q = next(free)
                    copies[pair] = q
                    r[q:q+30] = pair
                p = copies[pair]
            d = OLD_NAMES+64*i+4*j
            r[d:d+4] = ptr(p)
            assert r[p:p+30] == pair
    assert src[0x1f98ce:0x1f98d3] == b'40t08'
    r[0x1f98ce:0x1f98d3] = b'40t09'
    for pos in (0x120, 0x150):
        r[pos:pos+48] = (b'Cyber-Cop 40t09' + (b' 32X 09' if mars else b'')).ljust(48)
    r[0x18e:0x190] = word(checksum(r))
    assert len(r) == 0x400000 and r[0x200000:0x220000] == src[0x200000:0x220000]
    assert r[0x3eea00:0x3ef28c] == src[0x3eea00:0x3ef28c] and r[0x3ef292:] == src[0x3ef292:]
    return bytes(r), dict(base=sha(src), sha256=sha(r), checksum='%04X' % w(r, 0x18e),
        code_size=len(code), pairs=len(copies), ink_words=len(changes)//4,
        symbols=dict(press09=symbols['entry'], bevel=BEVEL, press_hook=PRESS, bind=BIND,
                     crate09=symbols['crate'], ink09=symbols['ink'], crate_en=BASE,
                     crate_ru=OLD_NAMES, hud=HUD, hud_map=MAP, overlays40=OVERLAYS))

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg = argparse.ArgumentParser()
    arg.add_argument('workspace', type=Path)
    arg.add_argument('out', type=Path)
    a = arg.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for i, (before, _, name) in enumerate(FILES):
        dest = a.out / name
        data, info = build09((a.workspace / before).read_bytes(), i)
        for file, buf in [(dest, data), (dest.with_suffix('.json'), json.dumps(info, indent=2).encode())]:
            if file.exists():
                if file.read_bytes() != buf:
                    raise FileExistsError(file)
            else:
                file.write_bytes(buf)
        print(name, info['checksum'], info['sha256'], info['code_size'])

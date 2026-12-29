"""Create Mega Drive 39t04 from the owner's standard 39t03. Python 3, no assembler."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into

from quad_guard import checksum, guarded

# ROM layout of MD 39t03 (130D), including the 38t18 frustum and 38t30 corner cache.
PAN_TEST = 0x3a8e72
WALL = 0xd18c
FIRST_SIDE = 0xd1b8
BOUNDS = 0xd28c
CORNERS = (0xd354, 0xd38c, 0xd3cc, 0xd412)
AFTER_WALL = 0xcf14
CODE = 0x3ee100
MARS = 0x3f0000


class Code:
    """Small 68000 emitter. Branch offsets are relative to the extension word."""
    def __init__(self):
        self.data = bytearray()
        self.labels = {}
        self.refs = []

    def emit(self, *words):
        self.data += pack('>' + 'H'*len(words), *(w & 65535 for w in words))

    def mark(self, name):
        if name in self.labels:
            raise ValueError(f'Duplicate label {name}')
        self.labels[name] = len(self.data)

    def branch(self, condition, name):
        self.emit(0x6000 | condition << 8, 0)
        self.refs.append((len(self.data)-2, name))

    def jump(self, pc, call=False):
        self.emit(0x4eb9 if call else 0x4ef9, pc >> 16, pc)

    def finish(self):
        for p, name in self.refs:
            pack_into('>h', self.data, p, self.labels[name] - p)
        return bytes(self.data)


def straight(src):
    # Only PAN reaches the last frustum comparison. TILT and depth < 288
    # already branch around it in filter18. Leave those paths untouched.
    c = Code()
    e, br, mark = c.emit, c.branch, c.mark
    c.data += src[PAN_TEST:PAN_TEST+6]             # addi.w #204,d0 / cmp.w d0,d2
    br(2, 'reject')                               # bhi
    c.data += src[0x3a8e7a:0x3a8e80]             # movea.l next wall,a1
    c.data += src[0xcf08:0xcf0e]                  # cmpa.l #pool end,a1
    br(7, 'reject')
    br(1, 'project')                              # bsr
    c.jump(AFTER_WALL)                            # resume with the original N flag
    mark('reject')
    e(0x4e75)

    mark('project')
    c.data += src[WALL:FIRST_SIDE]                # save cell X/Z and invalidate four faces
    e(0x0c79, 512, 0xffff, 0x0d08)                # retain original handling near the eye
    br(13, 'slow')
    e(0x7081)                                     # moveq #-127,d0 (solid block)
    for axis, step, field, eye, front, back, fail in (
            ('x', 1, 12, 0x2626, 0, 2, 'z'),
            ('z', 80, 8, 0x2622, 3, 1, 'slow')):
        mark(axis)
        for offset in (step, -step):
            e(0xb02e, offset)                     # cmp.b offset(a6),d0
            br(6, fail)
        e(0x3028, field, 0x9079, 0xffff, eye)      # perpendicular cell origin minus camera
        e(0x0c40, 32)
        br(14, front)
        e(0x0c40, -256-32)
        br(13, back)
        if axis == 'x':
            br(0, 'slow')

    mark('slow')
    c.jump(FIRST_SIDE)
    for i, neighbor in enumerate((80, 1, -80, -1)):
        k = (i+1) % 4
        mark(i)
        e(0x0c2e, 0x81, neighbor)                 # a closed face still needs the old rules
        br(7, 'slow')
        c.jump(CORNERS[i], call=True)
        c.jump(CORNERS[k], call=True)
        # Keep the second endpoint depth for the stripe, disable its own face.
        e(0x08e9, 7, 14+8*k)
        e(0x3029, 8+8*k, 0xb069, 8+8*i)           # compare projected endpoints
        br(14, 'bounds')
        e(0x08e9, 7, 14+8*i)                      # degenerate after rounding
        br(0, 'bounds')
    mark('bounds')
    c.jump(BOUNDS)
    return c.finish()


def build(source):
    data = bytearray(guarded(source))
    code = straight(source)
    end = CODE + len(code)
    if end > MARS or source[CODE:end] != bytes.fromhex('511e') * (len(code)//2):
        raise ValueError('Insufficient free space below the MARS bank')
    if source[PAN_TEST:PAN_TEST+8].hex() != '064000ccb440620c':
        raise ValueError('Unexpected PAN hook')
    data[CODE:end] = code
    pack_into('>HI', data, PAN_TEST, 0x4ef9, CODE)
    for off in (0x120, 0x150):
        data[off:off+48] = b'Cyber-Cop_39t04'.ljust(48)
    data[0x1f98ce:0x1f98d3] = b'39t04'
    pack_into('>H', data, 398, checksum(data))
    return bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    source = args.source.read_bytes()
    cart = build(source)
    with args.output.open('xb') as f:
        f.write(cart)
    print(cart[398:400].hex().upper(), sha256(cart).hexdigest(),
          len(straight(source)), 'bytes of PAN code')

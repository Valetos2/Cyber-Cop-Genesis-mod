"""Exercise the batching code on ten adjacent blocks, with breaks, doors and tilt."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack_into

from unicorn import UC_HOOK_CODE
from wall_runs_04 import build
from test_04 import Renderer, STORAGE, output, pose, word


def row(seed, direction, distance, turn=0, lines=0, change=129, tilt=0, dither=0):
    data = bytearray(seed)
    data[0x305a:0x305a+4000] = bytes(4000)
    data[0x4468:0x4f7e] = bytes(0x4f7e-0x4468)
    data[0x2f50:0x2f84] = b'\xff'*52
    data[0x107] = 0 if dither else 255
    data[0x120] = max(0, dither-1)
    x, z = ((40, 38), (56, 25), (40, 12), (24, 25))[direction]
    dx, dz = ((0, 1), (1, 0), (0, -1), (-1, 0))[direction]
    for i in range(-5, 5):
        cx = x + (dx+(2*i+1)*dz)//2
        cz = z + (dz-(2*i+1)*dx)//2
        data[0x305a+(49-cz)*80+cx] = change if i == 0 else 129
    yaw = (direction*256 + turn) & 1023
    # V0 disables the real map's baked visibility mask for this synthetic scene.
    d = bytearray(pose(data, (x-distance*dx)*256, (z-distance*dz)*256,
                       yaw, int(bool(tilt)), 32, tilt, lines))
    pack_into('>H', d, 0x443a, (yaw+512) & 1023)
    return bytes(d)


def check(original, lab, seed):
    assert build(original) == lab and sha256(seed).hexdigest() == STORAGE
    # Verify both inclusive stripe rows at every reachable depth bin when
    # unequal endpoint depths are allowed in the far, solid-colour case.
    for height in range(225, 232):
        low = 0x16c0 if height <= 228 else 0x17c0
        for z in range(low, 0x2100, 16):
            scale = word(original, 0x1e2240 + 2*(z//16))
            assert tuple(((y-height)*scale) >> 16 for y in (192, 160)) == (-2, -3)
            assert original[0xe4aa + (z >> 8)] == 2

    renderers = (Renderer(original), Renderer(lab))
    calls = [0, 0]
    for idx, renderer in enumerate(renderers):
        def count(_, pc, size, arg):
            calls[arg] += 1
        renderer.cpu.hook_add(UC_HOOK_CODE, count, user_data=idx, begin=0x1ac11c, end=0x1ac11c)

    def compare(data):
        calls[:] = [0, 0]
        a, b = [output(g.frame(data)) for g in renderers]
        assert a == b, (word(data, 0x260c), word(data, 0x2622), word(data, 0x2626), calls)
        return tuple(calls)

    trials = batched = 0
    for direction in range(4):
        assert compare(row(seed, direction, 16)) == (10, 1), (direction, calls)
        for distance in (6, 12, 16, 20, 23, 24, 28, 30):
            for turn in (-14, -12, -6, -2, 0, 2, 6, 12, 14):
                for args in ({}, {'change':0}, {'change':0x84}, {'tilt':40},
                             {'lines':1}, {'lines':2}, {'lines':3},
                             *({'dither':n} for n in range(1, 5))):
                    base, merged = compare(row(seed, direction, distance, turn, **args))
                    batched += int(merged < base)
                    trials += 1
    print('Four orientations 10 -> 1, equal outputs', trials, 'with fewer overlays', batched)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run tests with assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'lab', 'storage'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    state = args.storage.read_bytes()
    check(args.base.read_bytes(), args.lab.read_bytes(),
          state if len(state) == 65536 else state[9336:9336+65536])

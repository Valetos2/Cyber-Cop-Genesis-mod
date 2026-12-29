"""Check incremental PAN seam positions against the MD 39t04 renderer on floor G.

This runs offline. It tests geometry only, without modifying a ROM or estimating
68000 costs. The original renderer supplies the reference and the visible runs.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v39'))
from test_04 import Renderer, STORAGE, floor_data, pose, word
from wall_runs_04 import BASE_SHA


def runs(data):
    """Consider only adjacent cells sharing a visible, unclipped screen edge."""
    lines = defaultdict(list)
    for off in range(0x4fda, word(data, 0x4fd6), 4):
        p = word(data, off)
        if unpack_from('>HI', data, p+2) != (1, 0xe3b4):
            continue
        vs = [unpack_from('>hhhH', data, p+8+8*i) for i in range(4)]
        faces = [i for i, v in enumerate(vs) if v[3] < 0x8000]
        if len(faces) != 1:
            continue
        side = faces[0]
        left, right = vs[side], vs[(side+1) % 4]
        right = (*right[:3], right[3] & 0x7fff)
        if not (0 <= left[0] < right[0] < 192 and min(left[3], right[3]) >= 512):
            continue
        x, z = data[p+40:p+42]
        along = (x, z, -x, -z)[side]
        lines[side, x if side % 2 else z].append((along, x, z, left, right))

    for (side, _), cells in lines.items():
        chain = []
        for along, x, z, a, b in sorted(cells):
            if chain and (along != previous+1 or chain[-1] != a):
                if len(chain) > 2:
                    yield side, start, chain
                chain = []
            if not chain:
                start = (x + (side in (1, 2)), z + (side in (2, 3)))
                chain.append(a)
            previous = along
            chain.append(b)
        if len(chain) > 2:
            yield side, start, chain


def seams(cart, camera, side, start, count):
    """Project only X for each joint. Keep both camera accumulators unrounded."""
    angle = word(camera, 0x260c)
    sin, cos = (unpack_from('>h', cart, table+angle)[0] for table in (0x11508, 0x11608))
    u, v = (start[0]*256 - word(camera, 0x2622), start[1]*256 - word(camera, 0x2626))
    dx, dz = ((1, 0), (0, 1), (-1, 0), (0, -1))[side]
    lateral, depth = u*cos - v*sin, v*cos + u*sin
    step_x, step_z = (dx*cos - dz*sin) << 8, (dz*cos + dx*sin) << 8
    for _ in range(count-1):
        lateral += step_x
        depth += step_z
        x, z = lateral >> 15, depth >> 15
        # The 68000 DIVS truncates toward zero, including on the left of centre.
        delta = (abs(x) << 8) // z
        yield 96 + (-delta if x < 0 else delta), z


def check(cart, seed):
    assert sha256(cart).hexdigest() == BASE_SHA and sha256(seed).hexdigest() == STORAGE
    renderer = Renderer(cart)
    floor = floor_data(cart, seed, 0, 5)
    errors = Counter()
    for offset in range(0, 28*256+1, 16):
        d = pose(floor, 7398+offset, 10006, 246, 2, 32, -1)
        for side, start, chain in runs(renderer.frame(d)):
            n = len(chain)-1
            points = seams(cart, d, side, start, n)
            for k, ((x, z), ref) in enumerate(zip(points, chain[1:-1], strict=True), 1):
                assert (x, z) == (ref[0], ref[3]), (offset, start, side, k, x, z, ref)
                even = round(((n-k)*chain[0][0] + k*chain[-1][0])/n)
                errors[abs(x-even)] += 1
    assert errors
    print('G R32, 449 views. Exact X and depth:', sum(errors.values()),
          'uniform X matches:', errors[0], 'max uniform error:', max(errors))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run tests with assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base', type=Path)
    p.add_argument('storage', type=Path)
    args = p.parse_args()
    state = args.storage.read_bytes()
    check(args.base.read_bytes(), state if len(state) == 65536 else state[9336:9336+65536])

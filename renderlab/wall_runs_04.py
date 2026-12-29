"""Wall Lab 01. Batch at most one row of compatible PAN faces on MD 39t04.

The original 68000 queue is traversed far to near. An eligible wall handler
may advance the caller's saved queue cursor across a contiguous run. Every
record retains its original depth, bounds, world coordinates and callback
after the draw. This is a separate laboratory ROM, not part of 39t04.
"""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack_into
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v39'))
from build_04 import Code, checksum, MARS

ORIGIN = 0x3ee400
HANDLER = ORIGIN + 0x100
BASE_SHA = '8adc9d9dd8036d7fb01456edd7a5fb31d95cf416dee071e7d5d7b3162b580f4c'


def mark_runs():
    """Run after depth and sort. Redirect just the first plausible wall."""
    c = Code()
    e, br, mark = c.emit, c.branch, c.mark
    # $260C may already have turned by 180 degrees for rear view.
    # Only the axis is used. The faces determine the actual direction.
    e(0x3039, 0xffff, 0x260c, 0x0640, 12, 0x0c00, 24)   # (yaw + 12) & 255 <= 24
    br(2, 'done')
    e(0x0839, 0, 0xffff, 0x0f01)
    br(6, 'done')
    for flag in (0x108, 0xf16):                     # both kinds of stripes enabled
        e(0x4a39, 0xffff, flag)
        br(6, 'done')
    e(0x3239, 0xffff, 0xf0c, 0x7a00, 0x0c00, 12)      # D1 range, D5 minimum centre depth
    br(7, 'axis')
    e(0x3a3c, 0x16c0, 0xb245)
    br(13, 'done')
    e(0x4a39, 0xffff, 0x107)                         # off-axis requires solid shading
    br(7, 'done')
    # X/Z offsets of the two faces perpendicular to the view axis. Test only
    # candidates with nearby centre depths. This filter may miss a batch,
    # but the tests in dispatch() remain mandatory even on a hit.
    mark('axis')
    e(0x3800, 0xea4c, 0x0244, 8)                    # D4 = face offset, 0 for Z, 8 for X
    e(0x43f9, 0xffff, 0x4fd8, 0x2679, 0xffff, 0x4fd4, 0x598b)
    br(0, 'check')
    mark('next')
    e(0x2459, 0x3012, 0xb045)
    br(13, 'done')
    e(0xb041)
    br(12, 'check')
    e(0x2051, 0x9050, 0x0640, 22, 0x0c40, 44)
    br(2, 'check')
    e(0x0c6a, 1, 2)
    br(6, 'check')
    e(0x3032, 0x400e, 0xc072, 0x401e)               # both faces on this axis closed?
    br(11, 'check')
    e(0x0caa, 0, 0xe3b4, 4)
    br(6, 'check')
    # One group per draw. Restore even if another renderer skips the record.
    e(0x257c, HANDLER >> 16, HANDLER, 4, 0x2f0a)
    c.jump(0xcf78, True)
    e(0x245f, 0x257c, 0, 0xe3b4, 4, 0x4e75)
    mark('check')
    e(0xb3cb)
    br(13, 'next')
    mark('done')
    c.jump(0xcf78)
    return c.finish()


def build(cart):
    if sha256(cart).hexdigest() != BASE_SHA:
        raise ValueError('Expected MD 39t04')
    a = bytearray(cart)
    pre = mark_runs()
    data = dispatch()
    end = HANDLER+len(data)
    if end > MARS or ORIGIN + len(pre) > HANDLER or a[ORIGIN:end] != bytes.fromhex('511e')*((end-ORIGIN)//2):
        raise ValueError('Wall code exceeds free space')
    if a[0x3dcd46:0x3dcd4c].hex() != '4eb90000cf78':
        raise ValueError('Unexpected scene entry')
    for off in (0x120, 0x150):
        a[off:off+48] = b'Cyber-Cop_39t04_WallLab01'.ljust(48)
    a[0x1f98ce:0x1f98d3] = b'39W01'
    pack_into('>HI', a, 0x3dcd46, 0x4eb9, ORIGIN)
    a[ORIGIN:ORIGIN+len(pre)] = pre
    a[HANDLER:end] = data
    pack_into('>H', a, 398, checksum(a))
    return bytes(a)


def dispatch():
    """Check all records again, then draw the plane and each interior seam."""
    c = Code()
    e, br, mark = c.emit, c.branch, c.mark
    e(0x217c, 0, 0xe3b4, 4, 0x3210)  # restore callback before any draw
    br(0, 'pair')
    mark('single')
    c.jump(0xe3b4)
    mark('pair')
    # Far solid walls have the same shade. Only group if the horizontal stripe
    # rounds to rows centre-2 and centre-3 for each depth in the interval.
    e(0x7000, 0x4a39, 0xffff, 0x107)
    br(7, 'find')
    e(0x0cb9, 0x0eca, 0x0888, 0xffff, 0x2856)
    br(7, 'find')
    e(0x3839, 0xffff, 0xf38, 0x0444, 225, 0x0c44, 6)
    br(2, 'find')
    e(0x303c, 0x17c0, 0x0c44, 3)
    br(2, 'find')
    e(0x303c, 0x16c0)
    # D0 = 0 requires identical depth. Otherwise use the lower depth bound
    # proven against the 38t21 reciprocal table in test_wall_runs_04.py.
    mark('find')
    for side in range(4):
        e(0x4a68, 14+8*side)
        br(10, ('begin', side))
    br(0, 'single')

    for i in range(4):
        left = 8+8*i
        right = 8+8*((i+1)%4)
        scan, accept, stop, extend, loop, next_ = [(s, i) for s in ('scan', 'accept', 'stop', 'extend', 'loop', 'next')]
        mark(('begin', i))
        e(0x3e28, left+6, 0x0c47, 512)                  # D7 = exposed depth
        br(13, 'single')
        e(0xbe40)
        br(12, ('valid', i))
        e(0x7000)
        mark(('valid', i))
        e(0x2c28, left+2, 0x0c46, 127)                  # D6 = bottom and top Y
        br(2, 'single')
        e(0x0c86, 0x0080, 0)
        br(4, 'single')
        e(0x3428, left, 0x3628, right, 0x4be9, -4)        # D2..D3 = growing X span, A5 = first entry

        mark(scan)
        e(0x2455, 0x382a, 0, 0xb879, 0xffff, 0x0f0c)
        br(12, stop)
        e(0x0c6a, 1, 2)
        br(6, stop)
        e(0x0caa, 0, 0xe3b4, 4)
        br(6, stop)
        e(0x4a40)
        br(7, ('exact', i))
        for k in (left+6, right+6):
            e(0x382a, k)
            br(11 if k == left+6 else 10, stop)
            if k == right+6:
                e(0x0244, 32767)
            e(0xb840)
            br(13, stop)
            e(0x0c44, 0x2100)
            br(12, stop)
        br(0, ('ends', i))
        mark(('exact', i))
        e(0xbe6a, left+6)
        br(6, stop)
        e(0x382a, right+6, 0x0a44, 0x8000, 0xb847)       # other endpoint has depth but no face
        br(6, stop)
        mark(('ends', i))
        for k in (14, 22, 30, 38):
            if k not in (left+6, right+6):
                e(0x4a6a, k)
                br(10, stop)
        for k in (left+2, right+2):
            e(0xbcaa, k)                               # identical Y at both ends
            br(6, stop)
        e(0x382a, left)
        br(11, stop)
        e(0x3a2a, right, 0x0c45, 191)
        br(2, stop)
        e(0xba44)
        br(15, stop)
        e(0xb5c8)                                    # first record
        br(7, accept)
        e(0xb445)                                    # right touches left?
        br(7, extend)
        e(0xb644)                                    # left touches right?
        br(6, stop)
        e(0x3605)
        br(0, accept)
        mark(extend)
        e(0x3404)
        mark(accept)
        e(0x588d, 0xbbf9, 0xffff, 0x4fd4)
        br(13, scan)

        # The range is half-open. A1 still points at the second entry.
        # Save its cursor and restore it at 4(sp) above the return address.
        mark(stop)
        e(0xbbc9)
        br(15, 'single')                              # zero or one eligible face
        e(0x2f0d, 0x2f09, 0x3f02)                      # end, second, left X
        e(0x43f9, 0xffff, 0x2458, 0x3282, 0x3342, 8)
        e(0x3343, 4, 0x3343, 12, 0x3346, 2, 0x3346, 6)
        e(0x4846, 0x3346, 10, 0x3346, 14, 0x45e8, right+6)
        c.jump(0xe498, True)                          # original wall, stripe and outer seams
        e(0x3e1f, 0x2a5f, 0x598d, 0x2c5f)
        br(1, 'seamLut')

        mark(loop)
        e(0x245d, 0x302a, left, 0xb047)                  # skip leftmost boundary
        br(7, next_)
        e(0x3080, 0x3140, 8)
        c.jump(0x1ac156, True)                        # original seam at projected X
        mark(next_)
        e(0xbbce)
        br(13, loop)
        e(0x2f4e, 4, 0x4e75)                            # CF9E pops the new queue cursor

    # A0 points to the unclipped outer edge template. A3 holds the column
    # table and A4 the same palette-dependent overlay as $1AC120.
    mark('seamLut')
    e(0x47f9, 0x1a, 0xc284, 0x41f9, 0xffff, 0x0f28)
    e(0x0c39, 16, 0xffff, 0xf27)
    br(4, 'far')
    for name, pal, other in [('near', 0x1ac604, 0x1ac404), ('far', 0x1e2000, 0x1e2200)]:
        mark(name)
        e(0x49f9, pal >> 16, pal, 0x0c79, 0x222, 0xffff, 0x284e)
        br(7, 'ret')
        e(0x49f9, other >> 16, other, 0x4e75)
    mark('ret')
    e(0x4e75)
    return c.finish()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    image = build(args.source.read_bytes())
    with args.output.open('xb') as f:
        f.write(image)
    print(image[398:400].hex().upper(), sha256(image).hexdigest())

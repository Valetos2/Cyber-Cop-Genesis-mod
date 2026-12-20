"""python v38/test_doors.py /path/to/v37.bin /path/to/v38_test03.bin"""
from pathlib import Path
import sys
from test_storage import MAP, load, new, run, w, rd, drop, contents, check, travel, save, resume
from test_beam import setup, blast_near
from test_respawn import row, VIEW, plant, cell
from test_breach import arm, detonate


def doors(u):
    return {i: v for i, v in enumerate(u.mem_read(MAP, 4000))
            if v in (0x84, 0xc4, 0xa2, 0xe2, 0xa4, 0xe4)}


def verify():
    count = 0
    for c in (0, 1):
        for f in range(16):
            ref = doors(setup(c, f))
            for j, v in ref.items():
                if v & 63 != 4:
                    continue
                count += 1
                u = setup(c, f)
                blast_near(u, j)
                assert cell(u, j) == 0
                expected = doors(u)
                assert all(expected.get(k) == val for k, val in ref.items() if val & 63 != 4)
                away = 5 if f != 5 else 0
                travel(u, away)
                travel(u, f)
                assert doors(u) == expected, (c, f, j)
                travel(u, away)
                w(u, row(f), 1)
                w(u, VIEW, 0x2106, 4)
                run(u, 0x3302)
                t = resume(c, save(u), away)
                travel(t, f)
                assert doors(t) == expected and cell(t, j) == 0, (c, f, j)
    assert count == 627
    print('PASS 627 door blasts: travel, expiry, cold Continue, surviving orientations', flush=True)


def upgrade(c, old):
    f = 0
    u = new(c, rom=old)
    load(u, f)
    j = next(i for i, v in doors(u).items() if v & 63 == 4)
    d = 80 if cell(u, j) == 0x84 else 1
    blast_near(u, j)
    expected = doors(u)
    t = resume(c, save(u, 1), 1)
    travel(t, f)
    assert doors(t) == expected
    goal = contents(t)
    drop(t, goal, j-d, 0x67)
    drop(t, goal, j+d, 0x3a)
    plant(t, j)
    assert cell(t, j) == 0x12
    v = resume(c, save(t, 1), 1)
    travel(v, f)
    check(v, goal)
    assert doors(v) == expected and cell(v, j) == 0x12
    print('PASS 38t3 breach -> 38t4, two trigger drops and device in doorway', c)


def edge():
    # Real blast centers just out of reach of an ordinary/keypad door.
    # The former wall or trigger directly next to it is inside the square.
    for c, f, j, i, offset, raw in (
            (0, 0, 3773, 3133, -80, 0xc4), (0, 3, 946, 306, -80, 0xe2),
            (1, 0, 1241, 601, -80, 0xe2), (1, 0, 136, 145, 1, 0xc4),
            (0, 0, 750, 110, -80, 0x84)):
        for device in (False, True):
            u = setup(c, f)
            arm(u, i)
            detonate(u)
            assert cell(u, j) == raw and not cell(u, j+offset)
            goal = contents(u)
            if device:
                plant(u, j+offset)
            else:
                drop(u, goal, j+offset, 0x67)
            t = resume(c, save(u, 1), 1)
            travel(t, f)
            check(t, goal)
            assert cell(t, j) == raw and cell(t, j+offset) == (0x12 if device else 0x67)
    print('PASS surviving doors next to stored drops/devices on the blast edge')


if __name__ == '__main__':
    old = Path(sys.argv[2]).read_bytes()
    from build import S
    assert old[S['text36_33']:S['text36_33']+4] == b'38t3'
    for c in (0, 1):
        upgrade(c, old)
    edge()
    verify()

"""python v38/test_shot.py v37.bin test07.bin test07.gs1 (private 4F camera case)"""
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.m68k_const import UC_M68K_REG_A0
from test_storage import ROM, MAP, FLOOR, INV, machine, rd, w, run, load, inv
from test_equipment import N, ITEM, frame

BASE = Path(sys.argv[2]).read_bytes()
RAM = Path(sys.argv[3]).read_bytes()[0x2478:0x12478]
LOCK, CAMERA = 0xffff2714, MAP + 2*80 + 2


def restore(rom):
    u = machine(0, rom=rom)
    u.mem_write(0xffff0000, RAM)
    assert rd(u, FLOOR) == 1 and rd(u, CAMERA, 1) == 0x89
    assert rd(u, LOCK, 1) and rd(u, 0xffff2272, 4) == 0xffff6bcc
    return u


def angles(rom, mode, lock):
    u = restore(rom)
    w(u, N, mode)
    w(u, LOCK, lock, 1)
    actor = 0xffff4cce
    out = []
    for i in range(-100, 228):
        y = max(0, min(i, 127))
        w(u, 0xffff29b0, y)
        w(u, N+8, (i-y) & 65535)
        u.reg_write(UC_M68K_REG_A0, actor)
        run(u, 0xa7ce, 0xa7ea)
        out.append((rd(u, actor+50)+512) % 1024-512)
    return out


def shot(rom, offset=0):
    u = restore(rom)
    assert rd(u, N+8) == 65536-93 and rd(u, 0xffff29b0) == 39
    if offset:
        w(u, N+8, rd(u, N+8)+offset)
    run(u, 0xa704)
    a = u.reg_read(UC_M68K_REG_A0)
    assert rd(u, a+2) == 0x800e
    path = []

    def step(m, pc, *_):
        path.append(tuple(rd(m, a+k) for k in (8, 10, 12)))

    u.hook_add(UC_HOOK_CODE, step, begin=0xaa2a, end=0xaa2a)
    for _ in range(4):
        u.reg_write(UC_M68K_REG_A0, a)
        run(u, rd(u, a+0x3a, 4))
        if rd(u, a+0x3a, 4) == 0xaac0:
            break
    return rd(u, a+50), rd(u, CAMERA, 1), path


def pickups(rom, floor):
    def fresh():
        u = restore(rom)
        if not floor:
            load(u, floor)
        for a in (0x6e98, 0x6e86, 0x6738):
            u.mem_write(a, rom[a:a+2])
        u.mem_write(0x2930, b'\x4e\x75')
        u.ctl_flush_tb()
        w(u, N, 1)
        return u

    items = [(i, v) for i, v in enumerate(fresh().mem_read(MAP, 4000)) if (v & 63) >= 37]
    writes = []
    for i, raw in items:
        u = fresh()
        # Inject the ground selection, not the result of the pickup.
        w(u, 0xffff2442, MAP+i, 4)
        w(u, INV+52, inv(raw), 1)
        w(u, 0xffff2742, 0)
        pitch = rd(u, N+8)
        u.hook_add(UC_HOOK_MEM_WRITE, lambda m, t, a, n, v, _: writes.append((a, v)),
                   begin=N+8, end=N+9)
        for buttons in ((1, 1), (1, 0), (0, 0)):
            frame(u, (156, 160), *buttons)
            assert rd(u, N) == 1 and rd(u, N+8) == pitch and not writes
        assert not rd(u, MAP+i, 1) and rd(u, ITEM) & 63 == inv(raw) & 63
    return len(items)


if __name__ == '__main__':
    for mode in (0, 1):
        for lock in (0, 255):
            old, new = (angles(r, mode, lock) for r in (BASE, ROM))
            if mode or not lock:
                assert old == new
            else:
                assert new[92:] == old[92:] and new[91:93] == [42, 40]
                assert new == sorted(new, reverse=True) and new[0] == 90
    print('PASS 1312 angle pairs')
    angle, cell, path = shot(BASE)
    assert (angle, cell) == (40, 0x89)
    assert max(y for x, y, z in path if x//256 == 2 and z//256 == 47) == 365
    angle, cell, path = shot(ROM)
    assert (angle, cell, len(path), path[-1]) == (66, 0x49, 7, (668, 405, 12160))
    for delta in (-7, -4, 4, 7):
        assert shot(ROM, delta)[1] == 0x49
    print('PASS camera collision on gs1 and nearby pitch inputs')
    for r in (BASE, ROM):
        assert [pickups(r, f) for f in (1, 0)] == [10, 5]
    print('PASS 4F/5F synthetic pickups, no pitch writes on test07 or test08')

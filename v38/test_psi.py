"""From repo root: python v38/test_psi.py v37.bin test07.gs1 (4F).
Optional third argument: 38t8 binary for migration.
"""
import sys
from pathlib import Path
from test_storage import ROM, INV, S, machine, new, load, save, resume, rd, w, run

RAM = Path(sys.argv[2]).read_bytes()[0x2478:0x12478]
PSI, TICK = 0xffff2a34, 0xffff29ac
assert int.from_bytes(ROM[0x73a6:0x73aa], 'big') == 0x73f2


def drug(raw, tick, human=255):
    c = machine(0)
    c.mem_write(0xffff0000, RAM)
    w(c, 0xffff0106, 0, 1)
    w(c, 0xffff26f3, human, 1)
    w(c, INV+9, raw, 1)
    w(c, 0xffff2740, 9)
    w(c, 0xffff21ba, raw)
    w(c, PSI, 7)
    w(c, TICK, tick)
    w(c, 0xffff2a24, 3)
    for i in range(10):
        w(c, 0xffff2f92+8*i, 0)
    run(c, 0x72ac)
    damage = sum(rd(c, 0xffff2f92+8*i) for i in range(10))
    return rd(c, PSI), raw in c.mem_read(INV, 52), damage, rd(c, 0xffff7d1c)


assert drug(22, 0) == (32, True, 0, 0x33)
for pair in ((22, 1), (86, 0), (86, 1)):
    assert drug(*pair) == (7, False, 2, 0x35)
assert drug(22,0,0)[:2] == (32, True)
assert drug(22,1,0)[:2] == (7, False)
print('PASS Use: item 22, both parities, working and broken')

c = machine(0)
run(c, 0x22ae, 0x22e6)
assert rd(c, PSI) == 32
for value in range(33):
    for tick in (0, 1, 63, 64, 65, 128):
        w(c, PSI, value)
        w(c, TICK, tick)
        run(c, 0x32e0)
        assert rd(c, PSI) == min(32, value + (tick % 64 == 0))
    for n in (0, 127, 128, 129, 256, 511, 4096):
        w(c, PSI, value)
        w(c, 0xffff20e4, n*2)
        run(c, 0x70be, 0x7104)
        assert rd(c, PSI) == min(32, value + min(31, n//128))
print('PASS initial value, counter boundaries and sleep exit')

for camp in (0, 1):
    pairs = []
    for value in (0, 1, 29, 30, 31, 32):
        c = new(camp)
        load(c, 0)
        w(c, PSI, value)
        run(c, 0x8faa)
        password = bytes(c.mem_read(0xffff25b4, 24))
        sram = save(c)
        pairs.append((password, sram))
        assert rd(resume(camp, sram, 0), PSI) == value
    assert len(set(p[0] for p in pairs)) == 1 and len(set(p[1] for p in pairs)) == 6
    if len(sys.argv)>3:
        c = new(camp, rom=Path(sys.argv[3]).read_bytes())
        load(c, 0)
        old = save(c)
        u = resume(camp, old, 0)
        assert rd(u, PSI)==32
        w(u, PSI, 13)
        assert rd(resume(camp, save(u), 0), PSI)==13
print('PASS charge in both banks and unchanged password format')

# Four apparent encoder gaps are not four free decoder bits.
for camp in (0, 1):
    c = machine(camp)
    c.mem_write(0xffff0000, RAM)
    w(c, S['CAMP'], camp)
    w(c, 0xffff26f5, 0)
    w(c, INV+11, 255, 1)
    run(c, 0x8faa)
    base = bytes(c.mem_read(0xffff259a, 12))
    w(c, INV+11, 15, 1)
    run(c, 0x8faa)
    assert rd(c, 0xffff25a3, 1) == base[9] | 4
    for gas in (255, 15, 79):
        for face in (255, 16):
            w(c, INV+11, gas, 1)
            w(c, INV+12, face, 1)
            run(c, 0x8faa)
            probe = machine(1-camp)
            probe.mem_write(0xffff2580, bytes(c.mem_read(0xffff25b4, 24)))
            run(probe, 0xe94, 0x124a)
            assert rd(probe, S['CAMP']) == camp
            items = probe.mem_read(INV, 52)
            assert (15 in items) == (gas == 15) and (16 in items) == (face == 16)

    for bitset in range(16):
        probe = machine(1-camp)
        buf = bytearray(base)
        for j, (i, bit) in enumerate(((0, 2), (2, 2), (9, 4), (10, 2))):
            if bitset & (1 << j):
                buf[i] ^= bit
        buf[11] = sum(buf[:11]) % 256
        probe.mem_write(0xffff259a, bytes(buf))
        run(probe, 0x92c8)
        probe.mem_write(0xffff2580, bytes(probe.mem_read(0xffff25b4, 24)))
        run(probe, 0xe94, 0x124a)
        assert rd(probe, S['CAMP']) == camp
        state = bytes(probe.mem_read(0xffff0000, 0x2580) +
                      probe.mem_read(0xffff2600, 0x5a00))
        if not bitset:
            ref = state
        assert (state == ref) == (bitset in (0, 8))
        assert (15 in probe.mem_read(INV, 52)) == bool(bitset & 4)
print('PASS decoder probe: 10:1 alone neutral; 9:2 restores Gas Mask')

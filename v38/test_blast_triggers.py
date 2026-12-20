"""python v38/test_blast_triggers.py v37.bin — alarms, gas and Parking exits."""
from collections import Counter
from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_A5, UC_M68K_REG_D0
from test_storage import MAP, INV, w, rd, run, travel, save, resume
from test_breach import arm, detonate
from test_beam import setup, blast_near
from test_respawn import free, cell, hit

GAS, ALARM, LEFT = 0xffff26f2, 0xffff29ba, 0xffff29bc


def alarm(c, f):
    for gas, active in ((0, 0), (255, 0), (0, 65535), (255, 65535)):
        u = setup(c, f)
        arm(u, free(u)[0])
        w(u, GAS, gas, 1)
        w(u, ALARM, active)
        w(u, LEFT, 73)
        u.reg_write(UC_M68K_REG_A5, 0xffff2032)
        if active:
            run(u, 0x96fa)
            assert (rd(u, GAS, 1), rd(u, ALARM), rd(u, LEFT)) == (gas, active, 73)
        else:
            run(u, 0x96fa, 0x150b4)
            sound = u.reg_read(UC_M68K_REG_D0) & 65535
            actual = rd(u, GAS, 1), rd(u, ALARM), rd(u, LEFT), sound
            if f == (15 if c else 10) and not gas:
                assert actual == (255, 0, 73, 35)
            else:
                assert actual == (gas, 65535, 500, 31)


def false_alarm(c):
    # Invoke the terminal command without adding a terminal to either map.
    u = setup(c, 15 if c else 10)
    assert 0xa1 not in u.mem_read(MAP, 4000)
    dose = 0xffff272a
    w(u, dose, 72)
    u.mem_write(0x150b4, b'\x4e\x75')  # audio output only
    for n in range(2):
        run(u, 0x7d0e)
        assert (rd(u, ALARM), rd(u, LEFT)) == ((65535, 500) if n else (0, 0))
        run(u, 0x7ce4, 0x7dc2)  # False Alarm through to UI redraw
        assert (rd(u, ALARM), rd(u, LEFT), rd(u, GAS, 1), rd(u, dose)) == (0, 0, 255, 72+n)
        run(u, 0x32d2, 0x32e0)
        assert rd(u, dose) == 73+n
    travel(u, 5)
    assert rd(u, GAS, 1) == 0 and rd(u, dose) == 74


def stand(u, j, height=0):
    a = 0xffff4412
    w(u, a+8, (j%80)*256+128)
    w(u, a+12, (49-j//80)*256+128)
    w(u, a+10, height)
    w(u, a+46, 100)
    u.reg_write(UC_M68K_REG_A0, a)


def parking(c):
    u = setup(c, 6)
    exits = [i for i, v in enumerate(u.mem_read(MAP, 4000)) if v == 27]
    def affected(i):
        return sum(-8 <= j%80-i%80 <= 7 and -8 <= j//80-i//80 <= 7 for j in exits)
    i = max(free(u), key=affected)
    assert affected(i) == len(exits)//2 == (16 if c else 5)
    arm(u, i)
    detonate(u)
    assert all(cell(u, j) == 27 for j in exits)
    j = next(j for j in exits if -8 <= j%80-i%80 <= 7 and -8 <= j//80-i//80 <= 7)
    stand(u, j)
    u.mem_write(INV, b'\xff'*52)
    run(u, 0xad82)
    w(u, INV, 30, 1)
    stand(u, j, 101)
    run(u, 0xad82)
    stand(u, j, 100)
    run(u, 0xad82, 0x2eb0)
    travel(u, 5)
    u = resume(c, save(u), 5)
    travel(u, 6)
    assert all(cell(u, j) == 27 for j in exits)


def floors():
    counts = Counter()
    for c in (0, 1):
        false_alarm(c)
        parking(c)
        for f in range(16):
            alarm(c, f)
            for j, v in enumerate(setup(c, f).mem_read(MAP, 4000)):
                if v & 63 == 0x1b:
                    assert f == 6 and v == 0x1b
                if v not in (0x18, 0x1b, 0x8e):
                    continue
                counts[v] += 1
                u = setup(c, f)
                blast_near(u, j)
                if v == 0x18:
                    assert cell(u, j) == v
                    stand(u, j)
                    run(u, 0xad82, 0x7d0e)
                elif v == 0x1b:
                    assert cell(u, j) == v
                    hit(u, j)
                    assert cell(u, j) == v
                    stand(u, j)
                    w(u, INV, 30, 1)
                    run(u, 0xad82, 0x2eb0)
                else:
                    assert cell(u, j) == 0
    assert counts == {0x18: 130, 0x1b: 42, 0x8e: 220}
    print('PASS 128 alarm/gas cases, False Alarm, 130 sensors, 42 exits, 220 spawn cells, jump and SRAM')


if __name__ == '__main__':
    floors()

"""python v38/test_beam.py /path/to/v37.bin"""
from test_storage import MAP, new, load, drop, contents, check, travel, save, resume, w, run
from test_respawn import cell, hit, plant, free
from unicorn.m68k_const import UC_M68K_REG_A5


def blast_near(u, j):
    i = min(free(u), key=lambda p: (p%80-j%80)**2 + (p//80-j//80)**2)
    assert max(abs(j%80-i%80), abs(j//80-i//80)) < 8
    w(u, MAP+i, 0x38, 1)
    w(u, 0xffff2192, MAP+i, 4)
    u.reg_write(UC_M68K_REG_A5, 0xffff2032)
    run(u, 0x96fa, 0x977e)


def setup(c, f):
    u = new(c)
    load(u, f)
    return u


def test():
    count = 0
    for c in (0, 1):
        for f in range(16):
            for j, v in enumerate(setup(c, f).mem_read(MAP, 4000)):
                if v != 0x8a:
                    continue
                count += 1
                u = setup(c, f)
                blast_near(u, j)
                assert u.mem_read(MAP+j, 4) == bytes([0x4a, 0, 0, 0])
                u = setup(c, f)
                hit(u, j)
                assert u.mem_read(MAP+j, 4) == bytes([0x4a, 0, 0, 0])
                goal = contents(u)
                for k, raw in enumerate((0x27, 0x67, 0x3a), 1):
                    drop(u, goal, j+k, raw)
                expected = u.mem_read(MAP+j, 4)
                hit(u, j)
                assert u.mem_read(MAP+j, 4) == expected
                blast_near(u, j)
                assert u.mem_read(MAP+j, 4) == expected
    assert count == 89
    u = setup(0, 1)
    j = u.mem_read(MAP, 4000).index(0x8a)
    hit(u, j)
    goal = contents(u)
    drop(u, goal, j+1, 0x67)
    plant(u, j+2)
    drop(u, goal, j+3, 0x3a)
    hit(u, j)
    blast_near(u, j)
    for t in (u, resume(0, save(u), 1)):
        check(t, goal)
        assert cell(t, j+2) == 0x12
        travel(t, 0)
        travel(t, 1)
        check(t, goal)
        assert cell(t, j+2) == 0x12
    print('PASS 89 emitters: active beams, repeated hit, Bomb, pickups and device after Continue')


if __name__ == '__main__':
    test()

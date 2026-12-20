"""Trace the actual Bomb damage callback on every initial $801C."""
from test_storage import rd, run, travel, save, resume, w, MAP
from test_respawn import SLOTS, row, VIEW, kill, plant
from test_beam import setup, blast_near
from unicorn.m68k_const import UC_M68K_REG_A0


def explode(u, a):
    j = (49-rd(u, a+12)//256)*80 + rd(u, a+8)//256
    blast_near(u, j)
    effect = u.reg_read(UC_M68K_REG_A0)
    assert rd(u, effect+2) == 0x8015
    for _ in range(4):
        u.reg_write(UC_M68K_REG_A0, effect)
        run(u, 0x980a)


def recover(u, a):
    assert rd(u, a+0x3a, 4) == 0xc4e0
    ticks = rd(u, a+0x38)+1
    assert 128 <= ticks <= 383
    for _ in range(ticks):
        assert rd(u, a+0x3a, 4) == 0xc4e0
        u.reg_write(UC_M68K_REG_A0, a)
        run(u, 0xc4e0, 0xc4fe)  # stop at common sprite submit
    assert rd(u, a+0x3a, 4) == 0xc2ea and rd(u, a+0x1a) == 30


def verify(c, f, n):
    u = setup(c, f)
    a = rd(u, SLOTS+4*n, 4)
    assert rd(u, a+0x1a) == 15
    # The untouched Disruptor collision is the reference, not a second
    # implementation of the visual effect. Clear a lamp if under a spawn.
    ref = setup(c, f)
    j = (49-rd(ref, a+12)//256)*80 + rd(ref, a+8)//256
    w(ref, MAP+j, 0, 1)
    plant(ref, j)
    ref.reg_write(UC_M68K_REG_A0, a)
    run(ref, 0xaee2)
    assert rd(ref, a+2) == 0x841c
    explode(u, a)
    assert u.mem_read(a, 86) == ref.mem_read(a, 86)
    # A checkpoint before any render must not revive the robot.
    t = resume(c, save(u, 0), 0)
    assert rd(t, row(f)+2) & (1 << n)
    travel(t, f)
    assert not rd(t, SLOTS+4*n, 4)
    travel(t, 0)
    w(t, row(f), 1)
    w(t, VIEW, 0x2106, 4)
    run(t, 0x3302)
    travel(t, f)
    assert rd(t, rd(t, SLOTS+4*n, 4)+2) == 0x801c
    for _ in range(26):
        assert rd(u, a+2) == 0x841c
        u.reg_write(UC_M68K_REG_A0, a)
        run(u, rd(u, a+4, 4))
    assert rd(u, a+2) == 0 and rd(u, SLOTS+4*n, 4) == 0xffffffff
    # Normal hits still allow a restart. Bomb works both before and after it.
    for restart in (False, True):
        v = setup(c, f)
        kill(v, n)
        assert rd(v, a+0x3a, 4) == 0xc4e0
        if restart:
            recover(v, a)
        explode(v, a)
        assert rd(v, a+2) == 0x841c and rd(v, a+0x3a, 4) == 0xbd5e


if __name__ == '__main__':
    count = 0
    for c in (0, 1):
        for f in range(16):
            u = setup(c, f)
            for n in range(10):
                a = rd(u, SLOTS+4*n, 4)
                if a and rd(u, a+2) == 0x801c:
                    verify(c, f, n)
                    count += 1
    assert count == 30
    print('PASS 30 robots: native Disruptor parity, release, shutdown, restart, Continue, expiry')

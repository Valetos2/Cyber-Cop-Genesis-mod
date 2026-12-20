"""Trace the actual Bomb damage callback on every initial $801C."""
from test_storage import rd, run, travel
from test_respawn import SLOTS, row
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
    explode(u, a)
    assert rd(u, a+0x1a) == 0xfff1
    recover(u, a)
    # Additional explosions injected only for threshold testing.
    explode(u, a)
    assert rd(u, a+0x1a) == 0 and rd(u, a+0x3a, 4) == 0xc2ea
    explode(u, a)
    assert rd(u, a+0x3a, 4) == 0xc4e0
    travel(u, 0)
    assert not rd(u, row(f)+2) & (1 << n)
    travel(u, f)
    a = rd(u, SLOTS+4*n, 4)
    assert rd(u, a+2) == 0x801c and rd(u, a+0x3a, 4) == 0xc2ea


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
    print('PASS 30 regenerating robots, Bomb damage, recovery, zero HP, return')

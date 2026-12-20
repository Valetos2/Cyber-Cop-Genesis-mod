"""Exercise real lift panels, external door timer and checkpoint after Bomb."""
from test_storage import (MAP, FLOOR, BUS, BUTTONS, EMPTY, rd, w, run, travel, resume)
from test_beam import setup, blast_near
from test_respawn import cell
from unicorn.m68k_const import UC_M68K_REG_D0, UC_M68K_REG_A5


def interact(u, at, item):
    w(u, 0xffff2442, MAP+at, 4)
    run(u, 0x9e4a, 0x9ea4)
    nearby = u.mem_read(0xffff2f84, 9)
    assert item in nearby, (at, item, nearby)
    w(u, 0xffff2742, nearby.index(item))
    run(u, 0x727c)


def call(u, j, side):
    # The call panel faces the caller from the neighboring tile.
    interact(u, j+side, 33)
    assert rd(u, 0xffff226e, 4) == 0x8c36
    u.reg_write(UC_M68K_REG_D0, int(side == 1))
    run(u, 0x8c36)
    assert rd(u, 0xffff2186) == 1
    w(u, 0xffff2798, (rd(u, 0xffff0858)+rd(u, 0xffff085a)) & 65535)
    run(u, 0x8b18)
    run(u, 0x8b18, 0x2190)
    for k in range(50):
        u.reg_write(UC_M68K_REG_A5, 0xffff2032)
        run(u, 0x9c20)
        if cell(u, j) in (8, 0x48):
            break
    assert cell(u, j) in (8, 0x48)


def ride(u, target, panel):
    w(u, 0xffff26bc, 7*32)
    interact(u, panel-80, 35)
    assert rd(u, 0xffff226e, 4) == 0x8e74
    button = BUTTONS.index(target)*2
    u.reg_write(UC_M68K_REG_D0, button)
    run(u, 0x8e74)
    assert rd(u, 0xffff7dca) == 0xb1
    u.reg_write(UC_M68K_REG_D0, button)
    run(u, 0x8e22, 0x8e50)
    assert rd(u, FLOOR) == target


def check_lift(c, f, panel, opened):
    u = setup(c, f)
    for p in (0x1646, 0x2930, 0x4d18, 0x150b4, 0x8f4a):
        u.mem_write(p, bytes.fromhex('4e75'))
    side = 1 if cell(u, panel-159) == 0xe4 else -1
    j = panel-160+side
    door = cell(u, j)
    assert door in (0xa4, 0xe4)
    if opened:
        call(u, j, side)
    blast_near(u, panel)
    assert cell(u, panel) == 0xa3 and cell(u, panel-160) == 12
    if not opened:
        assert cell(u, j) == door
        call(u, j, side)
    assert cell(u, j) == (door & 64) | 8
    for _ in range(51):
        u.reg_write(UC_M68K_REG_A5, 0xffff2036)
        run(u, 0x9d00)
    assert cell(u, j) == door
    target = 0 if f else 1
    ride(u, target, panel)
    v = resume(c, bytes(u.mem_read(BUS, len(EMPTY))), target)
    for t in (u, v):
        travel(t, f)
        assert [cell(t, k) for k in (panel, panel-160, j)] == [0xa3, 12, door]


if __name__ == '__main__':
    count = 0
    for c in (0, 1):
        for f in BUTTONS:
            for j, b in enumerate(setup(c, f).mem_read(MAP, 4000)):
                if b == 0xa3:
                    for opened in (False, True):
                        check_lift(c, f, j, opened)
                        count += 1
    assert count == 112
    print('PASS 56 lifts, open and closed: blast, call, door timer, ride, Continue and return')

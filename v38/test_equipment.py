"""python v38/test_equipment.py v37.bin. Run real M68000 mouse and inventory code."""
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2
from equipment import MOUSE
from test_storage import INV, MAP, ROM, w, rd, run, new, load, save, resume, inv

N, M, P = 0xffff01a0, 0xffff0180, 0xffff0200
SEL, ITEM, VIEW = 0xffff2740, 0xffff21ba, 0xffff26b8
FOCUS, MODE = 0xffff202a, 0xffff270a
HEAD, ARM, CHEST = (291, 20), (276, 44), (292, 40)


def prepare(u):
    # The storage harness normally skips graphics. Restore inventory code
    # (including already translated blocks on resume), just omit VBlank wait.
    for a in (0x6e98, 0x6e86, 0x6738):
        u.mem_write(a, ROM[a:a+2])
    u.mem_write(0x2930, b'\x4e\x75')
    u.ctl_flush_tb()
    for a, v in [(M, 0x4d53), (N, 1), (P, 1), (P+38, 1), (P+6, 0x5348),
                 (P+116, 1), (0xffff0004, 255), (0xffff0006, 255)]:
        w(u, a, v)
    w(u, M+18, 255, 1)
    w(u, VIEW, 0x2106, 4)
    w(u, FOCUS, 0x56a8, 4)
    w(u, MODE, 0, 1)
    return u


def start(c):
    u = prepare(new(c))
    load(u, 0)
    run(u, 0x23c6)
    u.reg_write(UC_M68K_REG_D1, 0)
    run(u, 0x6e98)
    return u


def frame(u, pos, held, edge):
    w(u, N+4, pos[0])
    w(u, N+6, pos[1])
    w(u, M+12, held)
    w(u, M+16, edge)
    run(u, MOUSE['consume'])


def click(u, pos, slot):
    before = u.mem_read(INV, 52)
    def focus():
        return rd(u, FOCUS, 4), rd(u, MODE, 1), rd(u, VIEW, 4), rd(u, N)
    state = focus()
    for buttons in ((1, 1), (1, 0), (0, 0)):
        frame(u, pos, *buttons)
        assert (rd(u, SEL), rd(u, ITEM)) == (slot, before[slot]), (pos, slot, rd(u, SEL), rd(u, ITEM))
        assert u.mem_read(INV, 52) == before and focus() == state
        assert (rd(u, N+4), rd(u, N+6)) == pos and not rd(u, N+20, 4)


def standard(c):
    u = start(c)
    for pos, slots in [(HEAD, [1,2,3,0]), (ARM, [2,5,6,7,2]),
                       (CHEST, [8,9,8]), ((292,58), [20]), ((274,67), [28])]:
        for slot in slots:
            click(u, pos, slot)
    # An empty region, a gap and another click on the same item.
    for pos in [(307,43), (292,62), (274,67), (287,14), (297,20), (35,20)]:
        click(u, pos, 28)
    # Actual right and left inventory buttons still step through all groups.
    for x, slot in [(208,32), (208,0), (196,32), (196,28)]:
        frame(u, (x,156), 1, 1)
        frame(u, (x,156), 0, 0)
        assert rd(u, SEL) == slot
    click(u, HEAD, 0)
    frame(u, HEAD, 1, 1)
    for _ in range(10):
        frame(u, ARM, 1, 0)
    frame(u, ARM, 0, 0)
    assert rd(u, SEL) == 1
    # Buffered quick tap, with the physical button already up.
    frame(u, HEAD, 0, 1)
    assert rd(u, SEL) == 2
    frame(u, HEAD, 0, 0)
    for mask in (2, 0):
        frame(u, HEAD, mask, mask)
        assert rd(u, SEL) == 2
    v = prepare(resume(c, save(u), 0))
    assert v.mem_read(INV, 52) == u.mem_read(INV, 52) and rd(v, SEL) == 2
    v.reg_write(UC_M68K_REG_D1, rd(v, SEL))
    run(v, 0x6e98)
    click(v, HEAD, 3)


def custom(c):
    u = start(c)
    run(u, 0x1080c)
    # Real purchase allocation, independent of intro graphics and money.
    for item in (3, 0, 17, 28, 21, 7, 9, 13, 18):
        w(u, 0xffff4412, item)
        run(u, 0xfdb0)
    w(u, 0xffff2712, 0, 1)
    w(u, 0xffff26f3, c*255, 1)
    run(u, 0x2c22)
    assert [rd(u, INV+i, 1) for i in [0,4,8,12,16,24,36,40]] == [17,28,13,21,7,9,3,0]
    assert rd(u, INV+9, 1) == 29 and rd(u, INV+10, 1) == (255 if c else 17)
    click(u, HEAD, 0)
    click(u, ARM, 4)
    click(u, (273,74), 36)
    click(u, (284,80), 40)
    click(u, (308,45), 12)
    click(u, (308,45), 13)
    u.reg_write(UC_M68K_REG_D1, 0)
    w(u, 0xffff026c, 0x100+c)
    run(u, MOUSE['lab_inventory35'])
    click(u, HEAD, 1)
    click(u, ARM, 4)
    click(u, CHEST, 8)
    click(u, (308,43), 12)
    click(u, (308,43), 13)
    click(u, (308,43), 15)
    click(u, (292,58), 1)



def hud(c):
    # Compare against the actual names sent by $6738, including short tiles
    # at the outer edges of the thighs. The wrist markers have no updates.
    u = start(c)
    names = {}
    def store(m, *_):
        names[m.reg_read(UC_M68K_REG_D2)&65535] = m.reg_read(UC_M68K_REG_D0)&65535
    u.hook_add(UC_HOOK_CODE, store, begin=0x35fe, end=0x35fe)
    u.ctl_flush_tb()
    u.mem_write(INV, b'\xff'*52)
    run(u, 0x6738)
    blank = names.copy()
    points = [(292,20), (276,44), (292,45), (308,44), (276,58), (292,58),
              (308,58), (275,67), None, (274,76), (284,83), (300,83), (309,76)]
    for group, pos in enumerate(points):
        off = group*4
        u.mem_write(INV, b'\xff'*52)
        u.mem_write(INV+off, bytes([9,73,9,21]))
        names.clear()
        run(u, 0x6738)
        changed = {a for a in names if names[a] != blank[a]}
        if group in (5,7,8):
            assert not changed
        else:
            x, y = pos
            assert 0xe000 + y//8*128 + x//8*2 in changed
        if pos:
            # One working stack, a broken copy and a different last item.
            for i in [0,1,3,0]:
                click(u, pos, off+i)
            u.mem_write(INV+off, b'\xff\xff\xff\x15')
            click(u, pos, off+3)
        else:
            w(u, INV, 12, 1)
            w(u, SEL, 0)
            w(u, ITEM, 12)
            w(u, INV+32, 40, 1)
            click(u, (309,67), 32)


def pickups(c):
    u = start(c)
    j = next(i for i, v in enumerate(u.mem_read(MAP, 4000)) if v == 0 and 100<i<3800)
    w(u, 0xffff2442, MAP+j, 4)
    for i, raw in enumerate([42,43,44,45]):
        w(u, MAP+j, raw, 1)
        u.mem_write(INV+52, bytes([inv(raw)]) + b'\xff'*9)
        w(u, 0xffff2742, 0)
        run(u, 0x6ace)
        assert not rd(u, MAP+j, 1) and rd(u, SEL) == 10+i
    click(u, CHEST, 8)
    click(u, (308,44), 12)
    dropped = rd(u, ITEM)
    remaining = rd(u, INV+13, 1)
    w(u, 0xffff441c, 0)
    w(u, 0xffff4440, 100)
    run(u, 0x6cb2)
    assert inv(rd(u, MAP+j, 1)) == dropped and rd(u, INV+12, 1) == remaining
    click(u, HEAD, 0 if rd(u, ITEM) != 0 else 1)
    click(u, (308,44), 12)


def modes(c):
    for a, val, size in [(P,0,2), (N,0,2), (VIEW,0x7070,4)]:
        u = start(c)
        w(u, a, val, size)
        frame(u, HEAD, 1, 1)
        assert rd(u, SEL) == rd(u, ITEM) == 0
    for view in (0x87c8, 0x8358, 0x8476, 0x8576):
        u = start(c)
        w(u, VIEW, view, 4)
        w(u, MODE, 255, 1)
        w(u, 0xffff26e2, 255, 1)
        click(u, (292,58), 20)
        click(u, (274,67), 28)
        click(u, HEAD, 0)


def clock(c):
    u = start(c)
    names = {}
    def store(m, *_):
        names[m.reg_read(UC_M68K_REG_D2)&65535] = m.reg_read(UC_M68K_REG_D0)&65535
    u.hook_add(UC_HOOK_CODE, store, begin=0x35fe, end=0x35fe)
    u.ctl_flush_tb()
    w(u, 0xffff2196, 0)
    w(u, 0xffff2198, 0x10)
    w(u, 0xffff219a, 65535)
    w(u, 0xffff219c, 0x125959, 3)
    w(u, 0xffff219f, 0x000001, 3)
    before = u.mem_read(0xffff2196, 12)
    for _ in range(2):
        click(u, (309,67), 32)
        assert [names[i] for i in range(0xec36,0xec40,2)] == [0x1c,0x1d,0x25,0x20,0x24]
        assert u.mem_read(0xffff2196, 12) == before
    run(u, 0x9978)
    assert rd(u, 0xffff219c, 3) == 0x130000 and rd(u, 0xffff2198) == 9
    click(u, (274,67), 28)
    run(u, 0x3954)
    assert rd(u, 0xffff2708, 1) == 255 and rd(u, 0xffff219c, 3) == 0x130001


def charge(c):
    u = start(c)
    for pc in (0x51bc,0x9342,0xdf6e,0x4d18,0x5122,0x38bc,0x79ba,0x38c8,0x7994):
        u.mem_write(pc, b'\x4e\x75')  # omit panel graphics / waits
    w(u, 0xffff2a26, 394)
    w(u, 0xffff2a28, 512)
    def use():
        frame(u, (228,158), 1, 1)
        frame(u, (228,158), 0, 0)
    click(u, HEAD, 1)
    use()
    assert rd(u, VIEW, 4) == 0x8358 and rd(u, ITEM) == 6
    click(u, HEAD, 0)
    click(u, (292,58), 20)
    assert not rd(u, 0xffff26ef, 1)
    use()
    assert rd(u, 0xffff26ef, 1) == 255
    run(u, 0x8358, 0x8378)
    assert rd(u, 0xffff2a26) == 512 and rd(u, INV+1, 1) == 255 and rd(u, INV+20, 1) == 6


if __name__ == '__main__':
    for campaign in (0,1):
        standard(campaign)
        custom(campaign)
        hud(campaign)
        pickups(campaign)
        modes(campaign)
        clock(campaign)
        charge(campaign)
        print('PASS', campaign, 'HUD, stock, creation, lab, pickups/drop, duplicates, edges, panels, SRAM, charge')

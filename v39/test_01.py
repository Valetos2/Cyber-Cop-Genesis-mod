"""python3 v39/test_01.py 39t01.bin. No saved game or private RAM needed."""
import hashlib
from pathlib import Path
import sys
import tempfile

from unicorn.m68k_const import UC_M68K_REG_D5, UC_M68K_REG_D7

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'renderlab'))
from test_24 import T


def decimal(packed):
    return int(format(packed, 'x'))


def run(rom):
    data = rom.read_bytes()
    assert hashlib.sha256(data).hexdigest() == '07f6ff0c49c371d10623512a0b5c5d8ab43ca9d7927f0f6509f544c103113f0d'
    with tempfile.TemporaryDirectory() as td:
        ram = Path(td) / 'empty.ram'
        ram.write_bytes(bytes(65536))
        t = T(str(rom), ram)

    # Stub only the scene render here. Draw both debug rows with the game code.
    t.u.mem_write(0xcf72, bytes.fromhex('4e75'))

    def weight(item):
        # Match the existing two lookups, including bit 6 on broken items.
        return decimal(data[0xa002 + data[0xa003 + 2 * item]])

    def check(limit, items, selected=0, debug=True):
        inv = bytes(items).ljust(52, b'\xff')
        assert len(inv) == 52
        t.u.mem_write(0xffff2f50, inv)
        t.write(0xf18, 255 if debug else 0, 1)
        t.write(0x4fd4, 0xffff4fd8, 4)
        t.write(0x2740, selected)
        t.run(0x2cb2)
        load = sum(weight(item) for item in inv if item < 128)
        assert load == decimal(t.u.reg_read(UC_M68K_REG_D5) & 65535)
        assert limit == decimal(t.u.reg_read(UC_M68K_REG_D7) & 65535)
        assert bool(t.rd(0x26fc, 1)) == (load >= limit)

        free = limit - load - 1
        row = f'L{load:03} M{limit:03} '
        row += f'F{free:03}' if free >= 0 else f'X{-free:03}'
        if selected < len(inv) and inv[selected] < 128:
            item = inv[selected]
            row += (' B' if item & 64 else ' I') + f'{weight(item):02}'
        expected = (row if debug else '').ljust(18)
        before = t.buf()
        t.run(0x2d8356)
        after = t.buf()
        assert before[0x2000:0x4800] == after[0x2000:0x4800]
        for j, ch in enumerate(expected):
            p = 0x9114 + 512 * j
            glyph = before[p:p+32]
            if ch != ' ':
                n = ord(ch) - 64 if ch.isalpha() else int(ch) + 27
                start = 0x30716 + 32 * n
                glyph = data[start:start+32]
            assert after[p:p+32] == glyph, (expected, j, ch)

    def bag(n):
        # Synthetic weights of 15 and 1 allow exact threshold tests.
        return [12] * (n // 15) + [13] * (n % 15)

    for agent, limit in enumerate([280, 280, 250, 220, 230, 200]):
        t.u.mem_write(0xffff0000, t.ram)
        t.write(0x2a38, agent)
        t.run(0x29f6)
        for item in [*range(32), 38]:
            for state in [0, 64]:
                check(limit, [item | state])
        for n in (0, 1, 89, 90, 99, 100, 101, limit-2, limit-1, limit,
                  limit+1, limit+9, limit+99, limit+100, 780):
            check(limit, bag(n))
        check(limit, [0, 5, 77], 2)
        check(limit, [0], 1)
        check(limit, [0], 65535)
        check(limit, [0], debug=False)
        print(agent, limit, 'OK')

    for strength in range(1, 10):
        for endurance in range(1, 10):
            t.write(0x2a18, strength, 1)
            t.write(0x2a1a, endurance, 1)
            limit = 10 * (2 * strength + endurance + 1)
            for n in (limit-1, limit, limit+1):
                check(limit, bag(n))
    print('All 81 STR/END pairs passed on both sides and at equality')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run tests with assertions enabled')
    run(Path(sys.argv[1]))

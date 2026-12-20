"""python v38/test_mission_blast.py v37.bin [private Amiga Mission program]"""
from pathlib import Path
import hashlib
import sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A2,
        UC_M68K_REG_A4, UC_M68K_REG_D3, UC_M68K_REG_D4, UC_M68K_REG_A7, UC_M68K_REG_SR)
from test_beam import setup, blast_near
from test_storage import MAP, run, w, travel, save, resume
from test_respawn import hit, row, VIEW, cell

OUTCOME = {0x9c: 0x9c, 0x9d: 0x5d, 0x9e: 0x5e}


def amiga(path):
    code = Path(path).read_bytes()
    assert hashlib.sha256(code).hexdigest() == '14c7f3a97dc3eb65e2374c7b83fb5252acef8e9d0f7c0f9e2b88cdc8d1a0a7ff'
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    u.mem_map(0, 0x100000)
    u.mem_write(0x4000, code[0x4000:])
    u.reg_write(UC_M68K_REG_SR, 0x2700)
    grid = 0x3ea9e
    center = grid + 25*80 + 40
    for raw, expected in {**OUTCOME, 0x95: 0xd5}.items():
        for pc in (0xcbb6, 0xb62e):
            u.mem_write(grid, bytes(4000))
            w(u, center+1, raw, 1)
            u.reg_write(UC_M68K_REG_A2, center+1)
            u.reg_write(UC_M68K_REG_A4, center)
            u.reg_write(UC_M68K_REG_D3, 40)
            u.reg_write(UC_M68K_REG_D4, 25)
            w(u, 0xeff00, 0xf0000, 4)
            u.reg_write(UC_M68K_REG_A7, 0xeff00)
            u.emu_start(pc, 0xf0000, count=300000)
            assert u.reg_read(UC_M68K_REG_PC) == 0xf0000
            assert u.mem_read(center+1, 1)[0] == expected
    print('PASS Amiga Mission damage and bomb procedures')


def genesis():
    count = 0
    for f in range(16):
        for j, v in enumerate(setup(1, f).mem_read(MAP, 4000)):
            if v not in OUTCOME:
                continue
            count += 1
            u = setup(1, f)
            hit(u, j)
            assert cell(u, j) == OUTCOME[v]
            u = setup(1, f)
            blast_near(u, j)
            assert cell(u, j) == OUTCOME[v]
            other = 0 if f else 1
            travel(u, other)
            t = resume(1, save(u), other)
            travel(t, f)
            assert cell(t, j) == OUTCOME[v]
            travel(t, other)
            w(t, row(f), 1)
            w(t, VIEW, 0x2106, 4)
            run(t, 0x3302)
            travel(t, f)
            assert cell(t, j) == v
    assert count == 246
    print('PASS 246 Mission props: hit, Bomb, Continue and expiry')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        amiga(sys.argv[2])
    genesis()

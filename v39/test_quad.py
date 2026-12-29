"""Test the MD quad append limit on 68000, without a savestate or a ROM dump in git."""
import sys
from pathlib import Path
from struct import pack

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A7,
                                UC_M68K_REG_SR)
from quad_guard import APPEND, LAMPS, QUADS, guarded


def boundary(cart, fixed):
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    cpu.mem_map(0, len(cart))
    cpu.mem_map(0xffff0000, 65536)
    cpu.mem_write(0, cart)
    cpu.reg_write(UC_M68K_REG_SR, 0x2700)
    # Stub only projection. Advance A1 over the four projected (x,y) pairs.
    cpu.mem_write(0xd452, bytes.fromhex('43e9001070004e75'))  # lea 16(a1),a1 / moveq #0,d0 / rts
    for used in range(12):
        start = QUADS + 18 * used
        accepted = used < (10 if fixed else 11)
        before = bytearray([0xa5] * (18 * 12))
        before[180:184] = pack('>I', LAMPS + 4)
        cpu.mem_write(QUADS, bytes(before))
        cpu.mem_write(QUADS-4, pack('>I', start))
        cpu.reg_write(UC_M68K_REG_A7, 0xfffffe00)
        cpu.mem_write(0xfffffe00, pack('>I', 0x1efff0))
        cpu.emu_start(APPEND, 0x1efff0, count=32)
        assert cpu.reg_read(UC_M68K_REG_PC) == 0x1efff0
        if accepted:
            before[18*used:18*used+2] = pack('>H', 11)
        assert cpu.mem_read(QUADS, len(before)) == before, used
        assert cpu.mem_read(QUADS-4, 4) == pack('>I', start + 18 * accepted)
        assert (cpu.mem_read(LAMPS, 4) != pack('>I', LAMPS + 4)) == (used == 10 and not fixed)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run tests with assertions enabled')
    original = Path(sys.argv[1]).read_bytes()
    corrected = guarded(original)
    boundary(original, False)
    boundary(corrected, True)
    if len(sys.argv) > 2:
        boundary(Path(sys.argv[2]).read_bytes(), True)
    print('Quad list, 0..11 slots occupied: original overflow reproduced, boundary protected')

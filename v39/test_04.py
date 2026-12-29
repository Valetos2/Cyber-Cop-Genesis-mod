"""39t04 regression. Supply the original MD 39t03, the new ROM and 38t29 Storage GS1."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_A7,
                                UC_M68K_REG_SR)
from build_04 import build, checksum, MARS
from quad_guard import LAMPS
from test_quad import boundary

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'vr'))
from extract import load_map

STORAGE = 'a0144c152b09a7ca3d05a57abc323b64f4fc2e29bed173c2cabb497f5409b6db'
BASE = 0xffff0000


def word(buf, offset):
    return unpack_from('>H', buf, offset)[0]


def floor_data(source, seed, camp, slot):
    data = bytearray(seed)
    fresh = load_map(source, camp, slot)
    for start, end in [(0x305a, 0x305a+4000), (0x4468, 0x4f7e), (0x1ba0, 0x1c20)]:
        data[start:end] = fresh[start:end]
    for k, v in [(0x800,camp), (0x2606,slot), (0x23b2,0), (0x26c,0)]:
        pack_into('>H', data, k, v)
    data[0x2f50:0x2f84] = b'\xff'*52
    data[0xe00:0xe86] = bytes(0x86)
    pal = unpack_from('>I', source, (0x10b8c,0x22850c)[camp]+slot*4)[0]
    data[0x284c:0x286c] = source[pal:pal+32]
    data[0x288e:0x289c] = source[pal+32:pal+46]
    return data


def pose(data, x, z, yaw, mode=2, radius=32, pitch=0, lines=0):
    data = bytearray(data)
    for k, v in [(0x2622,x), (0x2626,z), (0x441a,x), (0x441e,z), (0x260c,yaw),
                 (0x443a,yaw), (0xf00,mode), (0xf0c,radius*256), (0xf12,radius*256),
                 (0x1a8,pitch), (0x1c0,pitch+70), (0x2240,0), (0x23b0,-1)]:
        pack_into('>H', data, k, v & 65535)
    data[0xf16], data[0x108] = 255*(lines & 1), 255*(lines >> 1)
    return bytes(data)


class Renderer:
    def __init__(self, cart):
        u = self.cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        u.mem_map(0, len(cart))
        u.mem_map(BASE, 65536)
        u.mem_write(0, cart)
        u.reg_write(UC_M68K_REG_SR, 0x2700)
        self.initial = u.context_save()

    def frame(self, data):
        u = self.cpu
        u.context_restore(self.initial)
        u.mem_write(BASE, data)
        for pc in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):
            u.reg_write(UC_M68K_REG_A7, 0xfffffe00)
            u.mem_write(0xfffffe00, pack('>I', 0x1efff0))
            u.emu_start(pc, 0x1efff0, count=500000)
            assert u.reg_read(UC_M68K_REG_PC) == 0x1efff0, hex(pc)
        return bytes(u.mem_read(BASE, 65536))


def output(data):
    end = word(data, 0x4fd6)
    assert 0x4fd8 <= end <= 0x5284 and end % 4 == 0
    queue = data[0x4fd8:end]
    for off in range(0x4fda, end, 4):
        k = word(data, off)
        queue += data[k:k+8]
    return data[0x8934:0xb934], data[0x40ce:0x418e], data[0x23b2:0x2454], queue


def check(old, new, seed):
    assert build(old) == new and len(new) == len(old) == 0x400000
    assert word(new,398) == checksum(new) and new[MARS:] == old[MARS:]
    assert new[0x200000:0x220000] == old[0x200000:0x220000]
    assert sha256(seed).hexdigest() == STORAGE
    boundary(old, False)
    boundary(new, True)
    a, b = Renderer(old), Renderer(new)
    data = floor_data(old, seed, 1, 13)
    for mode in (0,2,3):
        for r in range(16,33,4):
            for yaw in (320,414,446):
                frame = b.frame(pose(data, 0x3344, 0x1c4c, yaw, mode, r))
                q, = unpack_from('>I', frame, 0x5280)
                l, = unpack_from('>I', frame, 0x5338)
                assert q == LAMPS and LAMPS+4 <= l <= 0xffff5724 and (l-LAMPS-4)%10 == 0
    print('L6 boundary, 45 full draws on guarded ROM OK', flush=True)
    total = 0
    for camp, slot, x, z, view in [(0,5,7398,10006,246), (0,7,9196,7313,756),
                                   (1,0,8832,9856,256), (0,6,17322,11511,782)]:
        data = seed if slot == 7 else floor_data(old, seed, camp, slot)
        for i in range(64):
            d = pose(data, x, z, (view + (i//4)*64) & 1023, (2,2,0,3)[i%4],
                     16 + (i%5)*4, (0,-1,0,40)[i%4], (i//4+i)%4)
            assert output(a.frame(d)) == output(b.frame(d)), (camp,slot,i)
            total += 1
    print('World, depth, targets and ordered record headers matched', total)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run tests with assertions enabled')
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'candidate', 'storage'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    state = args.storage.read_bytes()
    check(args.original.read_bytes(), args.candidate.read_bytes(),
          state if len(state) == 65536 else state[9336:9336+65536])

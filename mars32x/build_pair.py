"""One private MD build feeds two cartridges. Python 3.10+ and GNU binutils."""
from hashlib import sha256
from pathlib import Path
import argparse
import os
import re
import struct
import sys
import subprocess
import tempfile

import runtime

# Reviewed Genesis map. A new ROM must be audited before enabling its second target.
REV = '39t03'
MD_SHA = 'ae0a49ecac1bbb687ae254c826aed8d0fd497ab1de1df406e90b558f839c39a8'
BOOT_SHA = '1560453ebb511bfbec67be147c0c067f926c4012659bf8bf65d9478ae2ac7103'
START, END, NEW = 0x200, 0x81e, 0x3f0000
GATE, SH = 0x320, 0x3f1000
# Long absolute JMP sites that return from mod extensions to the MD front end.
RETURNS = (
    0xf03da, 0xf0438, 0xf044e, 0xf046c, 0xf6588, 0xf68ee, 0xf6b64,
    0xf6b80, 0xf6b9c, 0xf6bb8, 0xf6c22, 0xf6c2e, 0xf6f10, 0xf7c50,
    0xf9ad8, 0x1852aa, 0x185ad8, 0x185d2a, 0x1f07a4, 0x1f1b4a,
    0x1f3b6e, 0x1f3b80, 0x1f3ba6, 0x1f3bd6, 0x1f3c96,
)
RELATIVE = {0x89c: 0x386, 0x9a6: 0x386, 0xab4: 0x6d2, 0xf46: 0x6dc, 0x2d8e: 0x386}
SHORT = 0x3bc9fc


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checksum(buf):
    return sum(a for (a,) in struct.iter_unpack('>H', memoryview(buf)[START:])) & 65535


def boot_code(src):
    # Read the SDK locally. Never keep a copy of the program in the source tree.
    s = src.read_text().split('_mars_startup_blob:', 1)[1].split('/*', 1)[0]
    boot = b''.join(struct.pack('>H', int(x, 16)) for x in re.findall(r'0x[0-9a-fA-F]{4}', s))
    require(len(boot) == 0x410 and sha256(boot).hexdigest() == BOOT_SHA, 'Unexpected MARS startup')
    return boot


def assemble(text, sh=False):
    with tempfile.TemporaryDirectory() as d:
        prefix = (os.environ.get('SH2_PREFIX', 'sh4-linux-gnu-') if sh
                  else os.environ.get('M68K_PREFIX', 'm68k-linux-gnu-'))
        args = ['--big', '--isa=sh2'] if sh else ['-m68000', '--register-prefix-optional']
        subprocess.run([prefix+'as', *args, '-o', 'code.o', '-'], cwd=d,
                       check=True, input=text.encode())
        rel = subprocess.check_output([prefix+'objdump', '-r', '-j', '.text', 'code.o'], cwd=d)
        require(b'R_' not in rel, 'Unresolved relocation in runtime')
        subprocess.run([prefix+'objcopy', '-j', '.text', '-O', 'binary', 'code.o', 'code.bin'],
                       cwd=d, check=True)
        return (Path(d)/'code.bin').read_bytes()


def jmp(addr):
    return struct.pack('>HI', 0x4ef9, addr)


def move_frontend(src, rom):
    # Preserve all original offsets within the moved code (including its two tables).
    delta = NEW - START
    block = bytearray(src[START:END])
    # Original PC-relative LEA of the stack top would move along with the code.
    struct.pack_into('>Hh', block, 0x300-START, 0x4ff8, -2)
    outgoing = {}
    calls = 0
    for pc in range(0x2fa, END-2, 2):
        op, disp = struct.unpack_from('>Hh', src, pc)
        target = pc + 2 + disp
        if op == 0x4eba or pc in (0x3b2, 0x4ee, 0x7c0):
            # External JSR(PC), BNE.W and BEQ.W use nearby JMP stubs.
            calls += 1
            require(END <= target < 0x9000, 'Unknown external transfer')
            if target not in outgoing:
                outgoing[target] = NEW + len(block)
                block.extend(jmp(target))
            stub = outgoing[target]
        elif pc in (0x346, 0x34e, 0x38c, 0x418):
            # LEA (PC),An -> BRA.W to LEA abs.l,An and a jump back. Keep CCR.
            stub = NEW + len(block)
            block.extend(struct.pack('>HI', op-1, target) + jmp(delta+pc+4))
            struct.pack_into('>H', block, pc-START, 0x6000)
        else:
            continue
        struct.pack_into('>h', block, pc-START+2, stub-(pc+delta+2))
    require(calls == 77 and NEW+len(block) <= 0x3f0800, 'Frontend layout changed')
    rom[NEW:NEW+len(block)] = block
    for pc in RETURNS:
        op, dst = struct.unpack_from('>HI', src, pc)
        require(op == 0x4ef9 and START <= dst < END, 'Unknown MD return')
        rom[pc:pc+6] = jmp(dst + delta)
    # Four short-range destinations fit behind the cold boot jump, before $81e.
    stubs = {dst: 0x806+6*i for i, dst in enumerate((0x386, 0x6d2, 0x6dc, 0x674))}
    for dst, pos in stubs.items():
        rom[pos:pos+6] = jmp(delta+dst)
    for pc, dst in RELATIVE.items():
        require(pc+2+struct.unpack_from('>h', src, pc+2)[0] == dst, 'Unknown branch')
        struct.pack_into('>h', rom, pc+2, stubs[dst]-pc-2)
    require(struct.unpack_from('>HH', src, SHORT) == (0x4ef8, 0x674), 'Unknown short JMP')
    struct.pack_into('>H', rom, SHORT+2, stubs[0x674])
    return len(block)


def build(md, sdk_file):
    require(sha256(md).hexdigest() == MD_SHA, 'Expected the reviewed 39t03 MD build')
    require(checksum(md) == 0x130d and len(md) == 0x400000, 'Bad MD input')
    rom = bytearray(md)
    require(md[NEW:-2] == struct.pack('>H', 0x511f)*32767, 'Tail is occupied')
    size = move_frontend(md, rom)
    # Keep the entire font writer in one 64 KiB bank. The first 32X page
    # is mapped separately in PicoDrive. Keep all callers at the old entry.
    rom[0x3f0800:0x3f0856] = md[0xffbe:0x10014]
    rom[0xffbe:0xffc4] = jmp(0x3f0800)
    boot = boot_code(sdk_file)
    gate = assemble(runtime.gate(NEW))
    hud = assemble(runtime.HUD)
    require(md[0x2d837a:0x2d8380] == struct.pack(">HI", 0x3839, 0xffff2798), "HUD hook")
    rom[0x2d837a:0x2d8380] = jmp(0x3f0900)
    rom[0x3f0900:0x3f0900+len(hud)] = hud
    queue = assemble(runtime.mars_queue.QUEUE)
    hook = 0x3f0a00
    sprite = assemble(runtime.mars_queue.SPRITES)
    require(md[0xe9b0:0xe9b6] == bytes.fromhex('43f9ffff40ce'), 'Sprite test hook')
    require(hook+len(queue) <= 0x3f0d00 and 0x3f0d00+len(sprite) <= SH, 'Sprite hook overflow')
    rom[0xe9b0:0xe9b6] = jmp(0x3f0d00)
    rom[0x3f0d00:0x3f0d00+len(sprite)] = sprite
    require(0x3f0900+len(hud) <= hook, '68000 hook overflow')
    require(md[0x2126:0x212e] == bytes.fromhex('4eba1d884eba1d0e'), 'Visibility hook')
    rom[0x2126:0x212e] = struct.pack('>HIH', 0x4eb9, hook, 0x600e)  # JSR / BRA.S $213c
    rom[hook:hook+len(queue)] = queue
    sh = assemble(runtime.SH2, sh=True)
    require(GATE+len(gate) <= 0x3c0 and SH+len(sh) <= len(rom)-2 and
            len(sh) <= 0x8000 and len(sh)%4 == 0,
            'Invalid MARS layout')
    rom[:0x100] = struct.pack('>64I', 0x1000000, *([0x3f0]*63))
    rom[0x100:0x110] = b'SEGA 32X        '
    for p in (0x120, 0x150):
        rom[p:p+48] = ('Cyber-Cop '+REV+' 32X '+runtime.BUILD).encode().ljust(48)
    rom[START:0x800] = bytes(0x600)
    for i in range(1, 48):
        dst = struct.unpack_from('>I', md, i*4)[0] if i > 1 else 0x880800
        p = START+6*(i-1)
        rom[p:p+6] = jmp(dst)
    rom[GATE:GATE+len(gate)] = gate
    struct.pack_into('>16s8I', rom, 0x3c0, b'CYBER-COP 32X   ', 0, SH, 0, len(sh),
                     0x06000240, 0x06000244, 0x06000000, 0x06000120)
    rom[0x3f0:0x800] = boot
    rom[0x800:0x806] = jmp(0x880000+GATE)
    rom[SH:SH+len(sh)] = sh
    require(len(rom) == len(md) and rom[0x1b0:0x1bc] == md[0x1b0:0x1bc] and
            rom[0x200000:0x220000] == md[0x200000:0x220000], 'SRAM or ROM size changed')
    struct.pack_into('>H', rom, 0x18e, checksum(rom))
    print('68000 frontend, gate, SH-2 bytes:', size, len(gate), len(sh))
    return bytes(rom)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('md', type=Path)
    parser.add_argument('md_start', type=Path, help='marsdev examples/32x-skeleton/md_src/md_start.s')
    parser.add_argument('out', type=Path)
    parser.add_argument('--test-with', type=Path, help='PicoDrive libretro core for the pair test')
    args = parser.parse_args()
    md = args.md.read_bytes()
    cart = build(md, args.md_start)
    args.out.mkdir(exist_ok=True, parents=True)
    paths = []
    for name, data in [('Cyber-Cop_'+REV+'.bin', md),
                       ('Cyber-Cop_'+REV+'_32X_'+runtime.BUILD+'.32x', cart)]:
        path = args.out/name
        paths.append(path)
        if not path.exists() or path.read_bytes() != data:
            require(path.resolve() != args.md.resolve(), 'Refusing to overwrite input')
            path.write_bytes(data)
        print(name, f'{checksum(data):04X}', sha256(data).hexdigest())
    if args.test_with:
        subprocess.run([sys.executable, Path(__file__).with_name('check_pair.py'), *paths,
                        args.test_with], check=True)


if __name__ == '__main__':
    main()

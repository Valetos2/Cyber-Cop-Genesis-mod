"""Apply the shared 68000 attack checks to the owner's Genesis and 32X 05 images."""
import argparse
import os
from pathlib import Path
from struct import pack_into

from build_game import HERE, digest, pair, require

GEN = 'Cyber-Cop_v39_test06.bin'
MARS = 'Cyber-Cop_39t06_32X_06.32x'
MD05 = '96cddf58887330fe3d4e98da97d5f2dea1822e499d4087a92c8c78c725e5553c'
X05 = 'c2f9f502bee01e8f085e75a6ee35c587abf92071c01270af82da9dc2dcc0d773'
GUARD = 0x3eeb00
# $1F0C10 is robot36_c972 in v36/symbols.json, checked against both 05s.
HOOKS = (
    (0xc40e, '78064ebae8ec', 0x000),
    (0xc648, '78064ebae6b2', 0x020),
    (0xc838, '780a4ebae4c2', 0x040),
    (0xc972, '4ef9003ee580', 0x060),
    (0x1f0c10, '78084eb90000acfe', 0x080),
    (0xcb6c, '317c000a0038', 0x0a0),
    (0xcd56, '317c000a0038', 0x0c0),
    (0xcc2e, '4eba842402400003', 0x0e0),
    (0xbc7c, '33fc0032ffff2220', 0x100),
    (0xa664, '4eb9001f4b2a', 0x120),
    (0xaa54, '2829004a670c', 0x140),
    (0xaa10, 'd044d44531400008', 0x180),
)


def build(data, mars):
    require(digest(data) == (X05 if mars else MD05), 'Expected stock project 39t05')
    os.environ.setdefault('M68K_PREFIX', 'm68k-elf-')
    code = pair.assemble((HERE/'guard06.s').read_text(encoding='ascii'))
    require(len(code) <= 0xa00 and data[GUARD:GUARD+len(code)] ==
            bytes.fromhex('511e')*(len(code)//2), 'Guard overlaps code or test space')
    r = bytearray(data)
    r[GUARD:GUARD+len(code)] = code
    for at, pattern, offset in HOOKS:
        expected = bytes.fromhex(pattern)
        end = at + len(expected)
        require(r[at:end] == expected, 'Unexpected caller at '+hex(at))
        r[at:end] = pair.jmp(GUARD+offset) + bytes.fromhex('4e71')*((len(expected)-6)//2)
    require(r[0x1f98ce:0x1f98d3] == b'39t05', 'Unexpected version label')
    r[0x1f98ce:0x1f98d3] = b'39t06'
    for k in (0x120, 0x150):
        r[k:k+48] = (b'Cyber-Cop 39t06 32X 06' if mars else b'Cyber-Cop_39t06').ljust(48)
    pack_into('>H', r, 398, pair.checksum(r))
    require(len(r) == len(data) and r[0x200000:0x220000] == data[0x200000:0x220000]
            and r[0x3ef500:] == data[0x3ef500:], 'Unexpected layout')
    return bytes(r)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('md05','mars05','out'):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    outputs = {GEN:build(args.md05.read_bytes(), False),
               MARS:build(args.mars05.read_bytes(), True)}
    args.out.mkdir(parents=True, exist_ok=True)
    require(not any((args.out/k).exists() for k in outputs), 'Choose a new folder')
    for name, image in outputs.items():
        with (args.out/name).open('xb') as f:
            f.write(image)
        print(name, image[398:400].hex().upper(), digest(image))

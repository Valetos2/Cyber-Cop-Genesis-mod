"""Owner build of the 41t01 32X wall reuse experiment from the v40 release."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
from struct import pack_into
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'mars32x/game'))
from build_game import pair, require, HERE, SH

SOURCE = '35907550f1a7a78e947d841de83a2bbfcac87136d825dcef32245893a8cf54e0'
MD = '5621197b244363937ab5d75fe948b4cfac93494058f1f751295c892408f2c210'
NAME = 'Cyber-Cop_41t01_32X.32x'
BASE = 0x3f0e00
GATE = 0x3f1e00
os.environ.setdefault('M68K_PREFIX', 'm68k-elf-')


def digest(data):
    return sha256(data).hexdigest()


def finish(r):
    pack_into('>H', r, 398, pair.checksum(r))
    return bytes(r)


def build(cart, stats=False):
    require(digest(cart) == SOURCE, 'Expected the original v40 32X release')
    r = bytearray(cart)
    asm = '.equ game05,1\n' + '\n'.join((HERE/f).read_text('ascii')
                                         for f in ('bridge.s','project.s'))
    old = pair.assemble(asm)
    flags = '.equ game41,1\n' + ('.equ stats41,1\n' if stats else '')
    new = pair.assemble(flags + asm)
    require(BASE + len(new) <= GATE and r[BASE:BASE+len(old)] == old, 'MD bridge')
    require(r[BASE+len(old):GATE] == bytes.fromhex('511f')*((GATE-BASE-len(old))//2),
            'Bridge extension overlaps existing code')
    r[BASE:BASE+len(new)] = new

    def change(site, original, value):
        require(r[SH+site:SH+site+2] == original.to_bytes(2,'big'), hex(site))
        pack_into('>H', r, SH+site, value)

    # v40 SH-2 image. get_job: 2 waits, 3 computes, otherwise enter
    # wait_release. 0 still releases, 4 retains the grant, 6 scales.
    wait = 0x9d4
    require(r[SH+wait:SH+wait+4].hex() == '85b28806', 'wait_release')
    change(0x804, 0xa0fe, 0xa000 | ((wait-0x808)//2))
    # _render: initial pos in words. The old literal 128 is shared with
    # setup() and the cosine lookup. Give r12 a private literal in padding.
    change(0x1882, 0x9c08, 0x9c0c)
    change(0x189e, 0x0009, 0x0300)
    require(r[0x1f98ce:0x1f98d3] == b'  v40', 'Version')
    r[0x1f98ce:0x1f98d3] = b'41t01'
    for k in (0x120,0x150):
        r[k:k+48] = b'Cyber-Cop 41t01 32X'.ljust(48)
    require(len(r) == len(cart) and r[0x200000:0x220000] == cart[0x200000:0x220000],
            'Size or SRAM')
    return finish(r)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('v40_32x', type=Path)
    ap.add_argument('out', type=Path)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    data = build(args.v40_32x.read_bytes())
    with (args.out/NAME).open('xb') as f:
        f.write(data)
    print(NAME, data[398:400].hex().upper(), digest(data))

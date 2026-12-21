"""Standalone render experiment. Use verified test13 as the private input."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import labels
import arena
import visibility
import distance
import runs
import scale
import pitch
import near
import charge
import settings
import seams

BASE_HASH = '0f1e1536c3dbbffafa0a8edaebe6e811c2afb333cd453d70126e8776d926c64b'
ROOT = Path(__file__).resolve().parents[1]
V, W, F = (json.loads((ROOT / f'v{v}/symbols.json').read_text()) for v in (34, '35c', 36))


def assemble(addr, source):
    with tempfile.TemporaryDirectory() as td:
        def tool(n, *args, data=None):
            return subprocess.check_output(['m68k-linux-gnu-' + n, *args], input=data, text=True, cwd=td)
        tool('as', '-m68000', '--register-prefix-optional', '-o', 'lab.o', '-', data=source)
        tool('ld', '-Ttext', hex(addr), '-e', hex(addr), 'lab.o', '-o', 'lab')
        tool('objcopy', '-O', 'binary', '-j', '.text', 'lab', 'raw')
        syms = {s[2]: int(s[0],16) for line in tool('nm','lab').splitlines() if len(s:=line.split()) == 3}
        return Path(td,'raw').read_bytes(), syms


def jump(r, p, a, call=False):
    struct.pack_into('>HI', r, p, 0x4eb9 if call else 0x4ef9, a)


def make(rom):
    if hashlib.sha256(rom).hexdigest() != BASE_HASH:
        raise ValueError('Need Cyber-Cop v38 test13')
    r = bytearray(rom)
    labels.install(r, V, W, F, assemble, jump)
    arena.install(r, V, W, F, assemble, jump)
    pitch.install_clip(r, assemble, jump)
    runs.install(r, assemble)
    scale.install(r, assemble, jump)
    end = visibility.install(r, assemble, jump)
    distance.install(r, end, assemble, jump)
    near.install(r,assemble,jump)
    charge.install(r,assemble,jump)
    settings.install(r,assemble,jump)
    seams.install(r,assemble,jump)
    struct.pack_into('>H', r, 398, sum(v for v, in struct.iter_unpack('>H',r[512:])) & 65535)
    return bytes(r)


if __name__ == '__main__':
    out = make(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(out)
    print(hashlib.sha256(out).hexdigest())

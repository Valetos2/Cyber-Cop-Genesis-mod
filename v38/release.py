"""Rebuild v38 from a local v37, 38t13 or standard 38t32. See DEVELOPMENT.md."""
import argparse
import hashlib
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / 'renderlab'
V37 = '678c7b9f619fc4e345876362be1a24da57c1b6887234e90761124b322d78b311'
T13 = '0f1e1536c3dbbffafa0a8edaebe6e811c2afb333cd453d70126e8776d926c64b'
T32 = 'd5cb59ab13e6cc065a86b48fe0d91e985965df2ce8310ad5f0bd9dfc69be018c'
LOGO32 = '08534043e7fb12198b9627973cf6b80e00b80727be337a092491b88589a4222a'
STABLE = ('a3ee7e1bc7e8c56ab7f31a357e67fc09cecba59ebf5cb67e9b69301db1393016', '2751166bb3cba341189d7702e2ff8d9e09d107937f62eaea5be8a39afa721d55')


def digest(b):
    return hashlib.sha256(b).hexdigest()


def checkpoint(source, tmp):
    def run(script, *args):
        subprocess.run([sys.executable, script, *args], check=True)

    src = source.read_bytes()
    if digest(src) == V37:
        original = source
        source = tmp / '13'
        run(ROOT / 'v38/build.py', original, source)
        src = source.read_bytes()
    if digest(src) == T13:
        run(LAB / 'build_lab.py', source, tmp / 'lab07')
        run(LAB / 'build_09.py', tmp / 'lab07', 'both', tmp / 'lab09')
        run(LAB / 'build_10.py', tmp / 'lab09', tmp / 'lab10', 'max')
        run(LAB / 'build_14.py', source, tmp / 'lab10', tmp / '14')
        for n in range(15, 33):
            run(LAB / f'build_{n}.py', tmp / str(n-1), tmp / str(n))
        src = (tmp / '32').read_bytes()
    if digest(src) != T32:
        raise ValueError('Expected v37, 38t13 or standard 38t32. Check the input SHA-256.')
    return src


def checksum(r):
    total = sum(v for v, in struct.iter_unpack('>H', r[512:])) & 65535
    struct.pack_into('>H', r, 398, total)


def release(src, logo=False):
    if digest(src) != T32:
        raise ValueError('Unverified 38t32')
    r = bytearray(src)
    if logo:
        r[0x6bc:0x6c2] = bytes.fromhex('4ef9003bca00')
        checksum(r)
        if digest(r) != LOGO32:
            raise ValueError('Logo variant mismatch')
    # Preserve the five-cell field and align the version as on v37.
    for p in (0x120, 0x150):
        r[p:p+48] = b'Cyber-Cop_v38'.ljust(48)
    for p in (0xf9f85, 0x228211):
        assert r[p:p+3] == b'v37'
        r[p:p+3] = b'v38'
    assert r[0x1f98ce:0x1f98d3] == b'38t32'
    r[0x1f98ce:0x1f98d3] = b'  v38'
    checksum(r)
    if digest(r) != STABLE[int(logo)]:
        raise ValueError('Release mismatch: ' + digest(r))
    return bytes(r)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--logo', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Validation requires Python without -O')
    if args.output.exists():
        parser.error('Choose a new output file')
    with tempfile.TemporaryDirectory() as td:
        data = release(checkpoint(args.source, Path(td)), args.logo)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open('xb') as f:
        f.write(data)
    print(args.output, data[398:400].hex().upper(), digest(data))


if __name__ == '__main__':
    main()

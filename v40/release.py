"""Promote a verified local Genesis 40t09 or 32X 09 image to v40."""
import argparse
import hashlib
from pathlib import Path
import struct

# Input SHA-256 -> test suffix, final cartridge name, output SHA-256.
BUILDS = {
    '9bf6cd18c26abf09bab0af1463e8154937eac2406890e4e026f5cdae3a1308a5': (
        b'', b'Cyber-Cop_v40',
        '5621197b244363937ab5d75fe948b4cfac93494058f1f751295c892408f2c210'),
    '2c4e5d2ba4105c269d247e4490d7eea9abec8611ac54efc3acd09db502b6020e': (
        b' 32X 09', b'Cyber-Cop_v40_32X',
        '35907550f1a7a78e947d841de83a2bbfcac87136d825dcef32245893a8cf54e0'),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def release(source):
    build = BUILDS.get(digest(source))
    if build is None:
        raise ValueError('Expected Genesis 40t09 or 32X 09. See RELEASE_NOTES_v40.md.')
    suffix, title, expected = build
    rom = bytearray(source)

    def replace(offset, before, after):
        if len(before) != len(after) or rom[offset:offset+len(before)] != before:
            raise ValueError(f'Unexpected field at {offset:#x}')
        rom[offset:offset+len(before)] = after

    for offset in (0x120, 0x150):
        replace(offset, (b'Cyber-Cop 40t09' + suffix).ljust(48), title.ljust(48))
    # Keep both inherited labels and the five-cell menu field aligned as in v38.
    for offset in (0xf9f85, 0x228211):
        replace(offset, b'v38', b'v40')
    replace(0x1f98ce, b'40t09', b'  v40')
    total = sum(v for v, in struct.iter_unpack('>H', memoryview(rom)[512:]))
    struct.pack_into('>H', rom, 0x18e, total & 0xffff)
    if digest(rom) != expected:
        raise ValueError('Unexpected v40 output hash')
    return bytes(rom)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        data = release(args.source.read_bytes())
        args.output.parent.mkdir(exist_ok=True, parents=True)
        with args.output.open('xb') as f:
            f.write(data)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(args.output, data[398:400].hex().upper(), digest(data))


if __name__ == '__main__':
    main()

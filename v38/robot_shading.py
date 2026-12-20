"""38t13. Static Mission biped shading; no runtime palette or scaler changes."""
import hashlib
import os
from pathlib import Path
import struct

import numpy as np
from psi_graphics import decode_planar


def attack_sheet():
    # Mission $62D0 + 24*4. Verify only the required resource.
    with Path(os.environ.get('CYBER_MISSION_ADF', 'mission.adf')).open('rb') as f:
        f.seek(0x37f * 512)
        data = f.read(0x2c * 512)
    if hashlib.sha256(data).hexdigest() != '4709971345cb40c82dee4f6f1be2e0308e6067a078f618e7764ed0ed642dae61':
        raise ValueError('Expected Amiga Mission Disk ADF (resource 24)')
    return decode_planar(data)


def install(rom):
    table, = struct.unpack_from('>I', rom, 0xe826)
    offsets = struct.unpack_from('>30I', rom, table + 253 * 4)
    sheet = attack_sheet()
    y, x = np.indices((98, 64))
    # Keep the pattern anchored to the sprite across poses and scaling.
    phase = (x + 2*y) % 4
    dot = phase == 0
    for i, offset in enumerate(offsets):
        pairs = np.frombuffer(rom, np.uint8, 3200, 0x8eef0 + offset).reshape(32, 100).T
        assert not pairs[98:].any()
        src = np.stack((pairs[:98] >> 4, pairs[:98] & 15), axis=2).reshape(98, 64)
        out = src.copy()
        # The shared wall ramp merges 2/3 and 4/5 or 3/4 and 5/6.
        # Alternate adjacent shades; add sparse highlights to the upper ramp.
        for shade in (3, 5):
            out[(src == shade) & dot] = shade - 1
            out[(src == shade) & (phase == 2)] = shade + 1
        out[(src == 4) & (phase == 1)] = 5
        out[(src == 6) & dot] = 7
        if i in (25, 26):
            # In v37 Amiga 8 (black) and 9 (dark accent) both became 9.
            # Recover the accent from the two original attack poses only.
            left = 64 if i == 25 else 0
            accent = sheet[100:198, left:left+64] == 9
            assert np.all(src[accent] == 9)
            out[accent & ~dot] = 10
        pairs[:98] = (out[:, ::2] << 4) | out[:, 1::2]

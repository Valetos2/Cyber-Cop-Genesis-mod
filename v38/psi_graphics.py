"""Make HUD tiles from a local ILGL (ST) and Genesis HUD. No bundled assets."""
import hashlib
import itertools
from pathlib import Path
import struct
import numpy as np

FIRST = 0x9220 // 32
SOURCE = '54358295bcafa8778b3c26eb84b9e0cd24d5ecad76965936dc52bf4c1746e08c'


def extract(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE:
        raise ValueError('Expected ST resource ILGL.bin')
    return decode_planar(raw)


def decode_planar(raw):
    """Unpack the shared 320×200 four-plane format of ST and Mission sheets."""
    i = 34
    plane = bytearray()
    while len(plane) < 32000:
        n = raw[i]
        i += 1
        if n < 128:
            plane += raw[i:i+n+1]
            i += n+1
        elif n > 128:
            plane += raw[i:i+1]*(257-n)
            i += 1
    bits = np.unpackbits(np.frombuffer(plane, np.uint8)).reshape(200, 4, 320)
    return (bits.transpose(0, 2, 1) @ [1, 2, 4, 8]).astype(np.uint8)


def make(rom, path):
    st = extract(path)
    panel = st[3:136, 256:]
    names = np.frombuffer(rom, '>u2', 18*64, 0x38a9e).reshape(18,64)[:,32:40]
    atlas = np.frombuffer(rom, np.uint8, 0x2b20, 0x35f7e).reshape(-1,8,4)
    base = np.zeros((144,64),np.uint8)
    for (y,x), name in np.ndenumerate(names):
        k = name & 2047
        if not k:
            continue
        chunk = atlas[k-40]
        tile = np.stack((chunk>>4,chunk&15),axis=-1).reshape(8,8)
        base[y*8:y*8+8,x*8:x*8+8] = tile[::-1 if name&4096 else 1, ::-1 if name&2048 else 1]
    separator = base[:,:8].copy()
    # Preserve the frame, align the eye sprites to cells to avoid
    # allocating an extra tile for every combination at the seams.
    # The first six ST columns include a bevel. Keep only the pixels
    # interrupting its gradient; transparent gaps retain the Genesis HUD.
    edge = panel[:127,:10]
    blank = np.array([7,6,5,4,3,2,0,0,0,0], dtype=np.uint8)
    np.copyto(base[2:129,:10], edge, where=(edge!=0) & (edge!=blank))
    base[:135,10:62] = 0
    base[2:129,10:62] = panel[:127,10:62]
    base[78:94,52:62] = panel[76:92,54:64]
    base[108:125,10:62] = panel[106:123,12:64]
    base[136:,8:] = 0
    base[137:142,9:55] = panel[128:133,13:59]
    bank = bytearray()
    cache = {bytes(64):0}

    def index(tile):
        key = tile.tobytes()
        if key not in cache:
            k = len(bank)//32
            n = FIRST+k if k < 111 else 0xd300//32+k-111
            bank.extend(((tile[:,::2]<<4)|tile[:,1::2]).tobytes())
            for mask, a in [(0,tile),(2048,tile[:,::-1]),(4096,tile[::-1]),(6144,tile[::-1,::-1])]:
                cache.setdefault(a.tobytes(),n|mask)
        return cache[key]

    maps = bytearray()
    for dim,t,l,r in itertools.product(range(2), range(3), range(3), range(3)):
        pic = base.copy()
        pic[32:48,16:48] = st[64+t*16:80+t*16,208:240]
        pic[48:64,16:32] = st[l*16:l*16+16,208:224]
        pic[48:64,32:48] = st[r*16:r*16+16,224:240]
        if dim:
            pic[(pic==1) & (np.indices(pic.shape).sum(axis=0)%2==1)] = 0
        for y in range(0,144,8):
            for x in range(0,64,8):
                tile = pic[y:y+8,x:x+8]
                if x == 0 and np.array_equal(tile, separator[y:y+8]):
                    entry = names[y//8,0]
                else:
                    entry = index(tile)
                maps += struct.pack('>H',entry)
    meter = []
    for i in range(9):
        a = np.zeros((8,8),np.uint8)
        a[:,:i] = 6
        meter.append(index(a))
    assert 111*32 < len(bank) <= 151*32
    widths = b''.join(struct.pack('>4H', *(meter[max(0,min(8,w-j))] for j in (0,8,16,24)))
                      for w in range(33))
    return bank, maps, widths

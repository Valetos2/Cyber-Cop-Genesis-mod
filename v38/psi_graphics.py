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
    names = np.frombuffer(rom, '>u2', 18*64, 0x38a9e).reshape(18,64)[:,33:40]
    atlas = np.frombuffer(rom, np.uint8, 0x2b20, 0x35f7e).reshape(-1,8,4)
    base = np.zeros((144,56),np.uint8)
    for (y,x), name in np.ndenumerate(names):
        k = name & 2047
        if not k:
            continue
        chunk = atlas[k-40]
        tile = np.stack((chunk>>4,chunk&15),axis=-1).reshape(8,8)
        base[y*8:y*8+8,x*8:x*8+8] = tile[::-1 if name&4096 else 1, ::-1 if name&2048 else 1]
    # Preserve the frame, align the eye sprites to cells to avoid
    # allocating an extra tile for every combination at the seams.
    base[:135,2:54] = 0
    base[2:129,2:54] = panel[:127,10:62]
    base[78:94,44:54] = panel[76:92,54:64]
    base[108:125,2:54] = panel[106:123,12:64]
    base[136:] = 0
    base[137:142,1:47] = panel[128:133,13:59]
    bank = bytearray()
    cache = {bytes(64):0}

    def index(tile):
        key = tile.tobytes()
        if key not in cache:
            k = len(bank)//32
            n = FIRST+k if k < 111 else 0xd400//32+k-111
            bank.extend(((tile[:,::2]<<4)|tile[:,1::2]).tobytes())
            for mask, a in [(0,tile),(2048,tile[:,::-1]),(4096,tile[::-1]),(6144,tile[::-1,::-1])]:
                cache.setdefault(a.tobytes(),n|mask)
        return cache[key]

    maps = bytearray()
    for dim,t,l,r in itertools.product(range(2), range(3), range(3), range(3)):
        pic = base.copy()
        pic[32:48,8:40] = st[64+t*16:80+t*16,208:240]
        pic[48:64,8:24] = st[l*16:l*16+16,208:224]
        pic[48:64,24:40] = st[r*16:r*16+16,224:240]
        if dim:
            pic[(pic==1) & (np.indices(pic.shape).sum(axis=0)%2==1)] = 0
        for y in range(0,144,8):
            for x in range(0,56,8):
                maps += struct.pack('>H',index(pic[y:y+8,x:x+8]))
    meter = []
    for i in range(9):
        a = np.zeros((8,8),np.uint8)
        a[:,:i] = 6
        meter.append(index(a))
    assert len(bank) <= 143*32
    widths = b''.join(struct.pack('>4H', *(meter[max(0,min(8,w-j))] for j in (0,8,16,24)))
                      for w in range(33))
    return bank, maps, widths

"""Private 32X A/B. Compare an actual 01 and 02 in PicoDrive, never output a test ROM."""
from pathlib import Path
from hashlib import sha256
from random import Random
import ctypes as c
import json
import struct
import subprocess
import sys
import tempfile

import build_pair
import check_pair

OLD = '6e9050fe7b01d79464af9ad821d1fa9e183f5685e554d82c23d87661b976e60f'
GS1 = '6bc234187bfde47e914940ac32cf5d94cf2fbce963f458b17eab2b7dc521de7f'
RAM = 'a0144c152b09a7ca3d05a57abc323b64f4fc2e29bed173c2cabb497f5409b6db'

# Run the actual MD calls in both cartridges. No game tick, V-INT, sound,
# IRQ-driven transfer or extrapolated SH-2 cycles in this fixed-scene test.
# The separate check_pair test runs unmodified game loops with all IRQs on.
LAB = """
    move.w #0x2700,sr
    movea.l #0xfffffe00,sp
done:
    move.w #0x7744,0xfffffef0
wait:
    cmpi.w #1,0xfffffef0
    bne.s wait
again:
    tst.w 0xfffffef4
    beq.s projected
    jsr 0x3b46
    jsr 0x3b7c
    jsr 0xb428
projected:
    jsr 0x2126
    tst.w 0xfffffef4
    beq.s finish
    jsr 0x4584
    jsr 0xcf72
finish:
    subq.w #1,0xfffffef2
    bne.s again
    bra.s done
"""


def swap(data):
    out = bytearray(len(data))
    out[::2], out[1::2] = data[1::2], data[::2]
    return bytes(out)


def word(data, p):
    return struct.unpack_from('>H', data, p)[0]


def put(data, p, w):
    struct.pack_into('>H', data, p, w & 65535)


def queue_ram(seed, n, rng):
    data = bytearray(seed)
    struct.pack_into('>I', data, 0x4fd4, 0xffff4fd8+4*n)
    for i in range(n):
        p = 0x5728+44*i
        struct.pack_into('>I', data, 0x4fd8+4*i, 0xffff0000+p)
        z = rng.choice([0, 0x8000, 0x7fff, 0xfffe, 100, 100, 1024, 1025, rng.randrange(65536)])
        a = rng.randrange(192)
        b = rng.choice([a, a+1, 192, rng.randrange(192)])
        struct.pack_into('>HHI', data, p, z, rng.choice([1, 1, 8, 24]), 0x123456)
        data[p+42:p+44] = bytes([a,b])
    return data


def observations(data):
    end = word(data, 0x4fd6)
    assert 0x4fd8 <= end <= 0x5728 and not (end-0x4fd8)%4
    order = data[0x4fd8:end]
    refs = [p for p, in struct.iter_unpack('>I', order)]
    assert all(0xffff0000 <= p < 0xfffffff8 and p%2 == 0 for p in refs)
    dispatch = b''.join(data[p%65536+4:p%65536+8] for p in refs)
    return dict(count=len(refs), order=sha256(order).hexdigest(),
                depth=sha256(data[0x40ce:0x418e]).hexdigest(),
                dispatch=sha256(dispatch).hexdigest(),
                pixels=sha256(data[0x8934:0xb934]).hexdigest(),
                targets=sha256(data[0x23b2:0x2454]).hexdigest())


def cases(seed, md):
    yield 'storage', seed, 48, 1
    for i in range(8):
        d = bytearray(seed)
        for p in (0x260c,0x443a):
            put(d, p, word(d,p) + 128*i)
        yield 'yaw'+str(i), d, 12, 1
    rng = Random(32)
    for i,n in enumerate([1, 13, 14, 15, 64, 144, 145]+[rng.randint(14,144) for _ in range(32)]):
        yield 'tie'+str(i), queue_ram(seed,n,rng), 1, 0


def run(image, pico, seed, md, report):
    cart = bytearray(image.read_bytes())
    lab = build_pair.assemble(LAB)
    assert cart[0x3f4000:0x3f4000+len(lab)] == bytes.fromhex('511f')*(len(lab)//2)
    cart[0x2106:0x210c] = build_pair.jmp(0x3f4000)
    cart[0x3f4000:0x3f4000+len(lab)] = lab
    cart[0x213c:0x213e] = bytes.fromhex('4e75')
    put(cart, 0x18e, build_pair.checksum(cart))
    output = {}

    def lab_run(frames, wr, word_at, base, comm):
        frames(9,0)
        frames(105)
        frames(9,0)
        frames(200)
        assert word_at(0xfef0) == 0x7744
        comm()
        last = comm.jobs
        for label, src, repeat, draw in cases(seed, md):
            data = bytearray(src)
            put(data, 0x2240, 0)
            struct.pack_into('>3H', data, 0xfef0, 1, repeat, draw)
            c.memmove(base, swap(data), 65536)
            for ticks in range(1, repeat*40+10):
                frames(1)
                if word_at(0xfef0) == 0x7744:
                    break
            else:
                raise RuntimeError('No result at '+label)
            got = observations(swap(c.string_at(base, 65536)))
            comm()
            output[label] = [got, ticks, (comm.jobs-last)&65535, repeat]
            last = comm.jobs
        report.write_text(json.dumps(output))

    lab_path = report.with_suffix('.32x')
    lab_path.write_bytes(cart)
    check_pair.emulate(lab_path, pico, 'US', 0, lab_run)


def compare(md, first, second, pico, source):
    assert sha256(md.read_bytes()).hexdigest() == build_pair.MD_SHA
    assert sha256(first.read_bytes()).hexdigest() == OLD
    raw = source.read_bytes()
    if sha256(raw).hexdigest() == GS1:
        raw = raw[9336:9336+65536]
    assert sha256(raw).hexdigest() == RAM
    print('PicoDrive', sha256(pico.read_bytes()).hexdigest())
    print('Candidate', sha256(second.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory() as work:
        def collect(image, label):
            out = Path(work)/(label+'.json')
            cmd = [sys.executable, Path(__file__).resolve(), '--worker', image.resolve(),
                   pico.resolve(), source.resolve(), md.resolve(), out]
            subprocess.run(cmd, check=True, cwd=work)
            return json.loads(out.read_text())
        a, b = collect(first,'old'), collect(second,'new')
    assert a.keys() == b.keys()
    for label, (old, t0, j0, n) in a.items():
        new, t1, j1, m = b[label]
        assert old == new, (label, old['count'], [k for k in old if old[k]!=new[k]])
        assert n == m and j0 == 0
        if n>1:
            print(label, old['count'], 'records', n, 'repeats', t0, '->', t1,
                  'VBlanks', 'SH-2 jobs', j1, flush=True)
        if label.startswith('tie'):
            assert j1 == int(14 <= old['count'] <= 144), (label, old['count'], j1)
    assert b['storage'][2] == b['storage'][3]
    print('PASS', len(a), 'cases')


if __name__ == '__main__':
    if len(sys.argv) == 7 and sys.argv[1] == '--worker':
        image, pico, source, md, out = map(Path, sys.argv[2:])
        seed = source.read_bytes()
        run(image, pico, seed if len(seed)==65536 else seed[9336:9336+65536], md, out)
    elif len(sys.argv) == 6:
        compare(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('bench_queue.py MD.bin 01.32x 02.32x picodrive_libretro.so 38t29.gs1')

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
    yield from maps(seed, md)
    rng = Random(32)
    for i,n in enumerate([1, 13, 14, 15, 64, 144, 145]+[rng.randint(14,144) for _ in range(32)]):
        yield 'tie'+str(i), queue_ram(seed,n,rng), 1, 0



def maps(seed, md):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'vr'))
    from extract import load_map, DOORS
    rng = Random(3202)
    rom = md.read_bytes()
    for camp in range(2):
        for slot in range(16):
            fresh = load_map(rom, camp, slot)
            d = bytearray(seed)
            for a,b in [(0x305a,0x305a+4000), (0x4468,0x4f7e), (0x1ba0,0x1c20)]:
                d[a:b] = fresh[a:b]
            for p,v in [(0x800,camp),(0x2606,slot),(0x23b0,-1),(0x23b2,0)]:
                put(d,p,v)
            d[0x2f50:0x2f84] = bytes([255])*52
            grid = d[0x305a:0x305a+4000]
            options = [i for i,v in enumerate(grid) if v==0 and 1<i%80<78 and 1<i//80<48]
            doors = [i for i,v in enumerate(grid) if v in DOORS]
            for i in range(12):
                if i < 4 and doors:
                    p = doors[(i//2)%len(doors)]
                    facing_z = grid[p] in (0x84,0xa2)
                    sign = 1 if i%2 else -1
                    x = (p%80)*256 + 128 + sign*(90 if facing_z else -353)
                    z = (49-p//80)*256 + 128 + sign*(-353 if facing_z else -90)
                    yaw = (2 if facing_z else 258) + (512 if sign<0 else 0)
                else:
                    p = rng.choice(options)
                    x, z = (p%80)*256+128, (49-p//80)*256+128
                    yaw = rng.randrange(512)*2
                pitch = 0 if i<4 else rng.randrange(-65,66)
                for a,v in [(0x260c,yaw),(0x443a,yaw),(0x2622,x),(0x441a,x),
                            (0x2626,z),(0x441e,z),(0x1a8,pitch),(0x1c0,pitch+70),
                            (0xf00,i%4),(0xf0c,(16+4*(i%5))*256)]:
                    put(d,a,v)
                yield f'map-{camp}-{slot}-{i}', d, 1, 1


def live(image, pico, seed, report, region):
    # Stage a normal game in Storage at the saved agent position. Load the
    # floor with the actual 39t03 initializer. Never import another build's
    # CPU state, IRQ handlers, game stack or pointers into the live game.
    cart = bytearray(image.read_bytes())
    # The save looks behind the agent. Pin the test actor to the camera
    # direction. Invincibility avoids death, enemy AI and DMA keep running.
    pose = ''.join(f'    move.w #{word(seed,q)},0xffff{p:04x}\n'
                   for p,q in ((0x441a,0x441a),(0x441e,0x441e),(0x443a,0x260c),
                               (0xf0c,0xf0c),(0xf12,0xf12)))
    code = build_pair.assemble("""
    cmpi.w #7,0xffff2606
    beq.w resume
    move.w #7,0xffff2606
    jsr 0x4832
    st 0xffff0106
resume:
""" + pose + """
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""")
    cart[0x2106:0x210c] = build_pair.jmp(0x3f4000)
    cart[0x3f4000:0x3f4000+len(code)] = code
    put(cart,0x18e,build_pair.checksum(cart))
    def live_run(frames,wr,rd,base,comm):
        frames(9,0)
        frames(105)
        frames(9,0)
        frames(200)
        def status():
            comm()
            assert rd(0x2606)==7 and rd(0x26ba)==0x2106
            return rd(0xf04), comm.jobs, (rd(0x441a),rd(0x441e),rd(0x443a))
        a = status()
        frames(1800 if region == "US" else 1500)
        b = status()
        print('Live Storage', image.name, a, b, flush=True)
        assert a[2] == b[2] and b[0] > a[0]
        report.write_text(json.dumps([b[0]-a[0],(b[1]-a[1])&65535,a[2]]))
    lab_path = report.with_suffix('.32x')
    lab_path.write_bytes(cart)
    check_pair.emulate(lab_path, pico, region, 0, live_run)


def check_memos(data):
    depth = struct.unpack_from('>192b',data,0x40ce)
    total = 0
    for i in range(16):
        z,x,w,n = data[0xc00+4*i:0xc04+4*i]
        if w:
            assert x+w < 192 and i == x%16 and z <= 126
            assert n == sum(d>z for d in depth[x:x+w+1]), (z,x,w,n)
            total += 1
    return total


def sprite_tests(first, second):
    # Drive both actual 68000 routines with the same register values. A stale
    # tag has a deliberately incorrect answer, so accepting it fails the test.
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
    from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_SR,
                                    UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A4,
                                    UC_M68K_REG_A7, UC_M68K_REG_D0, UC_M68K_REG_D1,
                                    UC_M68K_REG_D2)
    def create(path):
        u = Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        u.mem_map(0,0x400000)
        u.mem_map(0xffff0000,65536)
        u.mem_write(0,path.read_bytes())
        u.reg_write(UC_M68K_REG_SR,0x2700)
        return u
    old, new = create(first), create(second)
    rng = Random(3203)
    scans = []
    new.hook_add(UC_HOOK_CODE,lambda *_:scans.append(True),begin=0xe9ca,end=0xe9ca)
    for i in range(1024):
        x = rng.randrange(191)
        w = rng.randint(1,191-x)
        if i%8 == 7:
            w = 192-x
        raw = rng.choice([128,1023,8127,8128,65535,rng.randrange(32768)])
        z = min(126,raw>>6)
        depth = rng.randbytes(193) if i%3==0 else bytes([z+(i%3==1)])*193
        passed = sum(d>z for d in struct.unpack('>193b',depth)[x:x+w+1])
        slot = bytearray([z,x,w,passed])
        if i%8 >= 4:
            slot[(i%8-4)%3] ^= 1
            slot[3] = 0 if passed else 1
        scans.clear()
        def execute(u):
            u.mem_write(0xffff0c00+4*(x%16),bytes(slot))
            u.mem_write(0xffff40ce,depth)
            for p,v in [(0x40ae,x),(0x40b6,w),(0x4468,raw)]:
                u.mem_write(0xffff0000+p,struct.pack('>H',v))
            u.mem_write(0xfffffe00,struct.pack('>I',0x3f8000))
            for reg,v in [(UC_M68K_REG_A0,0xffff4468),(UC_M68K_REG_A4,0xffff40ae),
                          (UC_M68K_REG_A7,0xfffffe00),(UC_M68K_REG_D0,0x22334455),
                          (UC_M68K_REG_D1,0x11223344),(UC_M68K_REG_D2,0xaabbccdd)]:
                u.reg_write(reg,v)
            u.emu_start(0xe9b0,0x3f8000,count=4000)
            assert u.reg_read(UC_M68K_REG_PC)==0x3f8000
            return [u.reg_read(reg) for reg in (UC_M68K_REG_D0,UC_M68K_REG_D1,
                                                UC_M68K_REG_D2,UC_M68K_REG_A1)]
        assert execute(old) == execute(new), i
        assert bool(scans) == (i%8>=4)
    print('Sprite clipping PASS 512 hits / 512 misses',flush=True)


def run(image, pico, seed, md, report, reject):
    cart = bytearray(image.read_bytes())
    if reject:
        # Force a mismatched request number in an ephemeral test image.
        site = build_pair.assemble('    move.w 2(a4),(a1)+\n')
        p = cart.index(site,0x3f0a00,0x3f0d00)
        put(cart,p+2,10)  # COMM14 = 60. The rejected counter remains zero.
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
        answers = 0
        for label, src, repeat, draw in cases(seed, md):
            if reject and label.startswith('map'):
                break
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
            captured = swap(c.string_at(base, 65536))
            got = observations(captured)
            comm()
            output[label] = [got, ticks, (comm.jobs-last)&65535, repeat]
            if comm.jobs != last:
                answers += check_memos(captured)
            if reject:
                assert captured[0xc00:0xc40] == bytes(64)
            last = comm.jobs
        if not reject and sha256(image.read_bytes()).hexdigest()!=OLD:
            assert answers > 0
            print('Checked sprite intervals', answers, flush=True)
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
    sprite_tests(first, second)
    print('PicoDrive', sha256(pico.read_bytes()).hexdigest())
    print('Candidate', sha256(second.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory() as work:
        def collect(image, label, mode='--worker'):
            out = Path(work)/(label+'.json')
            cmd = [sys.executable, Path(__file__).resolve(), mode, image.resolve(),
                   pico.resolve(), source.resolve(), md.resolve(), out]
            subprocess.run(cmd, check=True, cwd=work)
            return json.loads(out.read_text())
        for mode, ticks in [('--live',1800),('--pal',1500)]:
            u, v = collect(first,'oldlive',mode), collect(second,'newlive',mode)
            assert u[2]==v[2] and abs(v[1]-v[0])<=1 and u[1]==0
            print('Storage',ticks,'VBlanks', u, v, flush=True)
        a, b = collect(first,'old'), collect(second,'new')
        rejected = collect(second,'rejected','--reject')
        assert len(rejected) == 9
        assert all(v[2]==0 and v[0]==a[k][0] for k,v in rejected.items())
        print('Rejected packets PASS',sum(v[3] for v in rejected.values()))
    assert a.keys() == b.keys()
    for label, (old, t0, j0, n) in a.items():
        new, t1, j1, m = b[label]
        assert old == new, (label, old['count'], [k for k in old if old[k]!=new[k]])
        assert n == m and j0 == 0
        if n>1:
            print(label, old['count'], 'records', n, 'repeats', t0, '->', t1,
                  'VBlanks', 'SH-2 jobs', j1, flush=True)
        assert j1 == n*int(14 <= old['count'] <= 144), (label, old['count'], j1)
    print('Map scenes accepted',sum(v[2] for k,v in b.items() if k.startswith('map')))
    assert b['storage'][2] == b['storage'][3]
    print('PASS', len(a), 'cases')


if __name__ == '__main__':
    if len(sys.argv) == 7 and sys.argv[1] in ('--worker','--live','--pal','--reject'):
        image, pico, source, md, out = map(Path, sys.argv[2:])
        seed = source.read_bytes()
        seed = seed if len(seed)==65536 else seed[9336:9336+65536]
        if sys.argv[1] in ('--live','--pal'):
            live(image,pico,seed,out,'US' if sys.argv[1]=='--live' else 'Europe')
        else:
            run(image,pico,seed,md,out,sys.argv[1]=='--reject')
    elif len(sys.argv) == 6:
        compare(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit('bench_queue.py MD.bin 01.32x 02.32x picodrive_libretro.so 38t29.gs1')

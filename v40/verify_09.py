"""40t09 paired PicoDrive captures on both machines. No ROMs in the repository."""
import argparse
import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from build import assemble, checksum, l, ptr, sha, w, word
from build_09 import (FILES, PRESS, BEVEL, BIND, START, LIMIT, SPARE, END, OLD_NAMES,
                      OLD_END, BASE, sleep_key)
from probe import compile_probe, run
from verify import PLAY, MISSION, english, rows, video

def replay(src):
    # Test-only image. PicoDrive's pad-only core cannot report an MD mouse.
    # Replay the fields seen in GX just before the normal HUD hit test.
    # This never writes the button number, any pixel data or a VDP port.
    pc = 0x3eeabc
    code, symbols = assemble("""
.text
.globl entry
entry:
    cmpi.w #0x5a5a,0xfffffa36
    bne.s ordinary
    move.w #1,0xffff01a0
    move.w #90,0xffff01a4
    move.w #165,0xffff01a6
    move.w #1,0xffff01ac
    move.l #0x561c,0xffff01b4
    move.w #1,0xffff0200
ordinary:
    jmp 0x183e3e
""", pc, {})
    assert pc+len(code) <= 0x3eeb00 and src[pc:pc+len(code)] == word(0x511e)*(len(code)//2)
    assert src[0x1f9824:0x1f982a] == word(0x4eb9)+ptr(0x183e3e)
    r = bytearray(src)
    r[0x1f9826:0x1f982a] = ptr(symbols['entry'])
    r[pc:pc+len(code)] = code
    r[0x18e:0x190] = word(checksum(r))
    return r

def lift(mission):
    button, ticks = (12, 860) if mission else (6, 540)
    return ('set 200 0;set 26bc e0;set 26b8 0;set 26ba 8c78;78;set 26ea ff;70;'
            f'set 218e {button:x};set 7dca b1;set 26ea 0;{ticks};ram floor;snap floor;')

def cam(x, z, yaw, pitch, tag, sample):
    # The pad-only port recenters the camera. Hold pitch for each frame.
    a = [(0x441a, int(x*256)), (0x2622, int(x*256)), (0x441e, int(z*256)),
         (0x2626, int(z*256)), (0x260c, yaw), (0x443a, yaw)]
    cmd = ''.join(f'set {p:x} {v:x};' for p, v in a)
    for i in range(1, 45):
        cmd += f'set 1a8 {pitch:x};set 1aa {pitch:x};set 1c0 {pitch+70:x};1;'
        if sample and tag in ('near', 'group', 'again') and i in SAMPLES:
            cmd += f'video {tag}{i};'
    return cmd+f'snap {tag};ram {tag};video {tag};'

SAMPLES = range(19, 44, 3)

VIEWS = [
    (14.5, 46, 0, 95, 'near'), (15, 45.1, 0, 70, 'group'),
    (69.5, 45.5, 128, 95, 'right'), (71.5, 45.5, 896, 95, 'left'),
    (70.5, 47.8, 512, 96, 'back'), (14.5, 46, 0, 95, 'again')]
MISSION_VIEWS = [(58.5, 6.5, 0, 95, 'blue')]
PRESS_SCRIPT = ('video idle;set fa36 5a5a;24;snap down;video down;ram down;'
                'set fa36 0;set 1ac 0;set 1a0 0;set 200 0;50;snap up;video up;ram up;'
                'set 26ba 6fb2;90;snap pause;ram pause;10 8;110;snap wake;ram wake;')
ITEMS = ('set 2a2e 7f;set 272c 3;set 272e 3;' +
         ''.join(f'set 21ba {i:x};set 138 ff00;21;video item{i};' for i in range(35)) +
         '140;video clear;')

def cases():
    for machine, ru, kind in itertools.product(range(2), range(2), ('boxes', 'mission', 'key')):
        for pal in (range(2) if kind != 'mission' else (0,)):
            key = '_'.join(('32x' if machine else 'md', 'ru' if ru else 'en',
                            'pal' if pal else 'us', kind))
            if kind == 'key' or (not machine and kind == 'boxes'):
                key += '_held'
            yield key, machine, ru, 'Europe' if pal else 'US', kind

def script(kind, ru, machine):
    mission = kind == 'mission'
    s = MISSION if mission else PLAY
    if kind == 'key':
        s += PRESS_SCRIPT
    else:
        s += lift(mission)
        s += ''.join(cam(*v, sample=not machine) for v in (MISSION_VIEWS if mission else VIEWS))
        if not mission:
            s += ITEMS
    return s if ru else english(s)

def jobs(root, out):
    for key, machine, ru, region, kind in cases():
        old, _, new = FILES[machine]
        for cart, suffix in [(root/old, '_base'), (out/new, '')]:
            path = cart
            if kind == 'key':
                path = out/('mouse_'+cart.name)
            yield key+suffix, path, script(kind, ru, machine), region

def tag(cart, cmd, region):
    return sha(cart.read_bytes())+' '+sha((cmd+region).encode())

def collect(root, out, workers):
    compile_probe(out)
    for old, digest, new in FILES:
        assert sha((root/old).read_bytes()) == digest
        for path in [root/old, out/new]:
            diag = out/('mouse_'+path.name)
            diag.write_bytes(replay(path.read_bytes()))

    def job(args):
        key, cart, cmd, region = args
        stamp = out/key/'complete'
        if not stamp.exists():
            run(out, cart, key, cmd, region)
            stamp.write_text(tag(cart, cmd, region))
        assert stamp.read_text() == tag(cart, cmd, region)
        print(key, flush=True)
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(job, jobs(root, out)))

def raw(d, stem):
    return np.frombuffer(video(d, stem), dtype='<u2').reshape(224, 320)

def depressed(src, key):
    # Model the original 33 pair exchanges independently, in pixel space.
    dots = list(key.hex())
    for i in range(BEVEL, BEVEL+33*8, 8):
        a = 2*w(src, i)+(w(src, i+4) & 1)
        b = 2*w(src, i+2)+(w(src, i+6) & 1)
        dots[a], dots[b] = dots[b], dots[a]
    return bytes.fromhex(''.join(dots))

def rgb(key):
    palette = np.array([0, 0, 8744, 17196, 25681, 36181])
    tiles = palette[[int(c, 16) for c in key.hex()]].reshape(2, 3, 8, 8)
    return tiles.transpose(0, 2, 1, 3).reshape(16, 24)

def check_key(d, src, ru, fixed):
    native, local = sleep_key(src)[:2]
    base = local if ru else native
    down = depressed(src, base if fixed else native)
    assert (d/'down.ram').read_bytes()[0x300:0x3c0] == down
    for name, key in [('idle', base), ('down', down), ('up', base)]:
        assert np.array_equal(raw(d, name)[152:168, 72:96], rgb(key)), (d, name)
    assert video(d, 'idle') == video(d, 'up')
    assert w((d/'pause.ram').read_bytes(), 0x26ba) == 0x7070
    assert w((d/'wake.ram').read_bytes(), 0x26ba) == 0x2106

def check_rom(src, cart, info):
    assert checksum(cart) == w(cart, 398) == int(info['checksum'], 16)
    assert len(cart) == len(src) == 0x400000
    assert sha(cart) == info['sha256']
    # Unroll all eight poses. For the other five the original catalog is
    # still used. New pixels have to be either the old paint or the boards.
    seen = set()
    for f in range(125, 133):
        tab = l(src, 0x34adc+f*4)
        dst = OLD_NAMES+tab-BASE if 128 <= f <= 130 else tab
        for j in range(0, 64, 4):
            a, b = l(src, tab+j), l(cart, dst+j)
            old, new = src[a:a+30], cart[b:b+30]
            assert len(new) == 30
            if old == new:
                continue
            assert 128 <= f <= 130 and new[27:] == bytes(3)
            for x, y in zip(old.hex(), new.hex()):
                if x != y:
                    assert '8' in (x, y) and {x, y} <= set('89a')
            seen.add(f)
    assert seen == {128, 129, 130}
    restore = bytearray(cart)
    for a, n in [(0x120, 96), (398, 2), (0x1f98ce, 5), (PRESS, 6), (BIND, 10),
                 (0x3ef28c, 6), (OLD_NAMES, OLD_END-OLD_NAMES), (SPARE, END-SPARE),
                 (START, LIMIT-START)]:
        restore[a:a+n] = src[a:a+n]
    assert restore == src

def check(root, out):
    report = dict(platforms={}, cases={}, runs=0, frames=0, items=0, views=0)
    for before, digest, name in FILES:
        src, cart = (root/before).read_bytes(), (out/name).read_bytes()
        meta = json.loads((out/name).with_suffix('.json').read_bytes())
        assert digest == sha(src) == meta['base']
        check_rom(src, cart, meta)
        for file, data in [(before, src), (name, cart)]:
            assert (out/('mouse_'+file)).read_bytes() == replay(data)
        report['platforms'][name] = meta
    for key, path, cmd, region in jobs(root, out):
        d = out/key
        assert (d/'complete').read_text() == tag(path, cmd, region)
        assert (d/'input.txt').read_text() == cmd.replace(';', '\n')
        report['runs'] += 1
        report['frames'] += len(rows(d))
    for key, machine, ru, region, kind in cases():
        a, b = out/(key+'_base'), out/key
        src = (root/FILES[machine][0]).read_bytes()
        changed = {}
        if kind == 'key':
            check_key(a, src, ru, False)
            check_key(b, src, ru, True)
            assert video(a, 'idle') == video(b, 'idle')
            moved = int(np.count_nonzero(raw(a, 'down') != raw(b, 'down')))
            assert moved == 41*ru
            assert np.count_nonzero(raw(b, 'down') != raw(b, 'up')) == 64
            changed['letter_pixels'] = moved
        else:
            mission = kind == 'mission'
            for folder in (a, b):
                ram = (folder/'floor.ram').read_bytes()
                assert w(ram, 0x2606) == (8 if mission else 3)
                assert w(ram, 0x800) == mission and bool(w(ram, 0x8a0)) == ru
                if mission:
                    assert l(ram, 0x2856) == 0xeca0888 and w(ram, 0x2860) == 0x660
            for *_, frame in (MISSION_VIEWS if mission else VIEWS):
                # The MD pad recenters pitch within a tick. Use fixed,
                # matching VBlanks on the two carts for each shot.
                snap = frame
                if not machine and not mission:
                    snap += {'near':'34', 'group':'22',
                             'again':'19' if region == 'US' else '28'}.get(frame, '')
                d, e = raw(a, snap), raw(b, snap)
                mask = d != e
                n = int(np.count_nonzero(mask))
                if ru and frame != 'back':
                    assert n > 0 and n == np.count_nonzero(mask[8:136, 64:256]), (key, snap)
                    assert np.all((d[mask] == 0xe900) ^ (e[mask] == 0xe900)), (key, snap)
                    assert set(np.minimum(d, e)[mask]) <= {0, 0x032c if mission else 0x8908}
                else:
                    assert n == 0, (key, snap, n)
                changed[snap] = n
                report['views'] += 1
            if not mission:
                names = set()
                for i in range(35):
                    old, new = [raw(d, f'item{i}')[136:] for d in (a, b)]
                    assert np.array_equal(old, new)
                    names.add(new[:16].tobytes())
                    report['items'] += 1
                assert len(names) == 35 and np.array_equal(raw(a, 'clear')[136:], raw(b, 'clear')[136:])
        report['cases'][key] = changed
    return report

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg = argparse.ArgumentParser()
    arg.add_argument('workspace', type=Path)
    arg.add_argument('out', type=Path)
    arg.add_argument('--check-only', action='store_true')
    arg.add_argument('--workers', type=int, default=4)
    args = arg.parse_args()
    if not args.check_only:
        collect(args.workspace, args.out, args.workers)
    result = check(args.workspace, args.out)
    path = args.out/'checks09.json'
    if args.check_only and path.exists():
        assert json.loads(path.read_bytes()) == result
    else:
        path.write_text(json.dumps(result, indent=2))
    print('PASS', {k:v for k, v in result.items() if isinstance(v, int)})

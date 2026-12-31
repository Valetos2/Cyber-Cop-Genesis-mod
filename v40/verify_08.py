"""PicoDrive regression checks for the 40t08 credits, both regions and languages."""
import argparse
import itertools
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from build import checksum, l, sha, w
from build_08 import FILES, HOOK, TEXT, START, ASSIST, FONT, ROW_HOOK
from probe_03 import compile03, run
from verify import PLAY, MISSION, ESCAPE, RU, english, rows, video

# Stay through the entire roll in Original. Skip after the signature in Mission.
SNAPS = (1030, *([235] * 10))
STORY = RU + '3050;video mid;2350;video last;1200;video tail;500;video menu2;'

def script(ru, mission):
    prefix = MISSION if mission else PLAY
    sequence = prefix + ESCAPE.split('1130;')[0] + 'video win;'
    for i, count in enumerate(SNAPS):
        sequence += f'{count};snap roll{i};video roll{i};'
        if mission and i == 7:
            break
    sequence += '30 1;160;' if mission else '330;'
    sequence += 'snap return;video return;685;9 8;125;video menu2;'
    sequence += '9 32;25;' * 3 + '9 1;110;snap options;video options;'
    sequence += '9 32;25;' * 3 + '9 128;25;video dither;'
    return sequence if ru else english(sequence)

def cases(root, out):
    for platform, ru, pal, mission in itertools.product(range(2), repeat=4):
        key = '_'.join(('32x' if platform else 'md', 'ru' if ru else 'en',
                        'pal' if pal else 'us', 'mission' if mission else 'original'))
        source, _, name = FILES[platform]
        yield key, ru, pal, mission, root/source, out/name

def jobs(root, out):
    for key, ru, pal, mission, old, new in cases(root, out):
        for path, suffix in [(old, '_base'), (new, '')]:
            region = 'Europe' if pal else 'US'
            yield key+suffix, path, script(ru, mission), region
            if not mission:
                yield key+'_story'+suffix, path, STORY if ru else english(STORY), region

def collect(root, out, workers):
    compile03(out)
    def job(args):
        key, cart, cmd, region = args
        stamp = out/key/'complete'
        tag = sha(cart.read_bytes()) + ' ' + sha((cmd+region).encode())
        if not stamp.exists():
            run(out, cart, key, cmd, region)
            stamp.write_text(tag)
        assert stamp.read_text() == tag
        print(key, flush=True)
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(job, jobs(root, out)))

def expected(rom, ru):
    """Independent pixel expectation using native ROM glyphs and localized strings."""
    localized = {}
    if ru:
        p = 0x244fc0  # 40t01 dictionary
        while l(rom, p):
            key, addr = l(rom, p), l(rom, p+8)
            if TEXT <= key < TEXT + 40*33:
                assert w(rom, p+4) == 39 and w(rom, p+6) == 0
                localized[key] = rom[addr:addr+40]
            p += 12
        assert len(localized) == 10
    tiles = {}
    for value in range(1, 37):
        pos = FONT + 32*value
        raw = np.frombuffer(rom[pos:pos+32], dtype=np.uint8)
        tile = np.column_stack((raw >> 4, raw & 15)).reshape(8, 8)
        tiles[value+96 if value <= 26 else value+21] = np.roll(tile, ru, axis=0)
    tiles[32] = np.zeros((8, 8), dtype=np.uint8)
    tiles[45] = tiles[32].copy()
    tiles[45][3+ru, 2:6] = 15
    for i in range(48):
        start = 0x4784c + 32*i
        raw = np.frombuffer(rom[start:start+32], dtype=np.uint8)
        tiles[128+i] = np.column_stack((raw >> 4, raw & 15)).reshape(8, 8)
    lines = []
    for pos in range(TEXT, TEXT + 33*40, 40):
        line = localized.get(pos, rom[pos:pos+40])
        if pos == ASSIST:
            line = b'                  with openai gpt-6     '
        lines.append(np.hstack([tiles[c] for c in line]))
    ink = np.zeros(16, dtype='<u2')
    ink[13], ink[15] = 25388, 61309  # PicoDrive RGB565 shadow and ink
    return ink[np.vstack(lines)]

def match(folder, index, reference):
    img = np.frombuffer(video(folder, 'roll'+str(index)), dtype='<u2').reshape(224, 320)
    # The scroll advances one pixel every seven frames. DMA setup and the
    # frame on which the exit is reached can vary by region and campaign.
    guess = 182 - round(index * 235 / 7)
    for y in range(guess-3, guess+4):
        top, bottom = max(0, y), min(224, y+len(reference))
        if (not img[:top].any() and not img[bottom:].any()
                and np.array_equal(img[top:bottom], reference[top-y:bottom-y])):
            return y
    raise AssertionError((folder.name, index, guess))

def raw(d, stem):
    return np.frombuffer(video(d, stem), dtype='<u2').reshape(224, 320)

def compare_menu(folder, base):
    # Only the last digit of the build number changes.
    diff = raw(folder, 'menu2') != raw(base, 'menu2')
    assert diff.any() and diff.sum() == diff[216:,312:].sum(), folder

def edge(data):
    back = next(i for i, t in enumerate(data) if i > 2800 and t['intro'] == 65280)
    # $EF7D ceases to be white during the transition to the memorial.
    # Check up to the start of that fade, including when the title area is blank.
    span = range(2350, back-68)
    assert len(span) > 1900 and any(data[i]['top'] for i in span)
    errors = sum(data[i]['top'] != data[i-7]['second'] or
                 data[i]['top'] != data[i-14]['bright'] for i in span)
    return back+1, errors, len(span)

def check(root, out):
    report = dict(platforms={}, cases={}, stories={}, frames=0, captures=0, edge_frames=0)
    for name, cart, cmd, region in jobs(root, out):
        d = out/name
        assert (d/'complete').read_text() == sha(cart.read_bytes())+' '+sha((cmd+region).encode())
        assert (d/'input.txt').read_text() == cmd.replace(';', '\n')
    for before, digest, name in FILES:
        base, cart = (root/before).read_bytes(), (out/name).read_bytes()
        meta = json.loads((out/name).with_suffix('.json').read_bytes())
        assert digest == sha(base) == meta['base'] and sha(cart) == meta['sha256']
        assert checksum(cart) == w(cart, 398) == int(meta['checksum'], 16)
        assert len(base) == len(cart) == 0x400000
        # Include every asset, the two font banks and the 32X audio regions.
        unchanged = bytearray(cart)
        for start, n in [(0x120,96),(398,2),(HOOK+2,4),(ROW_HOOK+2,4),
                         (ASSIST,40),(0x1f98ce,5),(START,meta['code_size'])]:
            unchanged[start:start+n] = base[start:start+n]
        assert unchanged == base
        report['platforms'][name] = meta
    for key, ru, _, mission, src, _ in cases(root, out):
        a, b = out/(key+'_base'), out/key
        data, previous = rows(b), rows(a)
        assert len(data) == len(previous)
        assert data[-1]['lang'] == 8*ru and data[-1]['camp'] == mission
        assert data[-1]['intro'] == 255 and not any(t['active'] for t in data[300:])
        for stem in ('select','memorial','win','return','options','dither'):
            assert video(a,stem) == video(b,stem), (key,stem)
        assert video(b,'memorial') == video(b,'return')
        compare_menu(b, a)
        ref = expected(src.read_bytes(), ru)
        positions = [match(b,i,ref) for i in range(8 if mission else 11)]
        assert all(x-y in (33,34) for x,y in zip(positions, positions[1:]))
        if ru:
            for folder, wanted in ((a, [17,5]), (b, [0,0])):
                pic = raw(folder, 'roll5') != 0
                y = np.flatnonzero(pic.any(axis=1))[0]
                contacts = [int((pic[z] & pic[z+1]).sum()) for z in (y+102,y+126)]
                assert contacts == wanted, (key, contacts)
        back, bad, count = edge(data)
        prior, old_bad, _ = edge(previous)
        assert bad == 0 and prior == back, (key, bad, prior, back)
        report['frames'] += len(data) + len(previous)
        report['edge_frames'] += count
        report['captures'] += len(positions)
        report['cases'][key] = dict(positions=positions, first_memorial_frame=back,
            old_edge_mismatches=old_bad, edge_mismatches=bad, edge_frames=count)
        if mission:
            continue
        d, old = out/(key+'_story'), out/(key+'_story_base')
        for stem in ('mid','last','tail'):
            assert video(d,stem) == video(old,stem)
        compare_menu(d, old)
        seq = rows(d)
        story = [r for r in seq if r['stage'] and r['intro']==65280]
        assert len(story) == 5096 and seq[-1]['intro'] == 255
        if ru:
            for dist, field in [(7,'second'),(14,'bright')]:
                assert all(x[field] == y['top'] for x,y in zip(story,story[dist:]))
        report['stories'][key] = len(story)
        report['frames'] += len(seq) + len(rows(old))
    return report

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg = argparse.ArgumentParser()
    arg.add_argument('workspace', type=Path)
    arg.add_argument('out', type=Path)
    arg.add_argument('--check-only', action='store_true')
    arg.add_argument('--workers', type=int, default=4)
    opts = arg.parse_args()
    if not opts.check_only:
        collect(opts.workspace, opts.out, opts.workers)
    results = check(opts.workspace, opts.out)
    path = opts.out/'checks08.json'
    if path.exists():
        assert json.loads(path.read_bytes()) == results
    else:
        path.write_text(json.dumps(results, indent=2))
    print('PASS 40t08', len(results['cases']), 'pairs,', len(results['stories']), 'story pairs,',
          results['frames'], 'total frames,', results['captures'], 'credits,', results['edge_frames'], 'edge checks')

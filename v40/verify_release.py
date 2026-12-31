"""Check both v40 cartridges with the existing Windows x86 PicoDrive probe."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from build import checksum, w
from probe import compile_probe, run
from release import BUILDS, digest
from verify import PLAY, MISSION, english, rows

CARTS = {'gen': 'Cyber-Cop_v40.bin', 'mars': 'Cyber-Cop_v40_32X.32x'}
SELECT = '9f376c29bcb85d56b1dbedf401888280f7fd79e4b68724f545e876330f376394'
MENU = {
    'en': 'ed22cbfbe77399208f43cd653133f3ec4fab4fc96b5de8bf8e21d3519177d706',
    'ru': 'bfdb0add8e5538eb067a6846ffa05bc94adeecdac88f97112f93a5bce9a2991c',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Run without -O')
    for key, name in CARTS.items():
        data = (args.images / name).read_bytes()
        expected = next(h for _, title, h in BUILDS.values() if title.decode() == Path(name).stem)
        assert digest(data) == expected, key
        assert checksum(data) == w(data, 0x18e)
    args.output.mkdir(parents=True, exist_ok=False)
    compile_probe(args.output)

    def test(case):
        system, lang, region, camp = case
        name = '_'.join(case)
        script = PLAY if camp == 'orig' else MISSION
        script = script.replace('snap menu;', 'snap menu;video menu;')
        script += 'video play;ram play;reset;60;snap restart;video restart;'
        if lang == 'en':
            script = english(script)
        folder = run(args.output, args.images / CARTS[system], name, script, region)
        log = list(rows(folder))
        play = log[-61]
        assert play['lang'] == (8 if lang == 'ru' else 0), name
        assert play['camp'] == int(camp == 'mission') and play['mode'] == 2, name
        assert play['active'] == 0 and log[-1]['active'] == 1, name
        for frame, expected in [('select', SELECT), ('menu', MENU[lang]), ('restart', SELECT)]:
            assert digest((folder / (frame + '.rgb565')).read_bytes()) == expected, (name, frame)
        return len(log)

    cases = product(CARTS, MENU, ('US', 'Europe'), ('orig', 'mission'))
    with ThreadPoolExecutor(4) as pool:
        counts = list(pool.map(test, cases))
    print('PASS', len(counts), 'boots, menus, campaign starts and resets,', sum(counts), 'frames')


if __name__ == '__main__':
    main()

"""Check HUD and fresh SRAM against 02, 04 or 05. Only writes to a new test folder."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse, json, subprocess
from build_game import NAME, MARS02, digest
from verify import compile_probe

def check(old,root,name=NAME,label='04',previous='02'):
    from effects05 import CART_SHA
    from build_06 import X05
    hashes={'02':MARS02,'04':CART_SHA,'05':X05}
    assert previous in hashes and previous!=label
    out=root/('saves' if previous=='02' else 'saves'+previous)
    out.mkdir()
    assert digest(old.read_bytes())==hashes[previous]
    exe=compile_probe(out)
    carts={previous:old,label:root/name}
    def group(task):
        region,camp=task
        path=out/f'{region}_{camp}'
        path.mkdir()
        def run(mode,v,slot):
            sub=path/f'{mode}_{v}_{slot}'
            sub.mkdir()
            subprocess.run([exe,carts[v],region,'disabled',str(camp),mode,path/(slot+'.srm')],
                           cwd=sub,check=True,timeout=140)
        for v in [previous,label]:
            run('lift',v,v)
            run('continue',label,v)
        run('continue',previous,label)
        run('hud',label,label)
        print(region,camp,'lift + SRAM',previous,'/',label,'both ways + HUD OK',flush=True)
        return path.name
    with ThreadPoolExecutor(4) as pool:
        groups=list(pool.map(group,[(r,c) for r in ['US','Europe'] for c in range(2)]))
    (out/'results.json').write_text(json.dumps(dict(rom=digest(carts[label].read_bytes()),passed=groups)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('out',type=Path)
    games=p.add_mutually_exclusive_group()
    games.add_argument('--game05',action='store_true')
    games.add_argument('--game06',action='store_true',help='Use 05 as the old cartridge')
    p.add_argument('--from04',action='store_true')
    a=p.parse_args()
    if not __debug__:raise SystemExit('Run with assertions enabled')
    if a.game06:
        if a.from04:p.error('--game06 expects 05')
        from build_06 import MARS
        check(a.old.resolve(),a.out.resolve(),MARS,'06','05')
    elif a.game05:
        from build_05 import MARS
        check(a.old.resolve(),a.out.resolve(),MARS,'05','04' if a.from04 else '02')
    elif a.from04:p.error('--from04 requires --game05')
    else:check(a.old.resolve(),a.out.resolve())

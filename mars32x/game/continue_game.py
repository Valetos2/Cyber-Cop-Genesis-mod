"""Check HUD and fresh SRAM across 02/04. Only writes to a new test folder."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse, json, subprocess
from build_game import NAME, MARS02, digest
from verify import compile_probe

def check(old,root):
    out=root/'saves'
    out.mkdir()
    assert digest(old.read_bytes())==MARS02
    exe=compile_probe(out)
    carts={'02':old,'04':root/NAME}
    def group(task):
        region,camp=task
        path=out/f'{region}_{camp}'
        path.mkdir()
        def run(mode,v,slot):
            sub=path/f'{mode}_{v}_{slot}'
            sub.mkdir()
            subprocess.run([exe,carts[v],region,'disabled',str(camp),mode,path/(slot+'.srm')],
                           cwd=sub,check=True,timeout=140)
        for v in ['02','04']:
            run('lift',v,v)
            run('continue','04',v)
        run('continue','02','04')
        run('hud','04','04')
        print(region,camp,'lift + 02/04 + 04/04 + 04/02 + HUD OK',flush=True)
        return path.name
    with ThreadPoolExecutor(4) as pool:
        groups=list(pool.map(group,[(r,c) for r in ['US','Europe'] for c in range(2)]))
    (out/'results.json').write_text(json.dumps(dict(rom=digest(carts['04'].read_bytes()),passed=groups)))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if not __debug__:raise SystemExit('Run with assertions enabled')
    check(a.old.resolve(),a.out.resolve())

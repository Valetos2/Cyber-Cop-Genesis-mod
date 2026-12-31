"""Capture the effects menu after music stops. Require PicoDrive x86 in PATH."""
from concurrent.futures import ThreadPoolExecutor
from build import sha
from build_07 import NAME,BASE
from probe_06 import compile06
from verify import PLAY
from verify_05 import sound_test,run,spy,SETTINGS,compile05
import diagnostics_03

def collect(workspace,out,workers=4):
    root=out/'probe'
    compile06(root)
    final=out/NAME
    diag=root/'trace.32x'
    diag.write_bytes(spy(final.read_bytes()))
    preview=sound_test().replace('snap snd7;','snap snd7;effects;')
    jobs=[]
    for region in ('US','Europe'):
        for name,cart in [('07',final),('06',workspace/BASE[1][2]),('05',workspace/BASE[1][0])]:
            jobs.append((cart,name+region,preview,region,'disabled'))
        jobs.append((diag,'spy'+region,sound_test(),region,'disabled'))
        jobs.append((final,'drc'+region,sound_test(),region,'enabled'))
        jobs.append((final,'reset'+region,PLAY+'reset;40;video reset;',region,'disabled'))
        robot=SETTINGS+'set 10a 18;9 128;60;effects;9 1;210;9 64;54;'
        for name,cart in [('robot05',workspace/BASE[1][0]),('robot07',final)]:
            jobs.append((cart,name+region,robot,region,'disabled'))
        # Restart the eye, cancel it, play and stop the robot loop.
        burst=SETTINGS+'set 10a 11;9 128;60;9 1;13;9 1;12;9 64;54;set 10a 18;9 128;48;9 1;56;9 64;54;'
        jobs.append((diag,'burst'+region,burst,region,'disabled'))
    def one(spec):
        path,key,script,region,drc=spec
        if not (root/key/'complete').is_file():
            d=run(root,path,key,script,region,drc)
            (d/'complete').write_text(sha(path.read_bytes()))
    with ThreadPoolExecutor(workers) as pool:list(pool.map(one,jobs))
    # Exercise the entire bank through the in-game command path as well.
    gameplay(out)

def gameplay(out):
    live=out/'live'
    live.mkdir(exist_ok=True)
    (live/NAME).write_bytes((out/NAME).read_bytes())
    compile05(live)
    diagnostics_03.FILES=[None,(None,None,NAME)]
    if not (live/'allEurope'/'frames.csv').exists():
        diagnostics_03.all_effects(live)

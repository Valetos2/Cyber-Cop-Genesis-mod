"""Measure completed game frames including game logic, HUD and DMA."""
from verify import compile_probe
from build_game import NAME, MARS02, digest, pair
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv, subprocess, struct, json, argparse

def fixture(rom,floor=5,x=7384,z=9988,yaw=246,radius=32,pitch=-1,enemy=None):
    r=bytearray(rom)
    addr=0x3fba00
    init=f"""
    cmpi.w #{floor},0xffff2606
    beq.w resume
    move.w #{floor},0xffff2606
    jsr 0x4832
resume:
    st 0xffff0106
"""
    for k,v in [(0x441a,x),(0x441e,z),(0x443a,yaw),(0xf0c,radius*256),
        (0xf12,radius*256),(0xf00,2),(0x1a8,pitch),(0x1aa,pitch),(0x1c0,pitch+70)]:
        init+=f"    move.w #{v},0xffff{k:04x}\n"
    init+="""
    clr.b 0xffff0f16
    clr.b 0xffff0108
    clr.b 0xffff0f18
"""
    if enemy is not None:
        # Leave AI, animation, timing, damage, HUD and DMA running. On
        # Original G use a real level slot, staged in the player's path.
        slot,kind,distance=enemy
        assert floor==5 and yaw==256
        init+=f"""
    cmpi.w #{kind},0xffff{slot+2:04x}
    bne.s no_actor
    move.w #{x+distance},0xffff{slot+8:04x}
    move.w #{z+20},0xffff{slot+12:04x}
no_actor:
"""
    init+="""
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
"""
    code=pair.assemble(init)
    assert r[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert r[addr:addr+len(code)]==bytes.fromhex('511f')*(len(code)//2)
    r[0x2106:0x210c]=pair.jmp(addr)
    r[addr:addr+len(code)]=code
    struct.pack_into('>H',r,398,pair.checksum(r))
    return r
def play(exe,out,rom,script,camp=0,region='US',drc='disabled'):
    out.mkdir(exist_ok=True,parents=True)
    (out/'play.32x').write_bytes(rom)
    (out/'input.txt').write_text(script)
    subprocess.run([exe,'play.32x',region,drc,str(camp),'play','input.txt'],cwd=out,check=True,timeout=140)
    with (out/'play.csv').open() as f:
        rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    return rows
def stats(rows):
    a=rows[0];b=rows[-1]
    return [b['frames']-a['frames'],b['video']-a['video'],b['floor'],b['x'],b['z'],b['yaw'],b['view']]

def matrix(out,old,current,seconds=30):
    assert digest(old)==MARS02 and seconds>0
    exe=compile_probe(out)
    tasks=[]
    scenes={'start':None,'G':{},'storage':dict(floor=7,x=9196,z=7313,yaw=756),
            'axis':dict(yaw=256,pitch=0),
            'far':dict(yaw=256,pitch=0,enemy=(0x4dd0,0x8006,1240)),
            'robot':dict(yaw=256,pitch=0,enemy=(0x4dd0,0x8006,620))}
    for tag,opts in scenes.items():
        for variant in ('02','04'):
            tasks.append((tag,variant,'US','disabled',0,opts))
    for region in ('US','Europe'):
        for drc in ('disabled','enabled'):
            for camp in (0,1):
                tasks.append(('move','04',region,drc,camp,None))
    def check(task):
        tag,variant,region,drc,camp,opts=task
        key='_'.join([tag,variant,region,drc,str(camp)])
        rom=old if variant=='02' else current
        if opts is not None:rom=fixture(rom,**opts)
        if tag=='move':
            script='1 0\nsave\n250 16\nsave\n120 128\n90 16\n170 64\n100 32\n50 0\nsave\n'
        else:
            script='1 0\nsave\n'+(str(seconds*20)+' 0\nsave\n')*3
        r=play(exe,out/key,rom,script,camp,region,drc)
        row=stats(r)
        assert row[6]==0x2106 and row[0]>0 and row[2]==(opts or {}).get('floor',5 if opts is not None else 0)
        assert all(((b['frames']-a['frames'])&65535)<=1 for a,b in zip(r,r[1:]))
        if tag=='move':
            assert len(set((k['x'],k['z']) for k in r))>=10 and len(set(k['yaw'] for k in r))>=10
        if opts is not None:
            assert row[3:6]==[opts.get(k,v) for k,v in [('x',7384),('z',9988),('yaw',246)]]
            if 'enemy' in opts:
                slot,kind,distance=opts['enemy']
                for tick in (r[0]['video']+i*seconds*20 for i in range(4)):
                    image=(out/key/f'r{tick}.bin').read_bytes()
                    assert struct.unpack_from('>H',image,slot+2)[0]==kind
                    x,y,z=struct.unpack_from('>3H',image,slot+8)
                    assert abs(x-row[3]-distance)<=64 and abs(z-row[4]-20)<=64
        print(key,row[:2],flush=True)
        return key,row
    with ThreadPoolExecutor(4) as pool:
        rows=dict(pool.map(check,tasks))
    (out/'play.json').write_text(json.dumps(dict(rom=digest(current),rows=rows),indent=1))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if not __debug__:raise SystemExit('Run with assertions enabled')
    matrix(a.out.resolve()/'play',a.old.read_bytes(),(a.out/NAME).read_bytes())

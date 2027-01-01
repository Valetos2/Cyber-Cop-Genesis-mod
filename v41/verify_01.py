"""Private PicoDrive x86 A/B harness for the 41t01 wall experiment."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from struct import pack_into, unpack_from
import subprocess
from build_01 import build, digest, finish, pair, require, HERE, GATE, MD, NAME
from verify import LAB, output, pose, floor_data, suite
from test_04 import word

SLOTS = (0x4dd0,0x4e26)
# Stop at the queue subroutine. Calling $2126 falls through to the rest of
# the game tick, including one draw, before the next explicit draw in LAB.
ONE = LAB.replace("jsr 0x2126","jsr 0x3f0a00")


def gated(cart, asm):
    a = bytearray(cart)
    code = pair.assemble(asm)
    require(len(code) <= 0x200 and a[GATE:GATE+len(code)] == bytes.fromhex('511f')*(len(code)//2), 'Gate space')
    require(a[0x2106:0x2110].hex() == '4eba1a3e4a39ffff270a', 'View entry')
    a[0x2106:0x210c] = pair.jmp(GATE)
    a[GATE:GATE+len(code)] = code
    return finish(a)


def encounter(cart,n=2,hit=48):
    # Load Original G once in the normal game. Keep both active robots
    # at a controlled distance until their own damage callback runs.
    code = """
    cmpi.w #0x4741,0xfffffa20
    beq.w tick
    move.w #0x4741,0xfffffa20
    clr.w 0xfffffa22
    move.w #5,0xffff2606
    jsr 0x4832
    st 0xffff0106
    move.w #7384,0xffff441a
    move.w #9988,0xffff441e
    move.w #256,0xffff443a
    move.w #0x2000,0xffff0f0c
    move.w #0x2000,0xffff0f12
    move.w #2,0xffff0f00
    clr.w 0xffff01a8
    clr.w 0xffff01aa
    move.w #70,0xffff01c0
    clr.b 0xffff0f16
    clr.b 0xffff0108
    clr.b 0xffff0f18
tick:
    addq.w #1,0xfffffa22
    movem.l d0-d7/a0-a6,-(sp)
"""
    for j,k in enumerate(SLOTS[:n]):
        code += f"""
    lea 0xffff{k:04x},a1
    cmpi.w #0x8006,2(a1)
    bne.w skip{j}
    move.w #8136,8(a1)
    move.w #{10008+((-124,124)[j] if n==2 else 0)},12(a1)
    cmpi.w #{hit},0xfffffa22
    bne.w skip{j}
    move.w #0x7fff,d4
    movea.l 74(a1),a0
    jsr (a0)
skip{j}:
"""
    return gated(cart, code + """
    movem.l (sp)+,d0-d7/a0-a6
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""")


FIELDS = dict(world=0xf04,floor=0x2606,view=0x26ba,lang=0x8a0,lab=0xfa22,x=0x441a,z=0x441e,
              angle=0x443a,heading=0x260c,cx=0x2622,cy=0x2624,cz=0x2626,step=0x221a,
              pitch=0x1a8,range=0xf0c,pMiss=0xfa30,pHit=0xfa32,wMiss=0xfa34,wHit=0xfa36)
for j,k in enumerate(SLOTS):
    for name,p in [('kind',2),('x',8),('z',12),('stage',50),('art',32),('ai',60)]:
        FIELDS[name+str(j)] = k+p

def compile_probe(out):
    start = (HERE.parent/'corridor/Probe.cs').read_text('utf-8').split(' // Long run:')[0]
    sub = (HERE/'ProbeGame.cs').read_text('utf-8')
    main = start + sub.split('   int camp=int.Parse')[0] + """
   Step(40);Step(10,136);Step(810);Press(3,125);
   Press(0,100);Press(0,200);
   if(args[4]=="batch")Batch(args[5]);
   else{
     using(var f=new StreamWriter("log.csv")){
       f.WriteLine("video,@fields");
       int last=-1;
       foreach(string row in File.ReadAllLines(args[5])){
         if(row.Length==0)continue;
         string[] s=row.Split(' ');
         if(s[0]=="snap"){Save(current);File.WriteAllBytes(s[1]+".ram",ReadRam());continue;}
         for(int i=0;i<int.Parse(s[0]);i++){
           Step(1,int.Parse(s[1]));
           f.WriteLine(String.Join(",",current,@values));
           int tick=Word(0xf04);
           if(args[4]=="fight" && tick!=last){
             if(tick==24 || (tick>=46 && tick<=54)){
               File.WriteAllBytes("tick"+tick+".bin",ReadRam());
               Save(current);
             }
           }
           last=tick;
         }
       }
     }
   }
""" + sub[sub.index('   // PicoDrive undoes'):]
    main = main.replace('@fields',','.join(FIELDS)).replace('@values',','.join(f'Word(0x{v:x})' for v in FIELDS.values()))
    src,exe = out/'Probe.cs',out/'Lab.exe'
    src.write_text(main,encoding='utf-8')
    compiler = Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe


def launch(exe,folder,cart,mode,region='US',drc='disabled'):
    name = 'game.32x' if cart[0x100:0x110].startswith(b'SEGA 32X') else 'game.bin'
    (folder/name).write_bytes(cart)
    subprocess.run([exe,name,region,drc,'0',mode,'input'],cwd=folder,check=True,timeout=420)


def play(exe,where,cart,script='1060 0',mode='fight',**kw):
    where.mkdir()
    (where/'input').write_text(script,'ascii')
    launch(exe,where,cart,mode,**kw)
    with (where/'log.csv').open() as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]


def camera(exe,where,cart):
    log = play(exe,where,cart,'100 0\nsnap start\n1200 128\n40 0\n150 16\n100 0\n250 64\nsnap end','move')
    stationary = log[99:1340]
    points = {(r['x'],r['z'],r['cx'],r['cz']) for r in stationary}
    angles = {r['heading'] for r in stationary}
    require(points == {(1664,11136,1664,11156)} and len(angles)>=32, 'Stationary camera')
    moving = log[1340:]
    offsets = {(r['cx']-r['x'],r['cz']-r['z']) for r in moving}
    require(len({(r['x'],r['z']) for r in moving})>5, 'Movement')
    require(all(r['lang']==8 and r['view']==0x2106 for r in log), 'Live game')
    return dict(pose=sorted(points),headings=len(angles),samples=len(stationary),
                rotation=stationary[1200]['world']-stationary[0]['world'],
                stepOffsets=sorted(offsets))


def game(exe,where,cart):
    log = play(exe,where,cart,'850 0')
    by_tick = {r['world']:r for r in reversed(log)}
    require(19 in by_tick and 90 in by_tick, 'Fight duration')
    for s in log:
        require(s['view']==0x2106 and s['floor']==5 and s['lang']==8 and s['range']==8192, 'Original G')
    for j in ('0','1'):
        require(any(s['kind'+j]==0x8006 for s in log), 'Missing live robot')
        require({s['stage'+j] for s in log if s['kind'+j]==6}=={0,2,4,6}, 'Death phases')
        require(any(s['kind'+j]==0 and s['stage'+j]==8 for s in log), 'Removal')
    ticks = {str(i):by_tick[i]['video'] for i in [19,47,48,49,50,51,60,90]}
    periods = [by_tick[b]['video']-by_tick[a]['video'] for a,b in [(19,47),(47,51),(60,90)]]
    return dict(video=ticks,periods=periods,cache={k:by_tick[47][k]-by_tick[19][k] for k in ('pMiss','pHit','wMiss','wHit')})


def live_tests(exe,out,md,original,candidate,stats):
    images = dict(v40=original,test=candidate,counters=stats)
    def run(tag):
        if tag.startswith('fight'):
            return game(exe,out/tag,encounter(images[tag[5:]]))
        return camera(exe,out/tag,md if tag=='md' else images[tag])
    jobs = ['md','v40','test','fightv40','fighttest','fightcounters']
    with ThreadPoolExecutor(3) as pool:
        results = dict(zip(jobs,pool.map(run,jobs)))
    (out/'live.json').write_text(json.dumps(results,indent=2))
    print(json.dumps(results),flush=True)
    return results


def death_check(out):
    frames = {}
    for tick in (24,*range(46,55)):
        ref,new = [(out/f'fight{tag}'/f'tick{tick}.bin').read_bytes() for tag in ('v40','test')]
        # Live captures are taken at the first video callback after $0F04.
        # The next queue may already be under construction. Check queue
        # identity separately in the synchronous (one-draw) lab.
        require(output(ref)[:3]==output(new)[:3], f'Live output at {tick}')
        frames[tick] = digest(output(new)[0])
    require(len({frames[k] for k in range(47,51)})==4, 'Frozen animation')
    images = [[digest(f.read_bytes()) for f in sorted((out/f'fight{v}').glob('f*.png'),
                                                     key=lambda p:int(p.stem[1:]))]
              for v in ('v40','test')]
    require(len(images[0])==10 and images[0]==images[1], 'Game screenshots')
    (out/'death.json').write_text(json.dumps(frames,indent=2))


def fixed_inputs(md,seed,full):
    g = floor_data(md,seed,0,5)
    for name,data in suite(md,g,full):
        group = ''.join(c for c in name.split('_')[0] if c.isalpha())
        yield group,name,data
    # Keep one physical viewpoint while changing the map, the visible
    # palette and the drawing options asynchronously with the bank.
    base = bytearray(pose(g,7384,10008,256))
    base[0x107] = 255
    for i in range(4):
        yield 'setup',str(i),bytes(base)
    for i,(p,value) in enumerate([
        (0x305a+(49-39)*80+32,0x81), (0x305a+(49-39)*80+33,0),
        (0x284f,0x24), (0x2853,0x44), (0x107,0), (0x108,255),
        (0xf16,255), (0xf12,20), (0x2625,197), (0x2623,217),
        (0x2627,44), (0x443b,2), (0x260d,2), (0xf0c,16),
    ]):
        for j in range(4):
            a = bytearray(base)
            if j<2:
                a[p] = value
            yield 'change',f'{i}-{j}',bytes(a)
    for count in (0,1,2):
        for frame in range(36):
            state = bytearray(base)
            for j,k in enumerate(SLOTS[:count]):
                require(word(state,k+2)==0x8006, 'G robot slot')
                # Both robots move within the corridor. Never supply
                # a projected point, a sprite frame or a cached pixel.
                pack_into('>HHH',state,k+8,8136+frame*6,196,10008+((-124,124)[j] if count==2 else 0))
            yield f'robot{count}',str(frame),bytes(state)


def run_batch(exe,where,cart,cases,region,drc):
    where.mkdir()
    with (where/'input').open('wb') as stream:
        for _,_,scene in cases:
            a = bytearray(scene)
            require(len(a)==65536,'Invalid seed')
            pack_into('>HHH',a,0xfef0,1,1,1)
            stream.write(a)
    require(cart[0x2126:0x212c].hex()=='4eb9003f0a00', 'Queue entry')
    launch(exe,where,gated(cart,ONE),'batch',region,drc)


def compare(exe,out,original,candidate,cases,region,drc):
    out.mkdir()
    folders = [out/'ref',out/'new']
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(run_batch,exe,f,c,cases,region,drc)
                for f,c in zip(folders,(original,candidate))]
        for job in jobs:
            job.result()
    times = {}
    bad = []
    with (folders[0]/'results.bin').open('rb') as ref,(folders[1]/'results.bin').open('rb') as new, \
            (out/'delta.csv').open('w',newline='') as csvfile:
        log = csv.writer(csvfile)
        log.writerow(['group','case','v40','41t01','pixelsBytes','depth','targets','queue','sha256'])
        for group,label,_ in cases:
            ticks = [unpack_from('<I',f.read(4))[0] for f in (ref,new)]
            a,b = (f.read(65536) for f in (ref,new))
            require(len(a)==len(b)==65536,'Truncated capture')
            u,v = output(a),output(b)
            delta = [0 if x==y else abs(len(x)-len(y))+sum(i!=j for i,j in zip(x,y)) for x,y in zip(u,v)]
            log.writerow([group,label,*ticks,*delta,digest(v[0])])
            if any(delta):
                bad.append((group,label,delta))
            total = times.setdefault(group,[0,0,0])
            total[0] += 1
            total[1] += ticks[0]
            total[2] += ticks[1]
        require(not ref.read(1) and not new.read(1),'Extra results')
    summary = dict(timing=times,total=len(cases),fail=len(bad),first=bad[:8])
    print(out.name,summary,flush=True)
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    require(not bad,'Frame differences in '+out.name)


def motion(exe,where,original,candidate):
    def run(job):
        tag,region,drc,version = job
        cart = candidate if version else original
        dest = where/f'{tag}{version}'
        if tag=='turn':
            log = play(exe,dest,encounter(cart,hit=0),
                       '80 0\n640 64\n640 128\n90 0\nsnap after','move')
            turning = log[79:1360]
            require({(s['cx'],s['cz']) for s in turning}=={(7384,10008)},'G camera')
            require(all(s['kind0']==s['kind1']==0x8006 for s in turning),'Missing robot')
            return dict(angles=len({s['heading'] for s in turning}),
                        draws=turning[-1]['world']-turning[0]['world'])
        log = play(exe,dest,encounter(cart),'1250 0',region=region,drc=drc)
        w = {s['world']:s for s in reversed(log)}
        return {k:w[k]['video'] for k in (21,47,51,60,90)}

    jobs = [(tag,region,drc,k) for tag,region,drc in
            [('turn','US','disabled'),('eu','Europe','enabled'),('drc','US','enabled')]
            for k in (0,1)]
    with ThreadPoolExecutor(3) as pool:
        results = {job[0]+str(job[3]):row for job,row in zip(jobs,pool.map(run,jobs))}
    print(results,flush=True)
    (where/'motion.json').write_text(json.dumps(results,indent=2))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('genesis_v40',type=Path)
    ap.add_argument('mars_v40',type=Path)
    ap.add_argument('out',type=Path)
    args = ap.parse_args()
    md,base = args.genesis_v40.read_bytes(),args.mars_v40.read_bytes()
    require(digest(md)==MD,'Expected Genesis v40')
    candidate = build(base)
    out = args.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    exe = compile_probe(out)
    live_tests(exe,out,md,base,candidate,build(base,stats=True))
    death_check(out)
    motion(exe,out,base,candidate)
    cases = list(fixed_inputs(md,(out/'v40/start.ram').read_bytes(),5))
    for region,drc in [('US','disabled'),('Europe','enabled')]:
        compare(exe,out/region,base,candidate,cases,region,drc)
    for name,cart in ((NAME,candidate),('A_v40_G.32x',encounter(base)),
                      ('B_41t01_G.32x',encounter(candidate))):
        with (out/name).open('xb') as f:
            f.write(cart)
        print(name,cart[398:400].hex().upper(),digest(cart))


if __name__=='__main__':
    main()

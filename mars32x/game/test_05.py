"""Local MD / 32X 05 tests. Use fresh private output. Never package the test ROMs."""
from pathlib import Path
from struct import pack_into
import argparse, json, os, subprocess
from build_game import NAME, MD04, digest, pair
from build_05 import GEN, MARS, common
from effects05 import CART_SHA
from verify import Renderer, batch, compile_probe, output, verify
from test_04 import word as w, BASE
from play import play

def diag(rom):
    a=bytearray(rom)
    code=pair.assemble("""
    cmpi.l #0x584d5347,0xfffffa00
    beq.w loaded
    move.w sr,-(sp)
    move.w #0x2700,sr
    move.l #0x58585241,0xfffffa00
ready:
    cmpi.l #0x584d5347,0xfffffa00
    bne.s ready
    move.w (sp)+,sr
    clr.w 0xffff2240
    clr.l 0xfffffa04
    clr.l 0xfffffa08
    clr.l 0xfffffa0c
loaded:
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
    .org 0x100
    addq.w #1,0xfffffa04
    move.w (2,sp),0xfffffa06
    move.w a0,0xfffffa08
    move.w d4,0xfffffa0a
    move.w 0xffff0f04,0xfffffa0c
    move.w 2(a0),0xfffffa0e
    move.w 8(a0),0xfffffa10
    move.w 12(a0),0xfffffa12
    move.w 0xffff441a,0xfffffa14
    move.w 0xffff441e,0xfffffa16
    jmp 0xf6344
""")
    assert a[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert a[0xacfe:0xad04]==pair.jmp(0xf6344)
    a[0x2106:0x210c]=pair.jmp(0x3ef500)
    a[0xacfe:0xad04]=pair.jmp(0x3ef600)
    assert a[0x3ef500:0x3ef500+len(code)]==bytes.fromhex('511e')*(len(code)//2)
    a[0x3ef500:0x3ef500+len(code)]=code

    pack_into('>H',a,398,pair.checksum(a))
    return a

def makeexe(out):
    exe=compile_probe(out)
    f=out/'Probe.cs'
    s=f.read_text()
    s=s.replace('view,worlds,actors','view,hit,caller,slot,power,time,kind,hp,armor,damage,y,eye,cam,xcam,zcam,pitch,att,aim,gun,ax,az,px,pz').replace('Word(0xfeec),Word(0xfeee)','Word(0xfa04),Word(0xfa06),Word(0xfa08),Word(0xfa0a),Word(0xfa0c),Word(0xfa0e),Word(0x2a1a),Word(0x2a24),'+ '+'.join(f'Word(0x{0x2f92+8*i:x})' for i in range(10))+',Word(0x441c),Word(0x2624),Word(0x260c),Word(0x2622),Word(0x2626),Word(0x1a8),Word(0x2220),Word(0x23b2),Word(0x26df),Word(0xfa10),Word(0xfa12),Word(0xfa14),Word(0xfa16)')
    s=s.replace('else Play(args[5]);','''else {
          if(Word(0xfa00)!=0x5858 || Word(0xfa02)!=0x5241)throw new Exception("Seed gate");
          byte[] saved=ReadRam(), seed=File.ReadAllBytes("seed.bin");
          Array.Copy(seed,saved,32768);LoadRam(saved);
          Put(0xfa02,0x5347);Put(0xfa00,0x584d);
          Play(args[5]);
       }''')
    s=s.replace('if(Word(0x26ba)!=0x2106 || Word(0x800)!=camp)throw new Exception("Start");','')
    assert 'Seed gate' in s and 'throw new Exception("Start")' not in s
    f.write_text(s)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(exe),f],check=True)
    return exe

def replay_one(exe,out,a,r,cmd):
    out.mkdir(exist_ok=True,parents=True)
    (out/'seed.bin').write_bytes(r)
    return play(exe,out,diag(a),cmd)


def replays(base,old,md,new,gen,gs):
    import concurrent.futures
    out=base/'replay'
    exe=makeexe(out)
    tasks=[(system,i) for i in [1,2,0] for system in ('old','new','md','gen')]
    def check(task):
        sysname,j=task
        a={'old':old,'new':new,'md':md,'gen':gen}[sysname]
        seq='1 0\nsave\n'+['120 0\nsave\n150 16\nsave\n','120 0\nsave\n'*15,'180 64\nsave\n180 128\nsave\n'*3][j]
        key=sysname+str(j)
        rows=replay_one(exe,out/key,a,gs[j],seq)
        hits=[]
        k=0
        for row in rows:
            if row['hit']!=k:
                k=row['hit']
                hits.append([k]+[row[col] for col in ('video','caller','slot','kind','power','ax','az','px','pz')])
        data=dict(frames=rows[-1]['frames']-rows[0]['frames'],first=[rows[120][col] for col in ['x','z','xcam','zcam']],yaw=len(set(i['cam'] for i in rows)),hits=hits,damage=rows[-1]['damage']-rows[0]['damage'])
        print(key,data['frames'],data['first'],data['yaw'],len(hits),data['damage'],flush=True)
        return key,data
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        results=dict(pool.map(check,tasks))
    (out/'results.json').write_text(json.dumps(results,indent=2))
    return results


def init(r):
    a=bytearray(r)
    pack_into('>HH',a,0x23b0,65535,0)
    pack_into('>H',a,0x2240,0)
    return bytes(a)


def rotated(src,yaw,pitch=0):
    r=bytearray(init(src))
    for k,v in [(0x443a,yaw),(0x260c,yaw),(0x4444,0),(0x1a8,pitch),(0x1aa,pitch),(0x1c0,pitch+70)]:pack_into('>H',r,k,v&65535)
    return bytes(r)

def battle(src,yaw=256,n=2,ph=None,distance=750):
    a=bytearray(rotated(src,yaw))
    for k in range(n):
        pos=[0x4ed2,0x4cce][k]
        x=w(a,0x2622)+distance
        z=w(a,0x2626)+([0] if n==1 else [-127,127])[k]
        pack_into('>3H',a,pos+8,x,196,z)
        if ph is not None:
            pack_into('>H',a,pos+2,0x11a)
            pack_into('>I',a,pos+58,0xca3a)
            pack_into('>H',a,pos+50,ph)
            pack_into('>H',a,pos+32,162)
        else:
            pack_into('>I',a,pos+58,0xbd5e)
    return bytes(a)

def fight_poses(gs):
    for n in (0,1,2):
        for i in range(60):
            yield f'live_{n}_{i}',battle(gs[2],n=n,distance=750)
        if n:
            for i in range(60):
                yield f'dying_{n}_{i}',battle(gs[2],n=n,ph=i%5,distance=750)

def scenes(gs):
    for i,r in enumerate(gs):
        yield 'user_'+str(i),init(r)
    for i,pitch in [(1,-100),(2,0)]:
        for y in range(0,1024,4):
            yield f'turn{i}_{y}',rotated(gs[i],y,pitch)
    yield from fight_poses(gs)
    for i in [1,2]:
        for dist in range(300,1200,23):
            for ph in [None,0,1,3]:
                yield f'cross{i}_{dist}_{ph}',battle(gs[2],n=i,ph=ph,distance=dist)

def render_bench(where,gs,old,new,md,v5):
    from concurrent.futures import ThreadPoolExecutor
    suite=list(scenes(gs))
    exe=compile_probe(where)
    def score(i):
        sysname,rom,ref=i
        runner=Renderer(ref)
        totals={}
        diffs=[]
        for (name,data),(tag,n,mem) in zip(suite,batch(exe,where/sysname,rom,suite),strict=True):
            assert name==tag
            a,b=output(runner.frame(data)),output(mem)
            delta=[sum(x!=y for x,y in zip(p,q))+abs(len(p)-len(q)) for p,q in zip(a,b)]
            if any(delta):diffs.append((name,delta))
            group=name.rsplit('_',1)[0] if not name.startswith('cross') else 'cross'
            totals[group]=totals.get(group,0)+n
        print(sysname,len(suite),totals,len(diffs),diffs[:5],flush=True)
        return sysname,dict(frames=len(suite),ticks=totals,errors=diffs)
    with ThreadPoolExecutor(2) as pool:
        results=dict(pool.map(score,[('04',old,md),('05',new,v5)]))
    (where/'summary.json').write_text(json.dumps(results,indent=2))
    assert not any(v['errors'] for v in results.values())
    return results


def collision(gen,seed):
    """Run the actual 68000 routines. The oracle samples the open intervals
    between all grid crossings with rational arithmetic, including corners."""
    from fractions import Fraction
    from random import Random
    from unicorn import UC_HOOK_CODE
    from unicorn import m68k_const as reg
    from struct import pack,unpack
    u=Renderer(gen).cpu
    u.mem_write(BASE,seed)
    cpu=u.context_save()
    actor,target=BASE+0x4e26,BASE+0x4412
    def pos(slot,x,z):
        u.mem_write(slot+8,pack('>HHH',x,196,z))
    def tile(x,z):
        return (49-z)*80+x
    def board(cells):
        grid=bytearray(4000)
        for x,z in cells:grid[tile(x,z)]=0x81
        u.mem_write(BASE+0x305a,bytes(grid))
    def setup():
        u.context_restore(cpu)
        u.reg_write(reg.UC_M68K_REG_A7,BASE+0xef00)
        u.reg_write(reg.UC_M68K_REG_A0,actor)
    def step(x,z,dx,dz,expected):
        setup()
        pos(actor,x,z)
        u.mem_write(BASE+0xef00,pack('>I',0x1efff0))
        u.reg_write(reg.UC_M68K_REG_D3,dx&65535)
        u.reg_write(reg.UC_M68K_REG_D4,dz&65535)
        u.emu_start(0xb14c,0x1efff0,count=400)
        assert u.reg_read(reg.UC_M68K_REG_PC)==0x1efff0
        actual=unpack('>3H',u.mem_read(actor+8,6))[::2]
        assert actual==expected,(actual,expected)
    x,z=36*256,26*256
    board({(36,26)})
    step(x-2,z+120,5,-4,(x-2,z+120))
    step(x-2,z+120,0,-4,(x-2,z+116))
    step(x+120,z+250,0,0,(x+120,z+320))
    step(x+120,z+3,0,0,(x+120,z-65))
    step(x+251,z+120,0,0,(x+320,z+120))
    step(x+2,z+120,0,0,(x-65,z+120))
    step(x+100,z+120,0,0,(x+100,z+120))
    def hit(uc,pc,size,user):
        assert uc.reg_read(reg.UC_M68K_REG_D4)==8
        uc.emu_stop()
    u.hook_add(UC_HOOK_CODE,hit,begin=0xacfe,end=0xacfe)
    def clear(a,b,walls):
        delta=[y-x for x,y in zip(a,b)]
        if any(abs(q)>512 for q in delta):return False
        times={Fraction(0),Fraction(1)}
        for start,end,dist in zip(a,b,delta):
            if dist:
                times.update(Fraction(k*256-start,dist) for k in range(min(start,end)//256+1,max(start,end)//256+1))
        times=sorted(times)
        path=[tuple(v//256 for v in a)]
        for t1,t2 in zip(times,times[1:]):
            path.append(tuple((v+(t1+t2)*q/2)//256 for v,q in zip(a,delta)))
        path.append(tuple(v//256 for v in b))
        for (x,z),(i,j) in zip(path,path[1:]):
            if (i,j) in walls or ((x,j) in walls and (i,z) in walls):return False
        return True
    rng=Random(3905)
    results=[0,0]
    for i in range(1600):
        a=(x+rng.randrange(256),z+rng.randrange(256))
        dx,dz=rng.randrange(-530,531),rng.randrange(-530,531)
        if i%4==0:dx=0
        if i%4==1:dz=0
        if i%4==2:
            a=(x+128,z+128)
            dx,dz=rng.choice([-512,512]),rng.choice([-512,512])
        b=(a[0]+dx,a[1]+dz)
        walls={(c,r) for c in range(33,40) for r in range(23,30) if rng.randrange(3)==0}
        for u1,u2 in (a,b):walls.discard((u1//256,u2//256))
        setup()
        board(walls)
        pos(actor,*a)
        pos(target,*b)
        u.emu_start(0xc948,0xc978,count=400)
        pc=u.reg_read(reg.UC_M68K_REG_PC)
        assert pc in (0xc978,0xacfe)
        expected=clear(a,b,walls)
        assert (pc==0xacfe)==expected,(a,b,pc,expected)
        results[expected]+=1
    print('7 movement checks, blocked / open',results,flush=True)
    return results

def deaths(out,gs,old,new):
    from concurrent.futures import ThreadPoolExecutor
    exe=makeexe(out)
    def run(job):
        n,tag=job
        a=diag({'04':old,'05':new}[tag])
        dest=out/(tag+'-'+str(n))
        dest.mkdir()
        # A controlled contact in a clear aisle. Preserve the native list
        # and death animation. One scripted lethal hit, no input delay.
        r=bytearray(gs[2])
        for off,val in [(0x441a,12200),(0x441e,8960),(0x2622,12200),(0x2626,8960)]:
            pack_into('>H',r,off,val)
        # Isolate death timing from the ambient bots' own hits and camera kick.
        for k in range(0x4468,0x4f7e,86):
            if w(r,k+2)==0x8010:pack_into('>I',r,k+58,0xb426)
        r=battle(r,n=n,distance=750)
        (dest/'seed.bin').write_bytes(r)
        slots=[0x4ed2,0x4cce][:n]
        for k in slots:
            x,z=w(r,k+8),w(r,k+12)
            assert not r[0x305a+(49-z//256)*80+x//256]
        s="""   cmpi.w #0x1234,0xfffffa24
    bne.w done
    clr.w 0xfffffa24
    movem.l d4/a1,-(sp)
"""
        for pos in slots:
            s+=f"""    lea 0xffff{pos:04x},a1
    move.w #0x7fff,d4
    jsr 0xca1a
"""
        s+="""    movem.l (sp)+,d4/a1
done:
    jmp 0x3b46
"""
        code=pair.assemble(s)
        ix=a.index(bytes.fromhex('4eb83b46'),0x3ef500,0x3ef600)
        pack_into('>HH',a,ix,0x6100,0x3ef700-ix-2)
        assert a[0x3ef700:0x3ef700+len(code)]==bytes.fromhex('511e')*(len(code)//2)
        a[0x3ef700:0x3ef700+len(code)]=code
        pack_into('>H',a,398,pair.checksum(a))
        seq='120 0\nsave\nset fa24 4660\n'+'1 0\nsave\n'*115
        rows=play(exe,dest,a,seq)
        events=[]
        for q in rows[119:]:
            b=(dest/f"r{q['video']}.bin").read_bytes()
            event=[w(b,k+2) for k in slots]+[w(b,k+50) for k in slots]
            if not events or event!=events[-1][1]:events.append((q['video'],event))
        print(tag,n,events[:9],rows[-1]['damage']-rows[0]['damage'],flush=True)
        assert not rows[-1]['hit'] and events[0][1][:n]==[0x811a]*n
        assert events[-1][1][:n]==[0]*n
        assert all(e[1][:n]==[0x11a]*n for e in events[1:-1])
        return dest.name,events
    with ThreadPoolExecutor(4) as pool:
        results=dict(pool.map(run,[(i,v) for i in [1,2] for v in ['04','05']]))
    (out/'results.json').write_text(json.dumps(results,indent=2))


def visual(md,gen,gs):
    """Check a fresh PAN image, then the second image after position recovery."""
    for game,z0,left,right in [
        (md,9212,'41d5f30766031c99d263a9ce255fa0d994a8a2004c9d66fe20c73f04770fbd5b',
                 '69cae671b30799c10c2bced756a4a27e57007b787efc0f70dc888edffb465af8'),
        (gen,9280,'ae27a2b6855948692c142794c102fca25796a37599df8ac07de293d9acb108e0',
                  'ae94e758012c540563e20a103d5439cd14fd5118724d2a7c6ac7a04c27421d7a')]:
        u=Renderer(game)
        s=u.frame(init(gs[0]))
        s=u.frame(init(s))
        assert w(s,0x441e)==z0 and digest(output(s)[0])==left
        r=u.frame(init(gs[1]))
        assert digest(output(r)[0])==right
        if game==gen:
            # One continuous contour through the seam at x=102.
            def first(x):
                for y in range(128):
                    at=w(game,0x634a+(127-y)*4)+512*(x//8)+x%8//2
                    if (r[at]>>(0 if x&1 else 4))&15:return y
            assert [first(x) for x in (86,96,101,103,114,124,145,164,188,191)]==[1,12,17,19,31,42,65,87,114,117]

STATES=[
    '4efac2c21b07ec47985c3403b29de11e00f0bd046a32b70be731849915ee19a6',
    '166f37d85673717ccd9bb33322808e5a061443220ff9c38cc520739b98bacdc3',
    '39f7176a373bc3115d83c3f7c4cb71a8c625c306df5a980451443697a5944681',
]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('md04','mars04','states','build','out'):parser.add_argument(key,type=Path)
    parser.add_argument('--seed02',type=Path,help='Optional control GS2 for map sweeps')
    args=parser.parse_args()
    md,old=args.md04.read_bytes(),args.mars04.read_bytes()
    assert digest(md)==MD04 and digest(old)==CART_SHA
    gen,new=[(args.build/k).read_bytes() for k in (GEN,MARS)]
    assert gen==common(md) and w(new,398)==pair.checksum(new)
    gs=[]
    for i,sha in enumerate(STATES):
        s=(args.states/(NAME[:-4]+'.gs'+str(i))).read_bytes()
        assert digest(s)==sha and s[412280:412280+18516]==old[0x3f2000:0x3f2000+18516]
        gs.append(s[9336:9336+65536])
    out=args.out.resolve()
    out.mkdir()
    visual(md,gen,gs)
    collision(gen,gs[1])
    results=replays(out,old,md,new,gen,gs)
    for k in ('old','md'):
        assert results[k+'0']['first']==[1787,9212,1787,9232]
        data=results[k+'1']
        assert data['damage']>0 and data['hits']
        assert all((h[4],h[5])==(0x811a,8) for h in data['hits'])
    for k in ('new','gen'):
        assert results[k+'0']['first']==[1787,9280,1787,9300]
        assert results[k+'2']['yaw']>20
        assert all(not results[k+j]['hits'] and not results[k+j]['damage'] for j in ('1','2'))
    render_bench(out/'pose',gs,old,new,md,gen)
    deaths(out/'deaths',gs,old,new)
    if args.seed02:
        s=args.seed02.read_bytes()
        assert digest(s)=='ee087179aeec21bbafe787eafc0c12ad4371159f8bc19ed0a5f757e98e4625d1'
        assert verify(gen,s[9336:9336+65536],new,out/'us',20)
        assert verify(gen,s[9336:9336+65536],new,out/'pal',4,'Europe','enabled')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Run with assertions enabled')
    main()

"""Check actual 68000+SH-2 world draws in PicoDrive x86 against MD 39t04."""
from build_game import HERE, digest, MD04, NAME, pair
from pathlib import Path
import os, subprocess, sys, struct, argparse, json
sys.path.insert(0,str(HERE.parents[1]/'v39'))
from test_04 import Renderer, pose, floor_data, output
from bench_queue import LAB
os.environ.setdefault('M68K_PREFIX','m68k-elf-')

def compile_probe(out):
    out.mkdir(exist_ok=True,parents=True)
    code,_=(HERE.parent/'corridor'/'Probe.cs').read_text(encoding='utf-8').split(' // Long run:')
    code+=(HERE/'ProbeGame.cs').read_text(encoding='utf-8')
    fn=out/'Probe.cs'
    fn.write_text(code,encoding='utf-8')
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(out/'Run.exe'),fn],check=True)
    return out/'Run.exe'

def batch_rom(rom):
    code=pair.assemble(LAB)
    addr=0x3efb00
    r=bytearray(rom)
    assert r[addr:addr+len(code)]==bytes.fromhex('511e')*(len(code)//2)
    r[0x2106:0x210c]=pair.jmp(addr)
    r[addr:addr+len(code)]=code
    r[0x213c:0x213e]=bytes.fromhex('4e75')
    struct.pack_into('>H',r,398,pair.checksum(r))
    return r

def cases(md,g,full):
    for x in (7398,8500,9700,10502,11500,12166,12678,13414,13800,14566):
        yield 'G'+str(x),pose(g,x,10006,246,pitch=-1)
    if full:
        from random import Random
        rng=Random(3204)
        for camp in range(2):
            for slot in range(16):
                data=floor_data(md,g,camp,slot)
                grid=data[0x305a:0x305a+4000]
                cells=[k for k,v in enumerate(grid) if v==0 and 1<k%80<78 and 1<k//80<48]
                for i in range(full):
                    k=rng.choice(cells)
                    x=(k%80)*256+rng.randrange(32,224)
                    z=(49-k//80)*256+rng.randrange(32,224)
                    yaw=rng.randrange(512)*2
                    yield f'map{camp}_{slot}_{i}',pose(data,x,z,yaw,2 if i%4 else 0,16+4*(i%5),[0,-1,15,-9][i%4],(i//2)%4)

def batch(exe,out,rom,scenes,repeat=1,region='US',drc='disabled'):
    out.mkdir(exist_ok=True,parents=True)
    (out/'probe.32x').write_bytes(batch_rom(rom))
    with (out/'in.bin').open('wb') as f:
        for name,data in scenes:
            target=bytearray(data)
            struct.pack_into('>3H',target,0xfef0,1,repeat,1)
            struct.pack_into('>H',target,0x2240,0)
            f.write(target)
    subprocess.run([exe,'probe.32x',region,drc,'0','batch','in.bin'],cwd=out,timeout=240,check=True)
    with (out/'results.bin').open('rb') as f:
        for name,data in scenes:
            ticks=struct.unpack('<I',f.read(4))[0]
            r=f.read(65536)
            assert len(r)==65536
            yield name,ticks,r
        assert not f.read(1)

def suite(md,g,full):
    for step in (0,1,7,9,13,16,30):
        for i in range(10):
            yield f's{step}_{i}',pose(g,7398+step*232+i*13,9990,(232+2*step+i*2)%1024,pitch=(i-4)*9)
    # Repeat each pose with a populated prediction table. The first call
    # can have an entirely different map in the previous bank.
    for item in cases(md,g,full):
        yield item
        yield item
    for x in range(9200,10151,40):
        for pitch in (0,44,68):
            yield f'slime{x}_{pitch}',pose(g,x,10006,246,pitch=pitch)
    for n in (0x4dd0,0x4aca):
        for x in (7550,7800,7900,8000,8100,8200,8300,8400):
            for z in (9850,10006,10100):
                d=bytearray(g)
                struct.pack_into('>H',d,n+8,8600)
                struct.pack_into('>H',d,n+12,z)
                yield f'actor{n}_{x}_{z}',pose(d,x,10006,256,pitch=22)
    for mode in [0,2,3]:
        for lines in range(4):
            for pitch in [-55,42,0]:
                for dither in [0,255]:
                    d=bytearray(pose(g,7900,9988,210,mode,32,pitch,lines))
                    d[0x107]=dither
                    yield f'mode{mode}_{pitch}_{lines}_{dither}',bytes(d)
    for x in range(7398,14567,32):
        yield f'walk{x}',pose(g,x,10006,246,pitch=-1)
    for yaw in range(0,1024,4):
        yield f'turn{yaw}',pose(g,7398,10006,yaw,pitch=-1)

def verify(md,g,rom,out,full,region='US',drc='disabled'):
    scenes=list(suite(md,g,full))
    exe=compile_probe(out)
    ref=Renderer(md)
    result=[]
    for (label,data),(name,n,r) in zip(scenes,batch(exe,out/'test',rom,scenes,region=region,drc=drc),strict=True):
        assert name==label
        a,b=output(r),output(ref.frame(bytes(data)))
        diff=[sum(x!=y for x,y in zip(i,j))+abs(len(i)-len(j)) for i,j in zip(a,b)]
        result.append((name,n,diff,digest(a[0]),digest(b[0])))
        if any(diff) and sum(any(v[2]) for v in result)<12:print(name,n,diff)
    (out/'compare.json').write_text(json.dumps(result,indent=1))
    print(len(result),'fail',sum(any(v[2]) for v in result),'ticks',sum(v[1] for v in result))
    return not any(any(v[2]) for v in result)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('md','save','out'):p.add_argument(name,type=Path)
    p.add_argument('--count',type=int,default=20)
    p.add_argument('--region',choices=['US','Europe'],default='US')
    p.add_argument('--drc',choices=['disabled','enabled'],default='disabled')
    a=p.parse_args()
    save=a.save.read_bytes()
    md=a.md.read_bytes()
    assert digest(md)==MD04 and digest(save)=='ee087179aeec21bbafe787eafc0c12ad4371159f8bc19ed0a5f757e98e4625d1'
    if not __debug__:raise SystemExit('Run with assertions enabled')
    if not verify(md,save[9336:9336+65536],(a.out/NAME).read_bytes(),a.out.resolve(),a.count,a.region,a.drc):
        raise SystemExit(1)

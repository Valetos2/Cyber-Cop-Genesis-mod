"""Check actual 68000+SH-2 world draws in PicoDrive x86 against MD 39t04."""
from build_game import HERE, digest, MD04, NAME, pair, MARS02, paired
from pathlib import Path
import os, subprocess, sys, struct, argparse, json
sys.path.insert(0,str(HERE.parents[1]/'v39'))
from test_04 import Renderer, pose, floor_data, output, word
from bench_queue import LAB

def compile_probe(out):
    code=(HERE.parent/'corridor'/'Probe.cs').read_text(encoding='utf-8').split(' // Long run:')[0]
    code+=(HERE/'ProbeGame.cs').read_text(encoding='utf-8')
    fn=out/'Probe.cs'
    fn.write_text(code,encoding='utf-8')
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(out/'Run.exe'),fn],check=True)
    return out/'Run.exe'

def batch_rom(rom):
    code=pair.assemble(LAB)
    addr=0x3fba00
    r=bytearray(rom)
    assert r[addr:addr+len(code)]==bytes.fromhex('511f')*(len(code)//2)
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

def verify(md,g,rom,out,full):
    scenes=list(cases(md,g,full))
    exe=compile_probe(out)
    ref=Renderer(md)
    result=[]
    for (_,data),(name,n,r) in zip(scenes,batch(exe,out/'test',rom,scenes)):
        a,b=output(r),output(ref.frame(data))
        diff=[sum(x!=y for x,y in zip(i,j))+abs(len(i)-len(j)) for i,j in zip(a,b)]
        result.append((name,n,diff,digest(a[0]),digest(b[0])))
        if any(diff) and sum(any(v[2]) for v in result)<12:print(name,n,diff)
    (out/'compare.json').write_text(json.dumps(result,indent=1))
    print(len(result),'fail',sum(any(v[2]) for v in result),'ticks',sum(v[1] for v in result))
    return not any(any(v[2]) for v in result)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('md','save','out'):p.add_argument(name,type=Path)
    p.add_argument('--count',type=int,default=0)
    a=p.parse_args()
    save=a.save.read_bytes()
    md=a.md.read_bytes()
    assert digest(md)==MD04 and digest(save)=='ee087179aeec21bbafe787eafc0c12ad4371159f8bc19ed0a5f757e98e4625d1'
    if not verify(md,save[9336:9336+65536],(a.out/NAME).read_bytes(),a.out.resolve(),a.count):
        raise SystemExit(1)

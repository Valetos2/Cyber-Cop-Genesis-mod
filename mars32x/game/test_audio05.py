"""Compare digital audio and music channel state by SHA-256, with and without SFX.
This test never saves audio, only digests and activity flags."""
from pathlib import Path
from struct import pack_into
import os, json, subprocess, argparse
from build_game import pair, digest
from verify import compile_probe
from effects05 import CART_SHA
def injected(rom):
    a=bytearray(rom)
    code=pair.assemble("""
    cmpi.w #0x6a12,0xfffffa20
    bne.w done
    clr.w 0xfffffa20
    move.w 0xfffffa22,d0
    cmpi.w #54,d0
    beq.s step
    cmpi.w #55,d0
    beq.s attack
    cmpi.w #56,d0
    beq.s stop
    move.w d0,0xffff7d1c
    clr.w 0xffff7d1e
    jsr 0x150d8
    bra.s done
step:
    jsr 0x1f09b4
    bra.s done
attack:
    jsr 0x1f09e2
    bra.s done
stop:
    jsr 0x1f0a10
done:
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""")
    assert a[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert a[0x3ef900:0x3ef900+len(code)]==bytes.fromhex('511e')*(len(code)//2)
    a[0x2106:0x210c]=pair.jmp(0x3ef900)
    a[0x3ef900:0x3ef900+len(code)]=code
    pack_into('>H',a,398,pair.checksum(a))
    return bytes(a)
def hashexe(out):
    exe=compile_probe(out)
    f=out/'Probe.cs'
    s=f.read_text()
    s=s.replace('static MixerFn audio=delegate(IntPtr data,uint n){return n;};',"""static bool sum;
 static System.Security.Cryptography.SHA256 h=System.Security.Cryptography.SHA256.Create();
 static MixerFn audio=delegate(IntPtr data,uint n){
    if(sum){byte[] raw=new byte[n*4];Marshal.Copy(data,raw,0,raw.Length); h.TransformBlock(raw,0,raw.Length,raw,0);}
    return n;
 };""")
    s=s.replace('int camp=int.Parse(args[3]);',"""int camp=int.Parse(args[3]);
   if(args[4]=="hash"){
       if(args[5]!="boot"){Step(900);Press(3,120);Press(0,105);Press(0,200);Step(160);}
       for(int i=0;i<38;i++){
           sum=true;
           var sig=System.Security.Cryptography.SHA256.Create();
           int sfx=0,rows=0;
           for(int j=0;j<60;j++){
               if((i==8 || i==10 || i==12) && j==0 && args[5]=="fx"){Put(0xfa22,43); Put(0xfa20,0x6a12);}
               Step(1);
               if (Word(0x7d40)!=0)sfx++;
               byte[] regs=new byte[6*12];
               Marshal.Copy(IntPtr.Add(ram,0x7d48),regs,0,regs.Length);
               sig.TransformBlock(regs,0,regs.Length,regs,0);
               if(Word(0x7d32)!=0)rows++;
           }
           sum=false;
           sig.TransformFinalBlock(new byte[0],0,0);
           h.TransformFinalBlock(new byte[0],0,0);
           Console.WriteLine(String.Join(",",i,Word(0x7d30),rows,sfx,BitConverter.ToString(sig.Hash).Replace("-",""),BitConverter.ToString(h.Hash).Replace("-","")));
           h.Initialize();
       }
       return;
   }""")
    f.write_text(s)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(exe),f],check=True)
    return exe
def music(out,cart,rom):
    from concurrent.futures import ThreadPoolExecutor
    exe=hashexe(out)
    tasks=[]
    for tag,a in [('04',cart),('05',rom)]:
        path=out/(tag+'.32x')
        path.write_bytes(injected(a))
        for region in ('US','Europe'):
            for mode in ('quiet','fx'):tasks.append((path,region,mode))
    for region in ('US','Europe'):
        for tag,a in [('04',cart),('05',rom)]:
            path=out/(tag+'boot.32x')
            path.write_bytes(a)
            tasks.append((path,region,'boot'))
    def run(task):
        path,region,mode=task
        r=subprocess.run([exe,path,region,'disabled','0','hash',mode],cwd=out,capture_output=True,check=True,timeout=140,text=True)
        a=[s.split(',') for s in r.stdout.splitlines() if s and s[0].isdigit()]
        assert len(a)==38
        (out/(path.stem+region+mode+'.json')).write_text(json.dumps(a))
        return a
    with ThreadPoolExecutor(4) as pool:
        a=list(pool.map(run,tasks))
    results={}
    for i in range(0,len(a),2):
        k,j=a[i:i+2]
        results[tasks[i][0].stem+tasks[i][1]]=dict(rows=sum(int(s[2]) for s in k),fx=sum(int(s[3]) for s in j),driver=[t for t in range(len(k)) if k[t][4]!=j[t][4]],audio=[t for t in range(len(k)) if k[t][5]!=j[t][5]])
    for k,data in results.items():
        assert data['rows']>0
        if 'boot' in k:
            assert not (data['fx'] or data['driver'] or data['audio']),k
        elif k.startswith('04'):
            assert data['fx'] and data['driver'] and data['audio'],k
        else:
            assert not data['fx'] and not data['driver'] and data['audio'],k
    (out/'results.json').write_text(json.dumps(results))
    print(results,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('old','new','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    if not __debug__:raise SystemExit('Run with assertions enabled')
    old,new=a.old.read_bytes(),a.new.read_bytes()
    assert digest(old)==CART_SHA and new[398:400]==pair.checksum(new).to_bytes(2,'big')
    a.out.mkdir()
    music(a.out.resolve(),old,new)

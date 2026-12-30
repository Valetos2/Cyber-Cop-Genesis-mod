"""Construct a private SFX-only PWM bank from the owner's 04 cartridge."""
from build_game import HERE, pair, require, digest
from pathlib import Path
from struct import pack_into
import os, subprocess, argparse
BANK_SHA='bd1ac164dc57766f5c37c5cf905bf34bd3bc489bc164da20dec6e009619c4501'
CART_SHA='5f58c9fd9d16c5a39a26546bb58b195d5f3ce8cf1c6244a096e3c8b72921263d'
from array import array
import math
def isolate(rom):
    a=bytearray(rom)
    assert a[0x1524a:0x1524e].hex()=='6100015e'
    # Prevent any music rows from playing. Only inject separate game FX commands.
    a[0x1524a:0x1524e]=bytes.fromhex('4e714e71')
    a[0x150d8:0x150da]=bytes.fromhex('4e75')
    a[0x155b2:0x155b4]=bytes.fromhex('4e75')
    pack_into('>H',a,398,pair.checksum(a))
    return a
def audioexe(out):
    from verify import compile_probe
    exe=compile_probe(out)
    f=out/'Probe.cs'
    s=f.read_text()
    s=s.replace('static MixerFn audio=delegate(IntPtr data,uint n){return n;};',"""static BinaryWriter clip;
 static MixerFn audio=delegate(IntPtr data,uint n){
    if(clip!=null){
        byte[] raw=new byte[n*4];Marshal.Copy(data,raw,0,raw.Length);
        clip.Write(raw);
    }
    return n;
 };""")
    s=s.replace('static SampleFn sample=delegate(short a,short b){};',"""static SampleFn sample=delegate(short a,short b){if(clip!=null){clip.Write(a);clip.Write(b);}};""")
    s=s.replace('if(args[4]=="lift")',"""if(args[4]=="fx"){
        Step(160);
        foreach (int id in new int[]{int.Parse(args[5])}){
            using (var stream=new BinaryWriter(File.Create("fx"+id+".pcm"))){
                clip=stream;
                if(id!=0)Put(0x7d46,id+1);
                int active=0;
                for(int j=0;j<240;j++){Step(1);if(Word(0x7d40)!=0)active++;}
                Console.WriteLine(id+" "+active+" "+Word(0x7d46)+" "+Word(0x7d40));
                clip=null;
            }
        }
     }else if(args[4]=="lift")""")
    f.write_text(s)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/platform:x86','/out:'+str(exe),f],check=True)
    return exe
def isolate_set(out,rom):
    from concurrent.futures import ThreadPoolExecutor
    exe=audioexe(out)
    (out/'silent.32x').write_bytes(isolate(rom))
    def channel(idx):
        result=subprocess.run([exe,'silent.32x','US','disabled','0','fx',str(idx)],cwd=out,check=True,timeout=140,capture_output=True,text=True)
        return next(line for line in result.stdout.splitlines() if line.startswith(str(idx)+' '))
    with ThreadPoolExecutor(4) as pool:
        report=list(pool.map(channel,[0,*range(36,52),53]))
    (out/'timing.txt').write_text('\n'.join(report))
    print(report)
def adpcm(samples):
    acc=bits=level=0
    step=128
    out=bytearray()
    for x in samples:
        error=x-level
        a=min(3,abs(error)*2//step)
        code=a|(4 if error<0 else 0)
        delta=(step*(a*2+1))>>2
        level+=-delta if error<0 else delta
        step=max(8,min(12000,step*(13,15,19,28)[a]>>4))
        acc|=code<<bits
        bits+=3
        if bits>=8:
            out.append(acc&255)
            acc>>=8
            bits-=8
    if bits:out.append(acc)
    return bytes(out)
def build_bank(fx,cart):
    raw=bytearray(20*4)
    require(not any((fx/'fx0.pcm').read_bytes()),'Non-silent control')
    lengths={int(s.split()[0]):int(s.split()[1]) for s in (fx/'timing.txt').read_text().splitlines()}
    for i in [*range(36,52),53,54,55]:
        if i in (54,55):
            start,n,hz=(0x1f9000,494,6595) if i==54 else (0x1f9200,192,9766)
            wave=[(x-256 if x>=128 else x)*60 for x in cart[start:start+n]]
            samples=[wave[t*hz//7200] for t in range(n*7200//hz)]
        else:
            chan=array('h',(fx/f'fx{i}.pcm').read_bytes())[::2]
            require(len(chan)==176400 and 0<lengths[i]<235,'Wrong FX input')
            first=next(j for j,k in enumerate(chan) if abs(k)>15)
            last=len(chan)-next(j for j,k in enumerate(chan[::-1]) if abs(k)>70)
            start=max(0,first-90)
            end=min(last+400,(lengths[i]+5)*735)
            # Windowed sinc at the output rate, with a short tail ramp.
            samples=[]
            for j in range((end-start)*7200//44100):
                at=start+j*44100/7200
                total=0.
                for k in range(int(at)-14,int(at)+16):
                    dist=(at-k)
                    if abs(dist)>15:continue
                    a=dist*math.pi*6600/44100
                    total+=chan[k]*(math.sin(a)/a if a else 1.)*(.5+.5*math.cos(math.pi*dist/15))
                samples.append(round(total*6600/44100*min(1.,(end-at)/1100)))
        pack_into('>HH',raw,4*(i-36),len(raw),len(samples))
        raw+=adpcm(samples)
    return bytes(raw)+bytes((-len(raw))%4)
def with_sound(img,bank):
    r=bytearray(img)
    require(int.from_bytes(r[0x3dc:0x3e0],'big')<=0x5100 and len(bank)<=0x8f00,'Bank overlap')
    code=pair.assemble((HERE/'pwm.s').read_text(encoding='ascii'))
    require(r[0x3eea00:0x3eea00+len(code)]==bytes.fromhex('511e')*(len(code)//2),'No room for audio')
    r[0x3eea00:0x3eea00+len(code)]=code
    for at,expected,offset in [(0x150fa,'3f003039ffff7d1c',0),(0x155b2,'4a79ffff7d2a662a',0x60),(0x1f0a10,'4a39ffff0804',0xa0)]:
        expected=bytes.fromhex(expected)
        require(r[at:at+len(expected)]==expected,'Unexpected SFX caller '+hex(at))
        r[at:at+6]=pair.jmp(0x3eea00+offset)
    r[0x3f7100:0x3f7100+len(bank)]=bank
    pack_into('>I',r,0x3dc,0x5100+len(bank))
    pack_into('>H',r,398,pair.checksum(r))
    return bytes(r)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('game04',type=Path)
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    cart=args.game04.read_bytes()
    require(__debug__ and digest(cart)==CART_SHA,'Expected 32X 04 with assertions enabled')
    out=args.folder.resolve()
    out.mkdir()
    isolate_set(out,cart)
    bank=build_bank(out,cart)
    require(digest(bank)==BANK_SHA,'Unexpected FX capture, check core and timing')
    (out/'fx05.bin').write_bytes(bank)
    print(len(bank),digest(bank))

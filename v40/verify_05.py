"""Front end, Russian cards, original credits and direct PWM audition."""
from pathlib import Path
import subprocess,os
from probe_03 import compile03,run

def compile05(out):
    exe=compile03(out)
    src=out/'Trace.cs'
    s=src.read_text().replace('if(current<=180 || (Word(0x14)==0 && current>900)){','{')
    s=s.replace('bright,agentid','bright,agentid,menurow,selected,loop,fx,fm,flag,comm')
    s=s.replace('strip[2],Word(0x2a38)));','strip[2],Word(0x2a38),Word(0x4416),Word(0x10a),Word(0x804),Word(0x7d34),Word(0x7d40),Word(0x7d46),Word(0xfa36)));')
    assert 'Word(0xfa36)' in s
    src.write_text(s)
    csc=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework/v4.0.30319/csc.exe'
    subprocess.run([csc,'/nologo','/platform:x86','/out:'+str(exe),src],check=True)
    return exe

import argparse,json
from concurrent.futures import ThreadPoolExecutor
from build import assemble,checksum,w,word,ptr,sha
from build_05 import FILES,ANCESTORS
from verify import MENU,PLAY,GO_CARD,ESCAPE,SLEEP,english,rows,video
from fx45_03 import entry
import numpy as np
import diagnostics_03 as dx
import verify_03 as prior
SETTINGS=MENU+3*'8 32;30;'+'8 1;100;snap opts;'+2*'8 32;35;'
IDS=[*range(36,52),53,54,55]

def sound_test():
    # Press the menu's right arrow and action button for each selection.
    s=SETTINGS+'set 10a 6;'
    for pos,i in enumerate(IDS,7):
        s+='9 128;60;snap snd%d;9 1;%d;'%(pos,226 if i==45 else 101)
    return s+'9 64;55;snap stopped;'

def spy(data):
    # Diagnostic image only. Mirror COMM2 just before writing it.
    r=bytearray(data)
    code,_=assemble("""
    .text
    .globl entry
entry:
    move.w d1,0xfffffa36
    move.w d1,0xa15122
    move.w (sp)+,d1
    rts
""",0x3eea90,{})
    assert r[0x3eea90:0x3eeaa0]==bytes(16) and len(code)<=16
    assert r[0x3eea3a:0x3eea40].hex()=='33c100a15122'
    r[0x3eea3a:0x3eea40]=word(0x4ef9)+ptr(0x3eea90)
    r[0x3eea90:0x3eea90+len(code)]=code
    r[398:400]=word(checksum(r))
    return r

def jobs05():
    front=SETTINGS+'8 32;33;snap d0;video d0;'
    sleep=PLAY+'set 26ba 6fb2;40;snap sleep;ram sleep;10 1;40;snap opts;video opts;'
    sleep+=2*'7 32;19;'+'30;snap d0;video d0;'
    for i in [*range(1,5),*range(3,-1,-1)]:
        key=128 if i==4 or ('snap d4;' not in front) else 64
        tag=('d' if key==128 else 'r')+str(i)
        step=f'8 {key};35;snap {tag};video {tag};'
        front+=step
        sleep+=step
    sleep+='7 32;30;snap walls;video walls;'+3*'7 128;27;'+'snap none;video none;'
    cheats=MENU+7*'7 32;27;'+'snap cheats;7 1;90;snap list;ram list;video list;'
    cards=GO_CARD+';'.join('snap agent%d;video agent%d;8 1;145'%(i,i) for i in range(6))
    credits=PLAY+ESCAPE.split('1130;')[0]+'1030;snap start;'+''.join(f'235;snap cr{i};video cr{i};' for i in range(10))
    return dict(front=front,pause=sleep,cheats=cheats,cards=cards,credits=credits)

def collect05(out,workers):
    cart=out/FILES[1][2]
    diag=out/'audition-test.32x'
    diag.write_bytes(spy(cart.read_bytes()))
    jobs=[]
    for i,(_,_,file) in enumerate(FILES):
        for name,script in jobs05().items():
            jobs.append((out/file,f'new{i}_{name}',script,'US'))
    for region in ('US','Europe'):
        for rom,label in [(cart,'audition'),(diag,'spy')]:
            jobs.append((rom,label+region,sound_test(),region))
    def one(spec):
        path,key,script,region=spec
        if not (out/key/'complete').exists():
            d=run(out,path,key,script,region)
            (d/'complete').write_text(sha(path.read_bytes()))
    with ThreadPoolExecutor(workers) as pool:list(pool.map(one,jobs))

def extra05(workspace,out,workers):
    # Include the released 04 as a pixel reference, including its whole credit roll.
    jobs=[]
    pages=jobs05()
    pages['sleepcheats']=PLAY+SLEEP.split('snap o12;')[0]+'snap cheats;video cheats;'
    for i,(before,_,name) in enumerate(FILES):
        for task in ('cards','credits','sleepcheats'):
            for rev,cart in ((4,workspace/before),(5,out/name)):
                if rev==5 and task!='sleepcheats':continue
                jobs.append((cart,f'cmp{rev}_{i}_{task}',pages[task],'US'))
        # The English graphics must remain untouched, including the pad cursor.
        for task in ('front','pause','cards','cheats','sleepcheats'):
            for rev,cart in ((4,workspace/before),(5,out/name)):
                jobs.append((cart,f'en{rev}_{i}_{task}',english(pages[task]),'US'))
    for region in ('US','Europe'):
        sample=SETTINGS+'set 10a f;9 128;60;9 1;28;9 64;54;9 128;45;9 1;32;9 1;20;'
        # ID 45 is 3.25s. Test three quick requests and a cancel.
        jobs.append((out/'audition-test.32x','cancel'+region,sample+'9 128;70;',region))
        jobs.append((out/FILES[0][2],'stock'+region,sound_test(),region))
    def one(spec):
        path,key,script,region=spec
        if not (out/key/'complete').exists():
            d=run(out,path,key,script,region)
            (d/'complete').write_text(sha(path.read_bytes()))
    with ThreadPoolExecutor(workers) as pool:list(pool.map(one,jobs))

def check05(workspace,out):
    import itertools
    def pix(folder,n):
        return np.frombuffer(video(out/folder,n),'<u2').reshape((224,320))
    report=dict(english_frames=0,retina=[],credits=0,dither={},audio={})
    for i,(before,expected,name) in enumerate(FILES):
        old=(workspace/before).read_bytes()
        new=(out/name).read_bytes()
        assert sha(old)==expected and w(new,398)==checksum(new)
        for task in ('front','pause','cards','cheats','sleepcheats'):
            a,b=(out/f'en{v}_{i}_{task}' for v in (4,5))
            assert (a/'complete').read_text()==expected and (b/'complete').read_text()==sha(new)
            for p in a.glob('*.rgb565'):
                assert p.read_bytes()==(b/p.name).read_bytes()
                report['english_frames']+=1
        for j in range(6):
            a=pix(f'cmp4_{i}_cards',f'agent{j}')
            b=pix(f'new{i}_cards',f'agent{j}')
            target=a.copy()
            target[52:57,142:157]=a[52:57,143:158]
            assert np.array_equal(b,target) and int(np.sum(a!=b))==32
            assert np.all(b[52:57,156:158]==b[52,138])
            report['retina'].append(int(np.sum(a!=b)))
        for j in range(10):
            assert np.array_equal(pix(f'cmp4_{i}_credits',f'cr{j}'),pix(f'new{i}_credits',f'cr{j}'))
            report['credits']+=1
        # The two menus use independent fonts and coordinates. Only OFF
        # shifts its white glyphs vertically, as with other Russian labels.
        modes=[]
        for key in ('d0','d1','d2','d3','d4','r3','r2','r1','r0'):
            a=pix(f'new{i}_front',key)[80:88,208:240]==0xef7d
            b=pix(f'new{i}_pause',key)[40:48,208:240]==0xef7d
            if key[1]=='0':a=np.roll(a,-1,axis=0)
            assert np.array_equal(a,b) and a.any()
            assert a[:,24:].any()==(key[1]=='0')
            modes.append(sha(a.tobytes()))
        assert len(set(modes))==5 and modes==modes[::-1]
        report['dither'][name]=modes
        for key in ('opts','d0','d1','d4','walls','none'):
            p=pix(f'new{i}_pause',key)
            for y in range(16,89,12):
                assert np.any(p[y:y+8,72:80]) and np.any(p[y:y+8,208:216])
                assert not np.any(p[y:y+8,200:208])
            assert not np.any(p[16:96,240:244])
        a=pix(f'cmp4_{i}_sleepcheats','cheats')
        b=pix(f'cmp5_{i}_sleepcheats','cheats')
        expected=a.copy()
        for j in range(5):
            y=24+16*j
            x=72+8*len('БЕСК.' if j<4 else 'АВТОМАТИЧ.')
            expected[y:y+8,x:200]=a[y:y+8,x+8:208]
        assert np.array_equal(b,expected) and np.any(a!=b)
        if i==0:
            assert new[0xf6360:0xf63bc]==old[0xf6360:0xf63bc]
            assert new[0x15000:0x16000]==old[0x15000:0x16000]
            continue
        base=(workspace/ANCESTORS[1][0]).read_bytes()
        assert sha(base)==ANCESTORS[1][1]
        step,n,d=entry(base[0x3f7100:],18,False)
        assert entry(new[0x3f7100:],18,True)==(step,n,d)
        pos=0x3f7100+(w(new,0x3f7100+4*18)&~7)
        assert old[0x3f7100:pos]==new[0x3f7100:pos]
        assert old[pos+len(step):]==new[pos+len(step):]
        assert new[0xf6380:0xf63b0]==old[0xf6380:0xf63b0]
        report['step']=dict(count=n,repeat=d,bytes=len(step),sha256=sha(step),rest_identical=True)

    for region in ('US','Europe'):
        full,mirror,stock=[rows(out/(s+region)) for s in ('audition','spy','stock')]
        assert (out/('audition'+region)/'complete').read_text()==sha(new)
        assert (out/('spy'+region)/'complete').read_text()==sha(spy(new))
        assert [x['peak'] for x in full]==[x['peak'] for x in mirror]
        assert len(full)==len(mirror)==len(stock)==4892
        report['audio'][region]={}
        at=1302
        for j,ident in enumerate(IDS,7):
            end=at+69+(235 if ident==45 else 110)
            section=mirror[at+69:end]
            native=stock[at+69:end]
            peak=max(x['peak'] for x in section)
            assert section[-1]['selected']==native[-1]['selected']==j
            assert (section[-1]['comm']&255)==ident and 1000<peak<16384
            assert not any(x['fx'] or x['fm'] for x in section)
            assert max(x['fx'] for x in native)==(ident if j<24 else 0)
            assert (max(x['peak'] for x in section[-10:])>100)==(ident==55)
            report['audio'][region][j]=dict(id=ident,peak=peak)
            at=end
        assert (mirror[-1]['comm']&255)==56 and max(x['peak'] for x in mirror[-20:])==0
        test=rows(out/('cancel'+region))[1302:]
        changes=[(k&255,list(g)) for k,g in itertools.groupby(test,lambda r:r['comm'])]
        assert [i for i,z in changes]==[0,45,56,45,45,56]
        for k,g in changes:
            if k==56:assert max(x['peak'] for x in g[-10:])==0
            if k==45:assert max(x['peak'] for x in g)>1000
    assert report['english_frames']==78
    (out/'delta.json').write_text(json.dumps(report,indent=2))
    print('PASS 12 cards, 20 credit captures, 78 English frames, cheats, 5 modes, 2 regions, 19 previews, step and stop')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--previous',type=Path)
    p.add_argument('--workers',type=int,default=5)
    p.add_argument('--check-only',action='store_true')
    a=p.parse_args()
    prior.FILES=prior.previous.FILES=dx.FILES=FILES
    prior.previous.v1.compile_probe=compile05
    if not a.check_only:
        compile05(a.out)
        collect05(a.out,a.workers)
        extra05(a.workspace,a.out,a.workers)
        prior.previous.collect(a.out,a.workers)
        prior.additional(a.out,a.workers)
        prior.diagnostics(a.out)
        dx.all_effects(a.out)
    prior.previous.check(a.out)
    prior.check(a.out,a.previous,even_offset=-8)
    check05(a.workspace,a.out)

"""Paired 40t03/04 PicoDrive frame checks plus the shared regression suite."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse,json
import numpy as np
from build import sha,checksum,w
from build_04 import FILES,NAMES
from probe_03 import run
from verify import PLAY,english,cases,video
import verify_03 as prior
import diagnostics_03 as dx

def scripts():
    names=cases()['items'][0]+';'
    for i,addr,qty in ((0,0x2a2e,[127,100,99,10,9,0]),(18,0x272e,[3,0]),(20,0x272c,[3,2,1,0])):
        names+=f'set 21ba {i:x};set 138 ff00;'
        for n in qty:
            names+=f'set {addr:x} {n:x};12;video q{i}_{n};'
    names+='135;video blank'
    lift=(PLAY+'set 200 0;set 26bc e0;set 26b8 0;set 26ba 8c78;78;set 26ea ff;70;')
    for k in range(0,15,2):
        tag='p'+str(k)
        lift+=f'set 218e {k:x};set 2190 {k:x};set 2700 ff00;38;snap {tag};video {tag};'
    deep=lift.split('set 218e')[0]
    for k in range(16,28,2):
        tag='p'+str(k)
        deep+=f'set 218e {k:x};set 2190 {k:x};set 2700 ff00;38;snap {tag};video {tag};'
    return dict(hud=names,lift=lift,deep=deep)

def paired(workspace,out,workers,check_only=False):
    jobs=[]
    for i,(before,_,name) in enumerate(FILES):
        for version,rom in ((3,workspace/before),(4,out/name)):
            for region in ('US','Europe'):
                for lang in ('ru','en'):
                    for task,script in scripts().items():
                        key=f'pair_{i}_{version}_{region}_{lang}_{task}'
                        jobs.append((rom,key,script if lang=='ru' else english(script),region))
    def one(job):
        cart,key,script,region=job
        done=out/key/'complete'
        if not done.exists():
            if check_only:raise FileNotFoundError(done)
            run(out,cart,key,script,region)
            done.write_text(sha(cart.read_bytes()))
        assert done.read_text()==sha(cart.read_bytes())
        assert (out/key/'input.txt').read_text()==script.replace(';','\n')
    with ThreadPoolExecutor(workers) as pool:list(pool.map(one,jobs))

def compare(workspace,out):
    info={}
    for i,(before,expected,name) in enumerate(FILES):
        assert sha((workspace/before).read_bytes())==expected
        img=(out/name).read_bytes()
        assert checksum(img)==w(img,398)
        widths=[len(img[p:p+12].strip()) for p in range(NAMES,NAMES+35*12,12)]
        even=[j for j,n in enumerate(widths) if n%2==0]
        assert len(even)==19 and widths[20]==8
        for region in ('US','Europe'):
            def frame(version,lang,task,stem):
                d=out/f'pair_{i}_{version}_{region}_{lang}_{task}'
                return np.frombuffer(video(d,stem),'<u2').reshape(224,320)
            for lang in ('ru','en'):
                def line(v,n):return frame(v,lang,'hud',n)[144:152]
                bg=line(4,'clear')
                assert np.array_equal(bg,line(3,'clear'))
                for n in ('cleared','blank'):
                    assert np.array_equal(bg[:,120:256],line(4,n)[:,120:256])
                def match(j,n):
                    a,b=line(3,n),line(4,n)
                    target=a.copy()
                    if lang=='ru' and j in even:
                        target[:,120:248]=a[:,128:256]
                        target[:,248:256]=bg[:,248:256]
                        assert not np.array_equal(a,b)
                    assert np.array_equal(target,b),(i,region,lang,n)
                    if lang=='ru':
                        positions=np.nonzero(b[:,120:256]!=bg[:,120:256])[1]+120
                        assert min(positions)==176-8*(widths[j]//2),(i,j,n)
                    return b
                for j in range(35):match(j,'n'+str(j))
                for j,values in ((0,[127,100,99,10,9,0]),(18,[3,0]),(20,[3,2,1,0])):
                    for qty in values:
                        b=match(j,f'q{j}_{qty}')
                        if lang=='ru':
                            x=176-8*(widths[j]//2)
                            end=x+8*widths[j]
                            assert np.array_equal(b[:,x:end],line(4,'n'+str(j))[:,x:end])
                            right=end+8+8*len(str(qty))
                            assert not np.array_equal(b[:,right-8:right],bg[:,right-8:right])
                            assert np.array_equal(b[:,right:256],bg[:,right:256])
                for k in range(0,28,2):
                    task='lift' if k<16 else 'deep'
                    def pic(v,code):return frame(v,code,task,'p'+str(k))
                    a,b=pic(3,lang),pic(4,lang)
                    diff=a!=b
                    if lang=='en' or k<12:
                        assert not np.any(diff)
                    else:
                        assert int(diff.sum())==53
                        mask=np.zeros_like(diff)
                        for x,y in [(96,28),(192,27)]:
                            mask[y:y+11,x:x+8]=True
                            assert np.any(diff[y:y+11,x:x+8])
                        assert not np.any(diff&~mask)
                        assert np.array_equal(b[mask],pic(4,'en')[mask])
                info[f'{name}_{region}_{lang}']=dict(shifted=even if lang=='ru' else [],
                    hud=35,readings=12,blank=2,lift=14,lower=8)
    return info

def sound(workspace,out):
    from build_04 import OLD
    from fx45_03 import KEEP,entry,decode
    import struct
    v2=(workspace/OLD[1][0]).read_bytes()
    assert sha(v2)==OLD[1][1]
    bank2=v2[0x3f7100:]
    bank3=(workspace/FILES[1][0]).read_bytes()[0x3f7100:]
    bank4=(out/FILES[1][2]).read_bytes()[0x3f7100:]
    for j in range(20):
        if j not in (9,16):assert entry(bank4,j,True)==entry(bank3,j,True)
    def wave(bank,j):
        raw,n,d=entry(bank,j,bank is not bank2)
        return np.repeat(np.array(decode(raw,n))/512.,d)
    # Independent readback from the final image, including the tail.
    tag,n=struct.unpack_from('>HH',bank4,9*4)
    start=tag&~7
    assert (tag&7,n)==(2,23423)
    samples=decode(bank4[start:],KEEP)
    p=start+KEEP*3//8
    while len(samples)<n:
        code=bank4[p]
        p+=1
        samples.extend([samples[-1]+(0,1,-2,-1)[code>>6]]*(1+(code&63)))
    assert np.array_equal(np.repeat(np.array(samples)/512.,3),wave(bank2,9))
    assert p-start==3935
    def spectrum(s):
        win=np.hanning(len(s))
        return 2*abs(np.fft.rfft(s*win))/sum(win)
    def peaks(bank):
        fft=spectrum(wave(bank,9)[5400:10800])
        return [float(20*np.log10(fft[f//4])) for f in (1240,2360)]
    a,b=wave(bank2,18),wave(bank3,18)
    assert len(a)==len(b)==1617
    f=np.fft.rfftfreq(len(a),1/21600)
    band=(f>=2300)&(f<3000)
    rms=[float(10*np.log10(np.mean(s*s))) for s in (a,b)]
    power=[sum(spectrum(s)[band]**2) for s in (a,b)]
    return dict(id45=dict(exact_samples=n,periods=3*n,bytes=p-start,other_effects_unchanged=18,
                    hz=[1240,2360],t02_dbfs=peaks(bank2),t03_dbfs=peaks(bank3)),
                step=dict(periods=len(a),rms_dbfs=rms,correlation=float(np.corrcoef(a,b)[0,1]),
                    change_2300_3000_db=float(10*np.log10(power[1]/power[0]))))

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--previous',type=Path,help='Optional 40t02 captures for the ending checks')
    p.add_argument('--workers',type=int,default=5)
    p.add_argument('--check-only',action='store_true')
    a=p.parse_args()
    prior.FILES=prior.previous.FILES=dx.FILES=FILES
    prior.previous.v1.compile_probe=prior.compile03
    if not a.check_only:
        prior.previous.collect(a.out,a.workers)
        prior.additional(a.out,a.workers)
        prior.diagnostics(a.out)
        dx.all_effects(a.out)
    prior.previous.check(a.out)
    prior.check(a.out,a.previous,even_offset=-8)
    paired(a.workspace,a.out,a.workers,a.check_only)
    report=dict(pairs=compare(a.workspace,a.out),audio=sound(a.workspace,a.out))
    (a.out/'delta.json').write_text(json.dumps(report,indent=2))
    print('PASS paired frames, counters, both L glyphs and lossless 45',report['audio'])

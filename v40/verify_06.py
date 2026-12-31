"""Verify 40t06 sound, both local mouse labels and lossless 32X artwork."""
import argparse,itertools,json,struct,subprocess,sys,zlib
from pathlib import Path
import numpy as np
from build import w,l,sha,checksum
from build_06 import FILES
from packing import unpack_stream,compress
from sound_06 import A,B,IDS,APPROVED,previous,graphics,LOADER
from verify import rows,video
from probe_06 import extra06
import verify_05 as prev

def pixels(path):
    # The GX probe saves one IDAT chunk with no PNG filters.
    data=path.read_bytes()
    pos=data.index(b'IDAT')
    raw=zlib.decompress(data[pos+4:pos+4+l(data,pos-4)])
    rgb=np.frombuffer(raw,'u1').reshape(224,961)
    assert not rgb[:,0].any()
    return rgb[:,1:].reshape(224,320,3)

def check_mouse(out):
    stats={}
    for path in (out/'gx05',out/'gx'):
        info=json.loads((path/'gx.json').read_bytes())
        assert info['sha']==(FILES[0][1] if path.name=='gx05' else sha((out/FILES[0][2]).read_bytes()))
        assert info['switches']==284 and info['ordered']==204
    for name,x,y in [('settings',72,160),('sleep',88,104)]:
        a,b=[pixels(out/p/(name+'.png')) for p in ('gx05','gx')]
        mask=np.any(a!=b,axis=2)
        assert mask.sum()==mask[y:y+8,x:x+16].sum()==50
        fg=a[y:y+8,x:x+16,0]>210
        new=b[y:y+8,x:x+16,0]>210
        assert fg[:,0].any() and not fg[:,15].any() and np.array_equal(new,np.roll(fg,1,axis=1))
        assert not new[:,0].any()
        stats[name]=dict(changed=int(mask.sum()),start=x,first_row=y)
    return stats

def check_artwork(out,old,cart):
    root=out/'compare'
    for p,n in graphics(old):
        assert unpack_stream(cart[p:p+n])==old[p:p+n]
    for j in range(12):
        rel=(w(old,0x519ac+j*2)&0x7ff)*32
        a,b=(l(image,0x3ef8ac)+rel for image in (old,cart))
        assert old[a:a+32]==cart[b:b+32]
    results={}
    for lang in ('ru','en'):
        for name in ('front','pause','cards','shop'):
            a,b=(root/f'{lang}{i}_{name}' for i in [5,6])
            assert (a/'complete').read_text()==sha(old) and (b/'complete').read_text()==sha(cart)
            stats=[]
            if name=='cards':
                # Different DMA latency can change the animated head's phase.
                # Require pixel identity outside the head AND a full-frame match
                # for each of the six agents within a short animation sample.
                for j in range(6):
                    seq=[]
                    for d in (a,b):
                        seq.append([np.frombuffer(video(d,f'a{j}_{k}'),'<u2').reshape(224,320) for k in range(10)])
                    for x,y in zip(*seq):
                        diff=x!=y
                        assert diff.sum()==diff[12:80,28:96].sum()
                    matched=len(set(x.tobytes() for x in seq[0])&set(y.tobytes() for y in seq[1]))
                    assert matched
                    stats.append(matched)
            else:
                files=list(a.glob('*.rgb565'))
                assert files and all(p.read_bytes()==(b/p.name).read_bytes() for p in files),name
                stats=len(files)
            results[lang+'_'+name]=stats
    for test,base,count in [('fullshop','allitems',47),('qrEN','qren',2)]:
        files=list((root/test).glob('*.rgb565'))
        assert len(files)==count and all(p.read_bytes()==(out/base/p.name).read_bytes() for p in files)
        results[test]=count
    return results

def check_memory(out,old,cart,meta):
    ram=bytearray(0x40000)
    ram[:0xe000]=cart[0x3f2000:]
    a,b=meta['sizes']
    segments=bytearray()
    for p,k,n in meta['parts']:
        assert 0xe000<=k<k+n<=A+a or B<=k<k+n<=B+b
        ram[k:k+n]=cart[p:p+n]
        segments+=struct.pack('>III',0x22000000+p,0x26000000+k,n//4)
    assert cart[LOADER:LOADER+meta['loader']].endswith(segments+bytes(4))
    bank=bytes(ram[A:A+a]+ram[B:B+b])
    assert sha(bank)==meta['audio_sha']
    assert ram[A+16*8:A+17*8]==bytes(8)
    for i in IDS:
        addr,n,hold=struct.unpack_from('>IHH',ram,A+(i-36)*8)
        m=meta['clips'][str(i)]
        start=addr-0x6000000
        data=ram[start:start+m['length']]
        assert sha(data)==m['sha256']
        raw,count,div=previous(old,i)
        assert count*div==n*(hold+1)
        if i in APPROVED:
            assert raw==data and hold+1==div
        else:
            assert hold==0 and raw!=data and len(data)==(n*3+7)//8
    # PicoDrive x86 serializes SDRAM in host word order.
    def host(data):return np.frombuffer(data,'>u2').byteswap().tobytes()
    counts=0
    for d in (out/'compare').iterdir():
        if not d.name.startswith(('en6_','ru6_','clips6','cancel','reset','fullshop','drc','qrEN')):continue
        state=(d/'end.state').read_bytes()
        p=state.index(host(ram[A:A+64]))-A
        for offset,size in [(A,a),(B,b)]:
            assert state[p+offset:p+offset+size]==host(ram[offset:offset+size]),d
        counts+=1
    assert counts==17
    return dict(snapshots=counts,bank=len(bank),pcm16=2*sum(v['samples'] for v in meta['clips'].values()),
                game_pack=len(compress(bank)),zlib=len(zlib.compress(bank,9)))

def spectrum(signal):
    f=np.fft.rfftfreq(len(signal),1/44100)
    power=abs(np.fft.rfft(signal))**2
    return [round(float(10*np.log10(power[(f>=a)&(f<b)].sum()/power.sum())),2)
            for a,b in [(2700,4000),(4000,6000),(6000,9500)]]

def check_sound(out,cart):
    root=out/'compare'
    samples=[np.fromfile(root/f'clips{v}/fx.pcm','<i2').reshape(-1,2) for v in (5,6)]
    assert all(len(x)==3521*735 for x in samples)
    stats={}
    for region in ('US','Europe'):
        full,mirror,stock=rows(out/('audition'+region)),rows(out/('spy'+region)),rows(root/('stock'+region))
        assert (out/('audition'+region)/'complete').read_text()==sha(cart)
        assert (out/('spy'+region)/'complete').read_text()==sha(prev.spy(cart))
        assert [x['peak'] for x in full]==[x['peak'] for x in mirror]
        assert len(full)==len(mirror)==len(stock)==4892
        if region=='US':
            assert [x['peak'] for x in full]==[x['peak'] for x in rows(root/'clips6')]
            assert not any(x['peak'] for x in full[1350:1371])
        drc=rows(root/('drc'+region))
        assert len(drc)==len(full)
        assert video(root/('reset'+region),'reset')==video(out/'new1_front','select')
        at=1302
        for no,i in enumerate(IDS,7):
            start=at+69
            end=start+(235 if i==45 else 110)
            section=mirror[start:end]
            native=stock[start:end]
            peak=max(x['peak'] for x in section)
            assert section[-1]['selected']==native[-1]['selected']==no
            assert section[-1]['comm']&255==i and 1000<peak<16384
            assert not any(x['fx'] or x['fm'] for x in section)
            assert max(x['fx'] for x in native)==(i if no<24 else 0)
            assert (max(x['peak'] for x in section[-10:])>100)==(i==55)
            s=stats.setdefault(no,dict(id=i))
            s[region]=peak
            fast=drc[start:end]
            assert fast[-1]['selected']==no and max(x['peak'] for x in fast)>1000
            assert abs(max(x['peak'] for x in fast)-peak)<4
            assert (max(x['peak'] for x in fast[-10:])>100)==(i==55)
            if region=='US':
                j,k=(start-1371)*735,(end-1371)*735
                x,y=[t[j:k] for t in samples]
                assert np.array_equal(x,y)==(i in APPROVED)
                s.update(offset=j,count=k-j,same=i in APPROVED,before=spectrum(x[:,0]),after=spectrum(y[:,0]))
            at=end
        assert mirror[-1]['comm']&255==56 and max(x['peak'] for x in mirror[-20:])==0
        test=rows(root/('cancel'+region))[1302:]
        changes=[(k&255,list(g)) for k,g in itertools.groupby(test,lambda r:r['comm'])]
        assert [i for i,z in changes]==[0,45,56,45,45,56]
        for k,g in changes:
            if k==56:assert max(x['peak'] for x in g[-10:])==0
            if k==45:assert max(x['peak'] for x in g)>1000
    return stats

def check06(workspace,out):
    for platform,(before,digest,name) in enumerate(FILES):
        old=(workspace/before).read_bytes()
        cart=(out/name).read_bytes()
        info=json.loads((out/name).with_suffix('.json').read_bytes())
        assert digest==sha(old) and sha(cart)==info['sha256'] and checksum(cart)==w(cart,398)
        assert len(cart)==len(old)==0x400000
        assert cart[0xf6360:0xf63bc]==old[0xf6360:0xf63bc]
        assert cart[0x15000:0x16000]==old[0x15000:0x16000]
        if platform:
            result=dict(memory=check_memory(out,old,cart,info['audio']),audio=check_sound(out,cart),
                        graphics=check_artwork(out,old,cart),mouse=check_mouse(out))
    (out/'delta.json').write_text(json.dumps(result,indent=2))
    print('PASS 19 FX, 5 identical previews, 17 SDRAM snapshots, 8 graphics blocks, shop, 12 cards and 2 mouse labels')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    arg=argparse.ArgumentParser()
    arg.add_argument('workspace',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--previous',type=Path)
    arg.add_argument('--gx',type=Path)
    arg.add_argument('--workers',type=int,default=5)
    arg.add_argument('--check-only',action='store_true')
    a=arg.parse_args()
    prev.FILES=prev.prior.FILES=prev.prior.previous.FILES=prev.dx.FILES=FILES
    prev.prior.previous.v1.compile_probe=prev.compile05
    if not a.check_only:
        if not a.gx:arg.error('--gx is required to collect mouse frames')
        prev.compile05(a.out)
        prev.collect05(a.out,a.workers)
        extra06(a.workspace,a.out,a.workers)
        prev.prior.previous.collect(a.out,a.workers)
        prev.prior.additional(a.out,a.workers)
        prev.prior.diagnostics(a.out)
        prev.dx.all_effects(a.out)
        for label,cart in [('gx05',a.workspace/FILES[0][0]),('gx',a.out/FILES[0][2])]:
            subprocess.run([sys.executable,'-B',Path(__file__).with_name('gx_03.py'),cart,a.gx,a.out/label],check=True)
    prev.prior.previous.check(a.out)
    prev.prior.check(a.out,a.previous,even_offset=-8)
    check06(a.workspace,a.out)

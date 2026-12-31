"""Verify every compressed symbol, PCM sample and live PWM preview for 40t07."""
from pathlib import Path
import argparse,itertools,json,struct
import numpy as np
from build import sha,checksum,l,w
from build_07 import BASE,NAME,SHA06,clip06,read_bank
from sound_03 import sources
from sound_06 import IDS,render,previous
from sound_07 import A,B,PACKED,pcm8
from fx45_03 import decode
from verify import rows,video
from probe_07 import collect

def unpack_eye(data,n):
    codes=iter(t for value in data for t in (value&15,value>>4))
    level=0
    q=[]
    for _ in range(n):
        k=next(codes)
        if k<11:level+=k-5
        elif k==15:
            level=next(codes)+16*next(codes)
            if level>=128:level-=256
        else:
            d=(k-11)*16+next(codes)
            level+=d-37+(11 if d>=32 else 0)
        assert -128<=level<128
        q.append(level)
    assert list(codes) in ([],[0])
    return np.array(q,'i1')

def unpack_rans(data,n):
    state=l(data,64)
    tail=iter(data[68:])
    ctx=prev=0
    out=[]
    for _ in range(n):
        cdf=list(data[ctx*8:ctx*8+8])+[256]
        assert cdf[0]==0 and all(a<b for a,b in zip(cdf,cdf[1:]))
        high,low=divmod(state,256)
        ctx=next(j for j in range(8) if cdf[j]<=low<cdf[j+1])
        state=high*(cdf[ctx+1]-cdf[ctx])+low-cdf[ctx]
        if state<1<<23:state=state*256+next(tail)
        prev=ctx^(prev&4)
        out.append(prev)
    assert state==1<<23 and next(tail,None) is None
    bits=np.unpackbits(np.array(out,'u1')[:,None],axis=1,bitorder='little')[:,:3]
    return np.packbits(bits.ravel(),bitorder='little').tobytes()

def snr(x,estimate):
    error=x-estimate
    return round(float(10*np.log10((x@x)/(error@error))),3)

def check(workspace,out,folder):
    cart=(out/NAME).read_bytes()
    meta=json.loads((out/NAME).with_suffix('.json').read_bytes())
    assert len(cart)==0x400000 and sha(cart)==meta['sha256'] and checksum(cart)==w(cart,398)
    v5=(workspace/BASE[1][0]).read_bytes()
    v6=(workspace/BASE[1][2]).read_bytes()
    assert sha(v5)==BASE[1][1] and sha(v6)==SHA06
    ref,regions=read_bank(v6)
    ram,parts=read_bank(cart)
    assert len(parts)<=len(regions) and cart[0x200000:0x220000]==v6[0x200000:0x220000]
    # Check every byte outside the header, version, SH-2 sound code,
    # secondary copy list and old sound spans.
    same=bytearray(cart)
    for p,q in ([(0x120,0x180),(398,400),(0x1f98ce,0x1f98d3),(0x3f2304,0x3f2308),
                 (0x3f4f30,0x3f4f30+108),(0x3f6d10,0x400000)]+[(s,s+n) for s,d,n in regions]):
        same[p:q]=v6[p:q]
    assert same==v6
    a,b=meta['sizes']
    assert sha(ram[A:A+a]+ram[B:B+b])==meta['audio_sha']
    report=dict(preserved=[],packed={},regions={})
    for i in IDS:
        addr,n,hold=struct.unpack_from('>IHH',ram,A+(i-36)*8)
        m=meta['clips'][str(i)]
        pos=addr-0x6000000
        data=bytes(ram[pos:pos+m['length']])
        assert sha(data)==m['sha256']
        raw,count,div=clip06(ref,i)
        assert count*div==n*(hold+1)
        if i==55:
            assert (data,n,hold+1)==previous(v5,i)==(data,212,2)
            report['loop']=dict(sha256=sha(data),periods=424)
        elif i==47:
            x=render(v6,sources(folder),i,n)
            q=unpack_eye(data,n)
            assert hold==0 and np.array_equal(q,pcm8(x))
            report['eye']=dict(sha256=sha(q.tobytes()),before=snr(x,64.*np.array(decode(raw,n))),
                               tpdf=snr(x,64.*q),rounding=snr(x,64.*np.rint(x/64)))
        else:
            if i in PACKED:
                report['packed'][i]=dict(saved=((len(raw)+3)&~3)-((len(data)+3)&~3),samples=n)
                data=unpack_rans(data,n)
            assert (data,n,hold+1)==(raw,count,div)
            report['preserved'].append(i)
    assert len(report['preserved'])==17
    root=out/'probe'
    for region,frame in [('US',735),('Europe',882)]:
        def path(tag):return root/(tag+region)
        def recording(tag):
            d=np.fromfile(path(tag)/'fx.pcm','<i2').reshape(-1,2)
            assert np.array_equal(d[:,0],d[:,1])
            return d[:,0].astype(float)
        for tag,digest in [('05',sha(v5)),('06',SHA06),('07',sha(cart)),('robot05',sha(v5)),
                           ('robot07',sha(cart)),('drc',sha(cart)),('reset',sha(cart))]:
            assert (path(tag)/'complete').read_text()==digest
        for tag in ('07','burst','robot07','spy','reset','drc'):
            state=(path(tag)/'end.state').read_bytes()
            def host(data):return np.frombuffer(data,'>u2').byteswap().tobytes()
            p=state.index(host(ram[A:A+64]))-A
            for addr,n in [(A,a),(B,b)]:
                assert state[p+addr:p+addr+n]==host(ram[addr:addr+n])
        assert video(path('reset'),'reset')==video(path('07'),'select')
        robot=recording('robot07')
        assert np.array_equal(robot,recording('robot05')) and np.max(abs(robot))>1000
        assert np.max(abs(robot[-10*frame:]))==0
        full,mirror,fast=[rows(path(tag)) for tag in ('07','spy','drc')]
        assert len(full)==len(mirror)==len(fast)==4892
        assert not any(t['peak'] for t in full[:180]+full[1350:1371]+full[-20:])
        assert [x['peak'] for x in full]==[x['peak'] for x in mirror]
        clips={j:recording(j) for j in ('05','06','07')}
        assert all(len(s)==3521*frame for s in clips.values())
        stats=report['regions'][region]=dict(robot_equal=len(robot),fx={})
        start=1371
        for no,i in enumerate(IDS,7):
            end=start+(235 if i==45 else 110)
            section=mirror[start:end]
            peak=max(x['peak'] for x in section)
            assert section[-1]['selected']==no and section[-1]['comm']&255==i
            assert not any(x['fx'] or x['fm'] for x in section)
            assert max(x['peak'] for x in fast[start:end])==peak and 1000<peak<16384
            assert (max(x['peak'] for x in section[-10:])>100)==(i==55)
            j,k=(start-1371)*frame,(end-1371)*frame
            x,y=clips['05' if i==55 else '06'][j:k],clips['07'][j:k]
            delta=abs(x-y)
            if i not in (47,55):assert np.max(delta)<=1
            if i==47:assert np.std(delta)>100
            stats['fx'][no]=dict(id=i,peak=peak,offset=j,count=k-j,changed=int(np.count_nonzero(delta)),
                                  maxdiff=int(np.max(delta)))
            start=end+69
        test=rows(path('burst'))[1302:]
        changes=[(k&255,list(g)) for k,g in itertools.groupby(test,lambda r:r['comm'])]
        assert [i for i,g in changes]==[0,47,47,56,55,56]
        for i,g in changes:
            if i==56:assert not any(x['peak'] for x in g[-10:])
            if i in (47,55):assert max(x['peak'] for x in g)>1000
        assert (out/'live'/NAME).read_bytes()==cart
        play=rows(out/'live'/('all'+region))
        for i in reversed([*IDS,56]):
            n=245 if i==45 else 120
            part=play[-n:]
            play=play[:-n]
            assert all(t['view']==0x2106 for t in part)
            assert i==56 or 1000<max(t['peak'] for t in part)<16384
            assert (max(t['peak'] for t in part[-15:])>100)==(i==55)
    (out/'checks07.json').write_text(json.dumps(report,indent=2))
    print('PASS 17 unchanged streams, 3 lossless rANS clips, eye',report['eye'])
    print('PASS 12 SDRAM images, 19 previews per region, gameplay commands, isolated robot, reset, restart and stop')

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    arg=argparse.ArgumentParser()
    arg.add_argument('workspace',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--effects',type=Path)
    arg.add_argument('--check-only',action='store_true')
    arg.add_argument('--workers',type=int,default=5)
    a=arg.parse_args()
    if not a.check_only:collect(a.workspace,a.out,a.workers)
    check(a.workspace,a.out,a.effects or a.workspace/'private/mars_game05/recapture')

"""Match the displayed bank (not the in-progress SH-2 counter) to the MD target."""
from pathlib import Path
import argparse, csv
from collections import Counter
from hashlib import sha256
from struct import unpack

def load(path,full=False):
    with path.open('rb') as f:
        while header:=f.read(8):
            x,z,a,n=unpack('>4H',header)
            f.read(n*8)
            walls,depth=f.read(24576),f.read(192)
            yield (x,z,a),(f.read(24576) if full else walls),depth

def check(trace,video,reference,hz=60,strict=True,full=False):
    ref=list(load(reference,full))
    frames=[]
    errors={}
    counters=Counter()
    overflows=0
    prev=-1
    wrong_depth={}
    with trace.open() as inp, video.open('rb') as src, video.with_name('depth.bin').open('rb') as depths:
        for i,line in enumerate(csv.DictReader(inp)):
            r={k:int(v) for k,v in line.items()}
            pixels=src.read(24576)
            strip=depths.read(192)
            assert len(pixels)==24576 and len(strip)==192
            if r['marker']!=0x4303:continue
            if prev==r['shown']:
                assert r['bank']==frames[-1][1] and last==pixels
                continue
            if frames:
                assert r['shown']==(prev+1)&65535 and r['bank']!=frames[-1][1]
            prev=r['shown']
            j=r['step']
            pose,target,z=ref[j]
            assert pose==(r['camera_x'],r['camera_z'],r['yaw']), (j,pose,r)
            assert (r['mode']&3)==1
            if len(frames)==len(ref):
                assert j==0
                end=r['vblank']
                break
            assert j==len(frames)
            if target!=pixels:errors[j]=sum(a!=b for a,b in zip(target,pixels))
            if z!=strip:wrong_depth[j]=sum(a!=b for a,b in zip(z,strip))
            frames.append((r['vblank'],r['bank'],pixels))
            last=pixels
            counters[r['packets']]+=1
            overflows+=r['packets']>=128
        else:raise ValueError(f'Only {len(frames)} frames, missing wrap-around')
    assert len(frames)==len(ref)
    intervals=Counter(b[0]-a[0] for a,b in zip(frames,frames[1:]+[(end,None,None)]))
    changes=sum(a[2]!=b[2] for a,b in zip(frames,frames[1:]+frames[:1]))
    ticks=end-frames[0][0]
    result=dict(series=reference.stem,hz=hz,views=len(ref),ticks=ticks,rate=round(hz*len(ref)/ticks,3),
        visible_changes=changes,matching=len(ref)-len(errors),pixels=sum(errors.values()),max_error=max(errors.values(),default=0),
        max_packets=max(counters),saturated=overflows,intervals=dict(intervals),sha=sha256(b''.join(p for _,_,p in frames)).hexdigest())
    result.update(depth_match=len(ref)-len(wrong_depth),depth_errors=sum(wrong_depth.values()),
                  changed=list(errors.items()))
    print(result,flush=True)
    if errors:print('differences',list(errors.items())[:10])
    if wrong_depth:print('depth differences',list(wrong_depth.items())[:10])
    if strict:assert not errors and not wrong_depth
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trace',type=Path)
    p.add_argument('pixels',type=Path)
    p.add_argument('reference',type=Path)
    p.add_argument('--hz',type=int,default=60)
    p.add_argument('--report-only',action='store_true')
    p.add_argument('--full',action='store_true',help='compare the unfiltered MD frame in a --full reference')
    a=p.parse_args()
    check(a.trace,a.pixels,a.reference,a.hz,not a.report_only,a.full)

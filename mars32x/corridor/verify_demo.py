"""Validate a complete interactive tour or the Start+A test, including scanout."""
from pathlib import Path
import argparse, csv, json
from hashlib import sha256
from collections import Counter
import check_video

def colors(header):
    data=header.read_text(encoding="ascii").split("palette[] = {",1)[1].split("};",1)[0]
    palette=[int(s) for s in data.strip().strip(",").split(",")]
    assert len(palette)==16
    # PicoDrive 1.99-5703193 accurate renderer expands BGR555 by setting G0.
    words=[((c&31)<<11)|((c&992)<<1)|32|((c>>10)&31) for c in palette]
    return (bytes(c&255 for c in words)+bytes(240),bytes(c>>8 for c in words)+bytes(240))

def verify(out,header,reference,hz=60):
    assert __debug__ and reference.stem in ("tour","walk")
    targets=list(check_video.load(reference,True))
    phase=2 if reference.stem=="tour" else 3
    with (out/"trace.csv").open() as f:
        rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    assert all(r["vblank"]==rows[0]["vblank"]+i for i,r in enumerate(rows))
    i=next(i for i,r in enumerate(rows) if r["marker"]==0x4303 and r["extra"]==phase and r["step"]==1)-1
    assert i>=0
    start=i
    low,high=colors(header)
    digest=sha256()
    rgb=sha256()
    changes=0
    intervals=Counter()
    bad=[];wrong_z=[];wrong_rgb=[]
    with (out/"views.bin").open("rb") as f,(out/"depth.bin").open("rb") as z,(out/"display.rgb565").open("rb") as video:
        f.seek(i*24576);z.seek(i*192);video.seek((i+1)*49152)
        prev=None
        for j,(pose,expected,strip) in enumerate(targets):
            first=i
            r=rows[i]
            assert r["marker"]==0x4303 and r["extra"]==phase and r["extra2"]==2
            assert r["step"]==j and pose==(r["camera_x"],r["camera_z"],r["yaw"]), (i,j,r)
            assert r["mode"]&3==1 and bool(r["mode"]&32768)==(hz==60) and r["packets"]<128
            while True:
                pixels=f.read(24576)
                depth=z.read(192)
                display=video.read(49152)
                assert len(pixels)==24576 and len(depth)==192 and len(display)==49152
                if rows[i]["bank"]!=r["bank"]:raise ValueError("bank changed within one stamp")
                if pixels!=expected:bad.append([j,sum(a!=b for a,b in zip(pixels,expected))])
                if depth!=strip:wrong_z.append(j)
                if display[::2]!=pixels.translate(low) or display[1::2]!=pixels.translate(high):wrong_rgb.append(j)
                if i==first:
                    digest.update(pixels);rgb.update(display)
                    if prev is None:initial=pixels
                    else:changes+=prev!=pixels
                    prev=pixels
                else:assert pixels==prev
                i+=1
                if rows[i]["shown"]!=r["shown"]:break
            assert rows[i]["shown"]==((r["shown"]+1)&65535) and rows[i]["bank"]!=r["bank"]
            intervals[i-first]+=1
        assert rows[i]["step"]==0
        changes+=prev!=initial
    result=dict(series=reference.stem,cores=1+int(bool(rows[start]["flags"]&256)),hz=hz,
        views=len(targets),ticks=i-start,rate=round(hz*len(targets)/(i-start),3),changes=changes,
        intervals=dict(intervals),matching=len(targets)-len(set(n for n,v in bad)),bad=bad[:12],
        pixels=sum(v for _,v in bad),wrong_depth=len(wrong_z),wrong_display=len(wrong_rgb),
        display_lag=1,sha=digest.hexdigest(),rgb_sha=rgb.hexdigest(),
        max_blocks=max(r["packets"] for r in rows[start:i]),max_draws=max(r["phase"] for r in rows[start:i]),
        counter=dict(Counter(r["extra3"] for r in rows[start:i])))
    print(result,flush=True)
    (out/"verification.json").write_text(json.dumps(result,indent=2))
    assert not (bad or wrong_z or wrong_rgb), (bad[:4],wrong_z[:4],wrong_rgb[:4])
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("scene",type=Path)
    p.add_argument("full",type=Path)
    p.add_argument("--hz",type=int,default=60)
    a=p.parse_args()
    verify(a.out,a.scene,a.full,a.hz)

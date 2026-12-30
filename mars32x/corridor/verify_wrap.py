"""Stream a full 16-bit V-INT and frame-counter wrap without dumping video."""
from pathlib import Path
from argparse import ArgumentParser
import csv, json, os, subprocess
from hashlib import sha256
from verify_demo import colors
from check_video import load

def run(a):
    if not __debug__:raise ValueError("assertions required")
    a.output.mkdir(parents=True,exist_ok=False)
    lo,hi=colors(a.header)
    cams=[]
    with (a.output/"tour.expected").open("wb") as file:
        file.write(bytes(v for pair in zip(lo[:16],hi[:16]) for v in pair))
        for cam,image,depth in load(a.reference,True):
            assert len(image)==24576 and max(image)<16 and len(depth)==192
            file.write(image+depth)
            cams.append(cam)
    assert len(cams)==1152
    frames=58*len(cams)+128
    env=dict(os.environ)
    env.pop("G03_RESET",None)
    args=[str(a.probe.resolve()),str(a.cart.resolve()),str(frames),"65540,65542,65544,65546,66800","",a.region,"6","watch",a.drc]
    with (a.output/"run.log").open("wb") as f:
        subprocess.run(args,cwd=a.output,stdout=f,stderr=subprocess.STDOUT,check=True,env=env,timeout=1500)
    rows=[]
    with (a.output/"trace.csv").open() as f:
        for record in csv.DictReader(f):
            r={k:int(v)for k,v in record.items()}
            if r["marker"]==0x4303:rows.append(r)
    log=(a.output/"run.log").read_text(errors="replace")
    assert f"verified banks {len(rows)} rgb {len(rows)-1}" in log
    assert "picodrive_drc "+a.drc in log and "region "+str(int(a.region=="Europe")) in log
    new=next(i for i,r in enumerate(rows) if r["step"]==1)-1
    assert new>=0 and all(r["step"]==0 for r in rows[:new])
    ticks=len(rows)-new-1
    assert ticks>=58*len(cams)
    hz=60 if a.region=="US" else 50
    wrap={}
    for i,r in enumerate(rows):
        if i:
            prev=rows[i-1]
            assert r["vblank"]==prev["vblank"]+1 and r["bank"]!=prev["bank"]
            for field in ("shown","tick"):
                assert r[field]==(prev[field]+1)&65535,(field,r)
                if r[field]==0:wrap[field]=r["vblank"]
        j=max(0,i-new)%len(cams)
        assert r["step"]==j and r["extra"]==2 and r["extra2"]==2
        assert cams[j]==(r["camera_x"],r["camera_z"],r["yaw"])
        if i>=new:assert r["extra3"]==hz and r["packets"]<128
    assert len(wrap)==2
    stats=dict(rom=sha256(a.cart.read_bytes()).hexdigest(),series="wrap",region=a.region,drc=a.drc,hz=hz,
               banks=len(rows),depth_match=len(rows),rgb_match=len(rows)-1,wrap=wrap,complete_loops=ticks//1152,
               tour_ticks=ticks,repeat=0,dropped=0,errors=0)
    (a.output/"stats.json").write_text(json.dumps(stats,indent=2))
    print(stats)

if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    for key in ("cart","header","reference","probe","output"):p.add_argument(key,type=Path)
    p.add_argument("--region",choices=["US","Europe"],default="US")
    p.add_argument("--drc",choices=["enabled","disabled"],default="enabled")
    run(p.parse_args())

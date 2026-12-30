"""Audit a recorded controller session against fresh 39t04 positions."""
from pathlib import Path
import argparse, csv, json
from reference import Renderer,BASE,view,digest,word,MD,SAVE,planar
from verify_demo import colors

def audit(cart,data,folder):
    rows=list(csv.DictReader((folder/"trace.csv").open()))
    rows=[{k:int(v) for k,v in row.items()} for row in rows]
    md=Renderer(cart)
    low,high=colors(folder/"scene.h")
    views=ticks=changes=wrong=depth_bad=display_bad=dropped=0
    repeats=[]
    errors=[]
    memo={}
    prev=None
    last=None
    with (folder/"views.bin").open("rb") as f,(folder/"depth.bin").open("rb") as z,(folder/"display.rgb565").open("rb") as rgb:
        rgb.read(49152)
        for r in rows[:-1]:
            pixels=f.read(24576);strip=z.read(192);screen=rgb.read(49152)
            if r["marker"]!=0x4303:continue
            if pixels.translate(low)!=screen[::2] or pixels.translate(high)!=screen[1::2]:display_bad+=1
            if r["extra"]!=1 or r["extra2"]!=2:
                prev=None;last=None
                continue
            ticks+=1
            if prev==r["shown"]:
                repeats.append(r["vblank"])
                continue
            if prev is not None:dropped+=(r["shown"]-prev-1)&65535
            views+=1
            prev=r["shown"]
            if last!=pixels:changes+=1
            last=pixels
            p=r["camera_x"],r["camera_z"],r["yaw"]
            assert 7398<=p[0]<=14566 and 9728<=p[1]<=10495 and p[2]%2==0 and 0<=p[2]<1024
            if p not in memo:
                a=md.frame(view(data,*p))
                memo[p]=(planar(a[0x8934:0xb934]),a[0x40ce:0x418e],word(a,0x443a))
            target,depth,angle=memo[p]
            if target!=pixels:
                err=sum(x!=y for x,y in zip(pixels,target))
                wrong+=err;errors.append([r["vblank"],p,angle,err])
            depth_bad+=depth!=strip
    stats=dict(ticks=ticks,views=views,changes=changes,poses=len(memo),repeats=len(repeats),
               repeat_at=repeats[:15],dropped=dropped,bad=len(errors),wrong_pixels=wrong,errors=errors[:12],
               depth_bad=depth_bad,display_bad=display_bad)
    print(stats)
    (folder/"manual.json").write_text(json.dumps(stats,indent=2))
    assert views and not (repeats or dropped or errors or depth_bad or display_bad)
    return stats

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("md","save","folder"):p.add_argument(key,type=Path)
    a=p.parse_args()
    cart=a.md.read_bytes();save=a.save.read_bytes()
    assert __debug__ and digest(cart)==MD and digest(save)==SAVE
    audit(cart,save[9336:9336+65536],a.folder)

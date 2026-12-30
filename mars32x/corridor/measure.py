"""Run one repeatable PicoDrive test. Output must be a new directory."""
from argparse import ArgumentParser
from pathlib import Path
import csv, json, shutil, subprocess
from hashlib import sha256
import build, check_video, verify_demo

def main():
    p=ArgumentParser(description=__doc__)
    for key in ("base","scene","references","exe","out"):p.add_argument(key,type=Path)
    p.add_argument("route",choices=["walk","turn","axis","reverse","cross","probe","tour","button"])
    p.add_argument("layout",choices=["single","pipeline","split","link","state"])
    p.add_argument("--records",type=int,help="state only, 7 G actors plus optional stress records (7 to 127 total)")
    p.add_argument("--motion",action="store_true",help="state only, drive one moving slime from the 68000")
    p.add_argument("--region",choices=["US","Europe"],default="US")
    p.add_argument("--drc",choices=["enabled","disabled"],default="disabled")
    p.add_argument("--burst",type=int,default=0,help="passes in hidden bank, zero to display every pose")
    a=p.parse_args()
    if not __debug__:p.error("checks require Python without -O")
    if a.burst<0 or a.burst>16:p.error("choose 0 to 16 passes")
    if a.layout in ("link","state") and a.route!="walk":p.error("link and state use walk")
    if a.motion and a.layout!="state":p.error("motion requires state")
    if a.layout=="state" and a.records is None:a.records=7
    if a.records is not None and (a.layout!="state" or not 7<=a.records<=127):
        p.error("use 7 to 127 records only in state mode")
    interactive=a.route in ("tour","button")
    if interactive and (a.burst or a.layout=="split"):p.error("use the single or pipeline interactive build")
    names=["fixed","walk","turn","axis","reverse","cross","probe"]
    route=7 if interactive else names.index(a.route)
    defs=["ROUTE="+str(route),"DUAL="+str(int(a.layout!="single"))]
    if not interactive:defs+=["LIGHTS=1","DETAIL=1"]
    if a.layout=="split":defs+=["SPLIT=1"]
    if a.layout in ("link","state"):defs+=["MD_LINK=1"]
    if a.layout=="state":defs+=["MD_RECORDS="+str(a.records)]
    if a.motion:defs+=["MD_MOTION=1"]
    if a.burst:defs+=["BURST="+str(a.burst)]
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(a.scene,out/"scene.h")
    cart=out/"game.32x"
    build.generate(a.base.read_bytes(),cart,defs)
    hz=50 if a.region=="Europe" else 60
    series=a.route if a.route!="button" else "walk"
    if a.motion:series="motion"
    shots={"tour":1152,"turn":512,"cross":512,"probe":1536}.get(series,449)
    ref=a.references/(series+".ref")
    total=shots*max(1,a.burst)+max(200,shots//5)
    if a.layout=="state":total+=shots*max(1,a.burst)*(a.records//32)
    # The first completed frame can be visible on tick 5 in PAL.
    begin=total-1 if a.burst else (4 if hz==50 else 6)
    buttons="85:92:10" if a.route=="button" else ""
    prog=[str(a.exe.resolve()),cart.name,str(total),"",buttons,a.region,str(begin),
          "no" if a.burst else "dump",a.drc]
    log=subprocess.run(prog,cwd=out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
    (out/"run.log").write_bytes(log.stdout)
    log.check_returncode()
    assert ("region "+str(int(hz==50))).encode() in log.stdout
    assert ("picodrive_drc "+a.drc).encode() in log.stdout
    if a.burst:
        with (out/"trace.csv").open() as f:r=list(csv.DictReader(f))[-1]
        assert int(r["state"])==0x600d and int(r["frame"])==shots*a.burst
        ticks=(int(r["angle"])-int(r["x"]))&65535
        result=dict(series=series,views=shots*a.burst,ticks=ticks,hz=hz,
                    ms=round(1000*ticks/(hz*shots*a.burst),3))
    elif interactive:result=verify_demo.verify(out,out/"scene.h",ref,hz)
    else:
        result=check_video.check(out/"trace.csv",out/"views.bin",ref,hz,False,True)
        assert not result["saturated"] and result["depth_errors"]==0
        assert result["matching"]==shots and not result["changed"]
    result.update(layout=a.layout,region=a.region,drc=a.drc,defs=defs,rom=sha256(cart.read_bytes()).hexdigest())
    if a.layout=="state":
        result.update(actor_records=7,stress_records=a.records-7,payload_bytes=(a.records+1)*8)
    (out/"stats.json").write_text(json.dumps(result,indent=2))
    print(result)
if __name__=="__main__":main()

"""Sample G poses including boundary cases. All primary references run the
unmodified 39t04 renderer. Optional second pass isolates a post-hit yaw change.
"""
from reference import Renderer,BASE,view,digest,word,MD,SAVE,UC_HOOK_CODE
from pathlib import Path
from random import Random
from struct import pack
import argparse, csv, ctypes, json

def positions():
    rng=Random(3903)
    xs=[7398,7424,7552,10368,10752,10880,11007,14080,14208,14566]
    zs=[9728,9776,9808,9984,10240,10415,10416,10495]
    for _ in range(3072):
        yield rng.randint(7398,14566),rng.randint(9728,10495),rng.randrange(512)*2
    for _ in range(3072):
        yield rng.choice(xs),rng.choice(zs),rng.randrange(512)*2

def contact():
    # Boundaries, both sides of zero, and separate random positions near
    # the active ground actor. The first 726 poses form a Cartesian grid.
    offsets=(-322,-321,-320,-319,-1,0,1,319,320,321,322)
    for dx in offsets:
        for dz in offsets:
            for yaw in (0,2,4,246,674,1022):
                yield 10298+dx,10070+dz,yaw
    rng=Random(320003)
    for _ in range(3072):
        yield 10298+rng.randint(-384,384),rng.randint(9728,10495),rng.randrange(512)*2

def scan(cart,data,library,out,focus=False):
    from scene_data import planar
    host=ctypes.CDLL(str(library.resolve())).corridor
    host.argtypes=[ctypes.c_int]*3+[ctypes.c_void_p]
    buf=ctypes.create_string_buffer(24768)
    md=Renderer(cart)
    control=Renderer(cart)
    def fixed(u,pc,size,user):
        # The direction seen by the seam code points opposite to the
        # input yaw. The 68000 may have processed slime contact meanwhile.
        u.mem_write(BASE+0x260c,pack(">H",(yaw+512)&1023))
    for k in (0xf87e8,0xf88bc):control.cpu.hook_add(UC_HOOK_CODE,fixed,begin=k,end=k)
    def picture(d):return planar(d[0x8934:0xb934])
    def delta(a,b):return 0 if a==b else sum(x!=y for x,y in zip(a,b))
    n=bad=total=zbad=zbytes=peak=resolved=0
    with out.open("w",newline="") as file:
        w=csv.writer(file)
        w.writerow("view x z yaw actor_angle blocks pixels depth md_hash sh_hash yaw_control".split())
        for x,z,yaw in (contact() if focus else positions()):
            d=view(data,x,z,yaw)
            a=md.frame(d)
            count=host(x,z,yaw,buf)
            assert 0<=count<128
            original=picture(a)
            image=buf[:24576]
            e=delta(original,image)
            depth=delta(a[0x40ce:0x418e],buf[24576:])
            angle=word(a,0x443a)
            hit=max(abs(x-10298),abs(z-10070))<=320
            assert angle==(yaw-4*hit)&1023,(x,z,yaw,angle)
            second=""
            if e and angle!=yaw:
                second=delta(picture(control.frame(d)),image)
                resolved+=second==0
            w.writerow([n,x,z,yaw,angle,count,e,depth,digest(original),digest(image),second])
            n+=1;bad+=e!=0;total+=e;zbad+=depth!=0;zbytes+=depth;peak=max(peak,count)
    record=dict(views=n,matching=n-bad,pixels=total,depth_match=n-zbad,depth_errors=zbytes,
                max_blocks=peak,resolved_only_in_control=resolved,sha=digest(out.read_bytes()))
    out.with_suffix(".json").write_text(json.dumps(record,indent=2))
    print(record)
    assert n and not (bad or zbad),record

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("md","save","library","out"):p.add_argument(key,type=Path)
    p.add_argument("--contact",action="store_true",help="probe the G slime contact boundary")
    a=p.parse_args()
    cart=a.md.read_bytes();save=a.save.read_bytes()
    assert __debug__ and digest(cart)==MD and digest(save)==SAVE
    scan(cart,save[9336:9336+65536],a.library,a.out,a.contact)

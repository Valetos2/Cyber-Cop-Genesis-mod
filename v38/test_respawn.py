"""Run from repo root: python v38/test_respawn.py private-v37.bin [private-38t1.bin]."""
from test_storage import (S, ROM, OLD, MAP, FLOOR, INV, EMPTY, BUS, machine, new,
                          save, resume, load, travel, run, w, rd, take, drop, fill,
                          contents, check)
from respawn import WORLD, ROWS, POOL, EXT
from unicorn.m68k_const import (UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_A2,
                               UC_M68K_REG_D4)
from pathlib import Path
import sys

SLOTS = WORLD+EXT
VIEW = 0xffff26b8
PROPS = {0x89,0x8a,0x8f,0x90,0x91,0x93,0x94,0x95,0x97,0x99,0x9d,0x9e,0xa0}


def row(f):
    return WORLD+22*f


def cell(u,i):
    return rd(u,MAP+i,1)


def hit(u,i):
    u.reg_write(UC_M68K_REG_A2,MAP+i)
    run(u,0xab72)


def plant(u,i,success=True):
    w(u,0xffff441a,(i%80)*256+128)
    w(u,0xffff441e,(49-i//80)*256+128)
    w(u,0xffff441c,300)
    w(u,0xffff4440,80)
    w(u,VIEW,0x2106,4)
    w(u,0xffff26e2,0,1)
    w(u,0xffff2715,0,1)
    u.mem_write(INV,bytes([2,8,8])+b'\xff'*49)
    w(u,0xffff2740,1)
    w(u,0xffff21ba,8)
    u.mem_write(0x6eda,b'\x4e\x75')
    run(u,0x72ac)
    assert u.mem_read(INV,52).count(8)==(1 if success else 2)


def free(u):
    return [i for i,v in enumerate(u.mem_read(MAP,4000))
            if not v and 1<=i%80<=78 and 1<=i//80<=48]


def actors(u):
    return sorted((rd(u,a+2),rd(u,a+8),rd(u,a+12))
                  for a in range(0xffff4468,0xffff4f28,86) if rd(u,a+2))


def kill(u,n,finish=True,damage=100):
    a=rd(u,SLOTS+4*n,4)
    actor=rd(u,a+2)
    u.reg_write(UC_M68K_REG_A0,a)
    u.reg_write(UC_M68K_REG_A1,a)
    u.reg_write(UC_M68K_REG_D4,damage)
    run(u,rd(u,a+0x4a,4))
    if finish and actor!=0x801c:
        for i in range(8):
            if not rd(u,a+2):
                break
            u.reg_write(UC_M68K_REG_A0,a)
            run(u,rd(u,a+0x3a,4))
        assert not rd(u,a+2) and rd(u,SLOTS+4*n,4)==0xffffffff
    return a


def compare(c):
    total=0
    enemies=0
    for f in range(16):
        u=new(c)
        v=new(c,rom=OLD)
        for t in (u,v):
            load(t,f)
        before=v.mem_read(MAP,4000)
        assert before==u.mem_read(MAP,4000)
        assert v.mem_read(0xffff4468,86*32)==u.mem_read(0xffff4468,86*32)
        expected=actors(v)
        enemies+=len(expected)
        for n in range(len(expected)):
            a=rd(u,SLOTS+4*n,4)
            identity=(rd(u,a+2),rd(u,a+8),rd(u,a+12))
            if n%2==0:
                kill(u,n)
                if identity[0]!=0x801c:
                    expected.remove(identity)
        for i,raw in enumerate(before):
            if raw in PROPS:
                hit(u,i)
                assert cell(u,i)!=raw,(c,f,i,raw)
                total+=1
        after=u.mem_read(MAP,4000)
        travel(u,5 if f!=5 else 0)
        assert 4608<=rd(u,row(f))<=5631
        travel(u,f)
        got=u.mem_read(MAP,4000)
        assert got==after,(c,f,[(i,x,y) for i,(x,y) in enumerate(zip(got,after)) if x!=y][:8])
        assert actors(u)==expected,(c,f,actors(u),expected)
        v=resume(c,save(u),f)
        assert actors(v)==expected and v.mem_read(MAP,4000)==after
        w(v,row(f),1)
        w(v,VIEW,0x2106,4)
        run(v,0x3302)
        assert rd(v,row(f))==65535 and v.mem_read(MAP,4000)==after
        travel(v,5 if f!=5 else 0)
        travel(v,f)
        assert v.mem_read(MAP,4000)==before and rd(v,row(f))==0
        assert actors(v)==actors(new_floor(c,f))
    print('PASS 16 maps, scenery destroyed:',total,'initial actors:',enemies,'campaign',c,flush=True)


def new_floor(c,f):
    u=new(c)
    load(u,f)
    return u


def timing(c,sram):
    u=new(c,sram)
    load(u,0)
    first=actors(u)
    # A non-lethal hit must not be a kill; snapshot during lethal animation.
    kill(u,0,False,1)
    s=save(u)
    assert actors(resume(c,s,0))==first
    a=kill(u,0,False)
    w(u,a+8,0x2000)
    cam=u.mem_read(MAP,4000).index(0x89)
    hit(u,cam)
    cells=free(u)[:4]
    for i in cells:
        plant(u,i)
    goal=contents(u)
    fill(u,goal,64)
    s=save(u)
    assert rd(u,row(0))==0
    u=resume(c,s,0)
    assert len(actors(u))==len(first)-1 and cell(u,cam)==0x49
    assert all(cell(u,i)==0x12 for i in cells)
    s=save(u,1)
    duration=rd(u,row(0))
    assert 4608<=duration<=5631
    u=resume(c,s,1)
    assert rd(u,row(0))==duration
    for view in (0x7070,0x7a60,0x8d42):
        w(u,VIEW,view,4)
        for _ in range(27):
            run(u,0x3302)
        assert rd(u,row(0))==duration
    second=u.mem_read(MAP,4000).index(0x89)
    hit(u,second)
    w(u,VIEW,0x2106,4)
    for _ in range(duration-1):
        run(u,0x3302)
    assert rd(u,row(0))==1
    travel(u,0)
    assert cell(u,cam)==0x49 and rd(u,row(0))==1
    remaining=rd(u,row(1))
    assert 4608<=remaining<=5631
    run(u,0x3302)
    assert rd(u,row(0))==65535 and rd(u,row(1))==remaining-1
    assert all(cell(u,i)==0x12 for i in cells) and cell(u,cam)==0x49
    assert len(actors(u))==len(first)-1
    check(u,goal)
    travel(u,1)
    assert cell(u,second)==0x49
    travel(u,0)
    assert cell(u,cam)==0x89 and actors(u)==first and rd(u,row(0))==0
    assert all(cell(u,i)==0 for i in cells)
    check(u,goal)
    print('PASS real countdown, cold lift, frozen menus, parallel timers, 64 pickups',c,flush=True)
    return save(u)


def crowded(c):
    # All floors in use at once, stale pool reclamation and a real overflow.
    u=new_floor(c,0)
    locations=[]
    for f in range(16):
        travel(u,f)
        positions=free(u)[:10]
        for i in positions:
            plant(u,i)
        locations.append(positions)
    extra=free(u)[0]
    plant(u,extra,False)
    assert not cell(u,extra)
    s=save(u,0)
    u=resume(c,s,0)
    for f in range(16):
        travel(u,f)
        assert all(cell(u,i)==0x12 for i in locations[f])
    w(u,row(0),1)
    w(u,VIEW,0x2106,4)
    run(u,0x3302)
    plant(u,extra)
    assert cell(u,extra)==0x12
    travel(u,0)
    assert not any(cell(u,i) for i in locations[0])
    travel(u,15)
    assert cell(u,extra)==0x12
    # Check blocked placement on an intact prop: the old $AB3E lookup
    # could destroy scenery before even trying a neighbouring tile.
    i=u.mem_read(MAP,4000).index(0x89)
    plant(u,i)
    assert cell(u,i)==0x89
    print('PASS 160 disruptors, 161st retained, expiry and reuse',c)


def beam_and_reuse():
    u=new_floor(0,1)
    goal=contents(u)
    at=u.mem_read(MAP,4000).index(0x8a)
    hit(u,at)
    drop(u,goal,at+1,0x67)
    a=kill(u,0)
    u.reg_write(UC_M68K_REG_D4,0)
    run(u,0x4144)
    assert u.reg_read(UC_M68K_REG_A0)==a
    travel(u,0)
    travel(u,1)
    check(u,goal)
    assert len(actors(u))==3 and cell(u,at)==0x4a
    travel(u,0)
    w(u,row(1),1)
    w(u,VIEW,0x2106,4)
    run(u,0x3302)
    travel(u,1)
    check(u,goal)
    assert len(actors(u))==4
    take(u,goal,at+1)
    check(u,goal)
    print('PASS released slot reuse; pickup occupies a cleared beam through expiry')


def upgrade(path):
    t1=Path(path).read_bytes()
    assert t1[S['text36_33']:S['text36_33']+4]==b'38t1'
    s=EMPTY
    maps=[]
    for c in (0,1):
        u=new(c,s,t1)
        load(u,0)
        goal=contents(u)
        fill(u,goal,64)
        maps.append(goal)
        s=save(u)
    for c in (0,1):
        u=resume(c,s,0)
        check(u,maps[c])
        assert not any(u.mem_read(WORLD,ROWS))
        assert u.mem_read(WORLD+ROWS,2*POOL)==b'\xff'*(2*POOL)
        kill(u,0)
        s=save(u,1)
        v=resume(c,s,1)
        travel(v,0)
        check(v,maps[c])
        assert len(actors(v))==len(actors(new_floor(c,0)))-1
    print('PASS upgrade both 38t1 banks: 64 items, new enemy state and cold Continue')


if __name__=='__main__':
    sram=EMPTY
    for c in (0,1):
        compare(c)
        sram=timing(c,sram)
        crowded(c)
    for c in (0,1):
        u=resume(c,sram,0)
        assert len(contents(u))==64 and rd(u,row(1))>0
    beam_and_reuse()
    if len(sys.argv)>2:
        upgrade(sys.argv[2])

"""Run from repo root: python v38/test_storage.py /path/to/Cyber-Cop_v37.bin"""
from build import build, S, V, EXTRA, SIZE, DATA, TOTAL
from pathlib import Path
import sys
import struct
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ
from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC, UC_M68K_REG_SR,
                               UC_M68K_REG_A7, UC_M68K_REG_A0, UC_M68K_REG_D0, UC_M68K_REG_D3)

OLD = Path(sys.argv[1]).read_bytes()
ROM = build(OLD)
BUS, FLOOR, MAP, INV = 0x200000, 0xffff2606, 0xffff305a, 0xffff2f50
EMPTY, STOP = b'\xff'*0x4000, 0x1efff0
TYPES = list(range(37, 62)) + [63]
BUTTONS = struct.unpack_from('>14H', ROM, 0x8e58)
assert len(ROM) == 4194304 and ROM[0x1b0:0x1bc] == OLD[0x1b0:0x1bc]
assert sum(x[0] for x in struct.iter_unpack('>H',ROM[512:])) & 65535 == int.from_bytes(ROM[398:400],'big')


def w(u, a, value, n=2):
    u.mem_write(a, value.to_bytes(n,'big'))


def rd(u, a, n=2):
    return int.from_bytes(u.mem_read(a,n),'big')


def run(u, a, end=STOP):
    u.reg_write(UC_M68K_REG_A7,0xfffffe00)
    w(u,0xfffffe00,STOP,4)
    u.emu_start(a,end,count=3_000_000)
    assert u.reg_read(UC_M68K_REG_PC)==end, (hex(a),hex(u.reg_read(UC_M68K_REG_PC)))


def machine(camp, sram=EMPTY, rom=ROM):
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
    for a,n in [(0,0x400000),(0xffff0000,65536),(0xa00000,0x20000),(0xc00000,65536)]:
        u.mem_map(a,n)
    u.mem_write(0,rom)
    u.mem_write(BUS,sram)
    u.reg_write(UC_M68K_REG_SR,0x2700)
    u.hook_add(UC_HOOK_MEM_READ,lambda uc,*args:uc.mem_write(0xa11100,b'\0\0'),
               begin=0xa11100,end=0xa11100)
    # Omit audio / panel refreshes; never stub map, free-cell search, items or SRAM.
    for a in (0x6e98,0x6e86,0x6738,0x150d8):
        u.mem_write(a,b'\x4e\x75')
    w(u,S['CAMP'],camp)
    return u


def new(camp, sram=EMPTY, rom=ROM):
    u = machine(camp,sram,rom)
    u.mem_write(EXTRA,b'\xa5'*SIZE)
    run(u,0x2360)
    run(u,0x2944)
    if rom is ROM:
        assert not any(u.mem_read(EXTRA,SIZE))
    return u


def contents(u):
    return {i:v for i,v in enumerate(u.mem_read(MAP,4000)) if (v&63)>=37}


def check(u, goal):
    got = contents(u)
    assert got==goal, (rd(u,S['CAMP']),rd(u,FLOOR),len(got),len(goal),
                       sorted(set(got.items())^set(goal.items()))[:8])


def load(u,f):
    w(u,FLOOR,f)
    run(u,0x4832)


def travel(u,dest):
    if rd(u,FLOOR) in (6,7):
        # Return through the airlock before calling a lift on G.
        x,z = (0x800,0x1000) if rd(u,FLOOR)==6 else (0x1000,0x700)
        w(u,0xffff441a,x)
        w(u,0xffff441e,z)
        run(u,0x7896,0x78c2)
        assert rd(u,FLOOR)==5
        if dest==5:
            return
    if dest in BUTTONS:
        u.reg_write(UC_M68K_REG_D0,BUTTONS.index(dest)*2)
        run(u,0x8e34,0x8e50)
    else:
        # Non-lift floors: use the real airlock route from G.
        if rd(u,FLOOR)!=5:
            travel(u,5)
        x,z = (0x4800,0x1000) if dest==6 else (0x4200,0x2a00)
        w(u,0xffff441a,x)
        w(u,0xffff441e,z)
        run(u,0x7896,0x78c2)
    assert rd(u,FLOOR)==dest


def point(u,i):
    w(u,0xffff2442,MAP+i,4)
    w(u,0xffff2740,0)
    w(u,0xffff2742,0)
    u.mem_write(INV,b'\xff'*62)


def inv(raw):
    return (OLD[0x9ee2+(raw&63)-31] if (raw&63)!=63 else 0) | (raw&64)


def drop(u,goal,i,raw):
    assert rd(u,MAP+i,1)==0
    point(u,i)
    w(u,INV,inv(raw),1)
    w(u,0xffff26e0,255,1)
    w(u,0xffff26e2,0,1)
    w(u,0xffff26e4,0,1)
    w(u,0xffff441c,0)
    w(u,0xffff4440,100)
    before = u.mem_read(INV,52)
    run(u,0x6cb2)
    if len(goal)==64:
        assert u.mem_read(INV,52)==before
    else:
        goal[i]=raw
        assert rd(u,INV,1)==255
    check(u,goal)


def take(u,goal,i):
    point(u,i)
    raw = goal.pop(i)
    w(u,0xffff2f84,inv(raw),1)
    run(u,0x6ace)
    assert any(v!=255 and (v&63)==(inv(raw)&63) and v&raw&64==raw&64 for v in u.mem_read(INV,52))
    check(u,goal)


def fill(u,goal,n):
    choices = (i for i,v in enumerate(u.mem_read(MAP,4000))
               if v==0 and 1<=i%80<=78 and 1<=i//80<=48)
    for k in range(len(goal),n):
        key = k + rd(u,FLOOR)*7 + 11*rd(u,S['CAMP'])
        drop(u,goal,next(choices),TYPES[key%26] | ((key//26)&1)*64)


def save(u,dest=None):
    before = bytes(u.mem_read(BUS,len(EMPTY)))
    if dest is None:
        run(u,V['save17_hook'],0x8f96)
    else:
        w(u,0xffff218e,BUTTONS.index(dest)*2)
        u.reg_write(UC_M68K_REG_D3,0xb1)
        u.reg_write(UC_M68K_REG_A0,0xffff7dca)
        run(u,0x8e9e)
    after = bytes(u.mem_read(BUS,len(EMPTY)))
    base = (1-rd(u,S['CAMP']))*8192
    assert after[base:base+8192]==before[base:base+8192] and before[::2]==after[::2]
    return after


def resume(camp,sram,f):
    u = machine(1-camp,sram)
    run(u,S['resume_mission36' if camp else 'resume_original36'],0x124a)
    run(u,0x2360)
    run(u,0x2944)
    run(u,0x1f60,0x1f66)
    run(u,0x2066,0x2074)
    assert (rd(u,S['CAMP']),rd(u,FLOOR))==(camp,f)
    assert u.mem_read(BUS,len(EMPTY))==sram
    return u


def original(camp):
    u = new(camp,rom=OLD)
    result = []
    for f in range(16):
        load(u,f)
        result.append(contents(u))
    return result


def boundaries(camp):
    # Take all stock items, then reuse one cell: empty -> one -> empty -> one.
    u = new(camp)
    f = 7 if camp else 15
    goal = original(camp)[f]
    load(u,f)
    check(u,goal)
    for i in list(goal):
        take(u,goal,i)
    for n in (0,1,0,1,15,16,17,63,64,65,63,64,17,16,15,1,0,1):
        while len(goal)>n:
            take(u,goal,next(iter(goal)))
        fill(u,goal,n)
        assert len(goal)==min(64,n)
        sram = save(u)
        travel(u,0)
        travel(u,f)
        check(u,goal)
        u = resume(camp,sram,f)
        check(u,goal)
    print('PASS boundaries, native pick/drop, travel and cold Continue:',camp,flush=True)




def stock_and_drops(c):
    # Preserve stock pickups through the same boundaries; reject a 65th
    # whose position would sort BEFORE the surviving 64, then free a slot.
    u = new(c)
    f = 0
    goal = original(c)[f]
    load(u,f)
    stock = dict(goal)
    holes = [i for i,v in enumerate(u.mem_read(MAP,4000))
             if not v and 1<=i%80<=78 and 1<=i//80<=48]
    for n in (15,16,17,63,64,65):
        for k in range(len(goal),n):
            drop(u,goal,holes.pop(),TYPES[k%26] | (64 if k%2 else 0))
        assert stock.items()<=goal.items() and len(goal)==min(n,64)
        sram = save(u,1)
        travel(u,1)
        travel(u,0)
        check(u,goal)
        u = resume(c,sram,1)
        travel(u,0)
        check(u,goal)
    first = min(goal)
    take(u,goal,first)
    drop(u,goal,holes[0],0x65)
    assert len(goal)==64
    check(resume(c,save(u),0),goal)
    print('PASS stock + mixed drops across both boundaries, replace after refusal',c,flush=True)


def dense(c):
    u = new(c)
    load(u,0)
    goal = original(c)[0]
    for i in list(goal):
        take(u,goal,i)
    # Locate an actual 3x3 open patch and fill it using the native search
    # nine times from exactly the same standing position.
    delta = (0,-81,-80,-79,-1,1,79,80,81)
    center = next(i for i in range(161,3839) if 1<i%80<78 and
                  all(rd(u,MAP+i+d,1)==0 for d in delta))
    for j,d in enumerate(delta):
        raw = TYPES[j] | (64 if j%2 else 0)
        point(u,center)
        w(u,INV,inv(raw),1)
        w(u,0xffff26e0,255,1)
        w(u,0xffff441c,0)
        w(u,0xffff4440,100)
        run(u,0x6cb2)
        goal[center+d]=raw
        check(u,goal)
    point(u,center)
    w(u,INV,5,1)
    run(u,0x6cb2)
    assert rd(u,INV,1)==5  # still no empty cell in reach
    fill(u,goal,64)
    u=resume(c,save(u),0)
    check(u,goal)
    w(u,0xffff2442,MAP+center,4)
    w(u,0xffff441a,center%80*256)
    w(u,0xffff441e,(49-center//80)*256)
    w(u,0xffff441c,0)
    w(u,0xffff4440,100)
    run(u,0x9df2,0x9ea4)
    found = list(u.mem_read(0xffff2f84,9))
    assert sorted(found)==sorted(inv(goal[center+d]) for d in delta)
    print('PASS native 3x3 search, local refusal, 64 saved, nine nearby inventory identities',c)


def tour(u,goals):
    # Check every position, not just the count, after actual map changes.
    for f in (5,6,7,5,0,15,1,14,2,13,3,12,4,11,8,10,9):
        travel(u,f)
        check(u,goals[f])


def legacy():
    sram = EMPTY
    expected = []
    for c in (0,1):
        goals = original(c)
        u = new(c,sram,OLD)
        load(u,0)
        for f in range(16):
            travel(u,f)
            check(u,goals[f])
            fill(u,goals[f],16)
        sram = save(u,0)
        expected.append(goals)
    for c in (0,1):
        u = resume(c,sram,0)
        check(u,expected[c][0])
        tour(u,expected[c])
        assert not any(u.mem_read(EXTRA,SIZE))
        fill(u,expected[c][9],17)
        sram = save(u,0)
        u = resume(c,sram,0)
        tour(u,expected[c])
    print('PASS v37 -> 38t2 upgrade, 16 full old rows in each bank, 17th item and re-save',flush=True)
    return sram


def mixed(c,sram):
    u = new(c,sram)
    goals = original(c)
    load(u,0)
    tour(u,goals)
    # No changes: retain exactly the stock items.
    sram = save(u,5)
    u = resume(c,sram,5)
    check(u,goals[5])
    tour(u,goals)
    # Fill three floors first, then all the others. Never clear stock items.
    first = (0,7,15)
    for group in (first,tuple(i for i in range(16) if i not in first)):
        for f in group:
            travel(u,f)
            check(u,goals[f])
            fill(u,goals[f],65)
            assert len(goals[f])==64
            # The other caller of the free-cell search places a timed bomb.
            w(u,INV,11,1)
            run(u,0x9652)
            assert rd(u,INV,1)==11
            check(u,goals[f])
        dest = 0 if len(group)==3 else 15
        sram = save(u,dest)
        tour(u,goals)
        u = resume(c,sram,dest)
        check(u,goals[dest])
        tour(u,goals)
        print('PASS original + drops, RAM and cold SRAM, campaign',c,
              'full floors',sum(len(g)==64 for g in goals),flush=True)
    # Save the world from every elevator destination. Parking and Warehouse
    # are included in every checkpoint but have no lift button.
    for dest in BUTTONS:
        sram = save(u,dest)
        u = resume(c,sram,dest)
        check(u,goals[dest])
        tour(u,goals)
    return sram,goals


def guards(c,sram,goals):
    u = resume(c,sram,15)
    check(u,goals[15])
    tour(u,goals)
    # The new data starts immediately after this older B4 sidecar.
    for i in range(14):
        w(u,0xffff2150+2*i,65535 if i%3!=c else 0)
    w(u,0xffff086c,117)
    w(u,0xffff0134,7)
    w(u,0xffff2710,255*c,1)
    w(u,0xffff2711,255*(1-c),1)
    def side(v):
        fields = [(0xffff2150,28),(0xffff086c,2),(0xffff0134,3),(0xffff2710,2)]
        return [v.mem_read(a,n) for a,n in fields]
    writes = []
    u.hook_add(UC_HOOK_MEM_WRITE,lambda u,k,a,n,v,d:writes.append((a,n)),
               begin=BUS,end=BUS+0x7fff)
    newer = save(u)
    v = resume(c,newer,9)
    assert side(v)==side(u)
    check(v,goals[9])
    assert all(n==1 and a&1 and BUS+8192*c<=a<BUS+8192*(c+1) for a,n in writes)
    assert max(a for a,n in writes)==DATA+8192*c+2*(TOTAL-1)
    writes.clear()
    for lab in (0x100,0x101):
        w(u,0xffff026c,lab)
        for pc in (0x8f74,V['save21'],V['sram17_save']):
            run(u,pc)
        save(u,1)
        assert not writes
    for pos in (0,1,2,143,144,SIZE-1,SIZE,TOTAL-1):
        bad = bytearray(sram)
        bad[DATA-BUS+8192*c+2*pos]^=1
        for other in (0,1):
            v = machine(other,bytes(bad))
            run(v,V['load21'])
            assert v.reg_read(UC_M68K_REG_D0)==int(other!=c)
    # v37 must not silently load only the first 16.
    v = machine(c,sram,OLD)
    run(v,V['load21'])
    assert not v.reg_read(UC_M68K_REG_D0)
    print('PASS two full banks, lane/bounds, lab guards, bad-tail isolation, downgrade refusal',c)


if __name__=='__main__':
    for c in (0,1):
        boundaries(c)
        stock_and_drops(c)
        dense(c)
    sram = legacy()
    goals = []
    for c in (0,1):
        sram,world = mixed(c,sram)
        goals.append(world)
    for c in (0,1):
        guards(c,sram,goals[c])

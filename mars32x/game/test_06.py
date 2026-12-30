"""Regression tests for the actual MD/32X 68000 attack routines and live maps."""
from pathlib import Path
from struct import pack
import argparse, json

from unicorn import UC_HOOK_CODE
import unicorn.m68k_const as reg
from build_06 import GEN, MARS, build
from verify import Renderer, floor_data
from test_04 import BASE

P, A, S = 0xffff4412, 0xffff4468, 0xffff44be
GRID, END = 0xffff305a, 0x1efff0
X, Z = 40*256+128, 24*256+128
WALLS = (0x81, 0xc1, 0x84, 0xc4, 0xa2, 0xe2, 0xa4, 0xe4)
OPEN = (0, 0x08, 0x48, 0x43, 0x86, 0xc6, 0x87, 0xc7, 0x82, 0x8e, 0x27)
MELEE = {
    # AI callback, wind-up stage, return after the hit attempt, power
    0x801c: (0xc3c8,4,0xc42a,6),
    0x8119: (0xc602,4,0xc664,6),
    0x811b: (0xc7f2,0,0xc854,10),
    0x811a: (0xc92c,4,0xc978,8),
    0x801d: (0x1f0bbe,4,0x1f0c18,8),
}
RANGED = {
    0x8006: (0xc21a,4,0xc256,10),
    0x801c: (0xc342,2,0xc388,6),
    0x8119: (0xc57a,6,0xc5c2,7),
}

def index(x,z):
    return (49-z)*80+x

class Engine:
    def __init__(self,rom):
        self.u = u = Renderer(rom).cpu
        self.ctx = u.context_save()
        u.mem_map(0xa00000,0x20000)
        u.mem_map(0xc00000,0x10000)
        # Omit audio hardware. Execute the real callbacks and health accounting.
        u.mem_write(0x150d8,b'\x4e\x75')
        self.powers = []
        u.hook_add(UC_HOOK_CODE,self.strike,begin=0xacfe,end=0xacfe)
        self.ram = bytearray(65536)
        for i in range(50):
            self.ram[0x404a+i*2:0x404c+i*2]=pack('>H',(49-i)*80)
        for i in range(10):
            self.ram[0x2f90+i*8:0x2f92+i*8]=pack('>H',100)

    def strike(self,u,pc,size,user):
        self.powers.append(u.reg_read(reg.UC_M68K_REG_D4)&65535)

    def w(self,at,v,n=2):
        self.u.mem_write(at,(v&((1<<(8*n))-1)).to_bytes(n,'big'))

    def rd(self,at,n=2):
        return int.from_bytes(self.u.mem_read(at,n),'big')

    def tile(self,x,z,kind):
        self.w(GRID+index(x,z),kind,1)

    def place(self,slot,x,z,y=196):
        self.u.mem_write(slot+8,pack('>3H',x,y,z))

    def reset(self,camp,kind,target=(X+512,Z),source=(X,Z)):
        self.u.context_restore(self.ctx)
        self.u.mem_write(BASE,bytes(self.ram))
        self.w(BASE+0x800,camp)
        self.w(P+2,0x8002)
        self.w(P+0x4a,0xacfe,4)
        self.w(P+44,256)
        self.w(P+46,196)
        self.place(P,*target)
        self.w(A+2,kind)
        self.w(A+44,128)
        self.w(A+46,196)
        self.place(A,*source)
        self.w(BASE+0x7c98,BASE+0x7ca0,4)
        self.w(BASE+0x7c9c,S,4)
        self.w(BASE+0x20ce,2)
        self.powers.clear()

    def run(self,pc,end=END,actor=A):
        u=self.u
        u.reg_write(reg.UC_M68K_REG_A0,actor)
        u.reg_write(reg.UC_M68K_REG_A7,BASE+0xfe00)
        self.w(BASE+0xfe00,END,4)
        u.emu_start(pc,end,count=20000)
        assert u.reg_read(reg.UC_M68K_REG_PC)==end, (hex(pc),hex(u.reg_read(reg.UC_M68K_REG_PC)))

    def damage(self):
        return sum(self.rd(BASE+0x2f92+i*8) for i in range(10))

    def melee(self,kind):
        pc,stage,end,_=MELEE[kind]
        self.w(A+52,stage)
        self.run(pc,end)

    def fire(self,kind,heading=256):
        pc,stage,end,power=RANGED[kind]
        self.w(A+52,stage)
        self.w(A+40,heading)
        self.w(A+54,heading)
        self.w(A+10,100)
        self.run(pc,end)
        assert self.rd(S+2)==0x800e and self.rd(S+52)==(kind&255)
        assert self.rd(S+58,4)==0xa9da and self.rd(S+26)==power
        self.run(0xa9da,0xbd5e,S)

    def contact(self,kind,alarm=False,blocked=False):
        self.w(BASE+0x29ba,int(alarm))
        self.w(A+0x38,10)
        self.w(A+0x2a,0)
        self.w(A+0x30,64)
        if kind==0x8004:
            self.run(0xcd44 if alarm else 0xcb5a,0xbd5e)
        elif kind==0x8114:
            self.run(0xa654,0xbd5e)
        elif kind==0x8010:
            self.w(BASE+0x2730,1)
            self.w(A+58,0xbc54,4)
            self.run(0xbc54,0xbd5e if blocked else END)
            if self.rd(BASE+0x2220):
                self.w(BASE+0x2294,0,4)
                self.run(0xbca2)


def attacks(image,legacy=False):
    """Call native AI, pose animation, hit detection, projectile spawn, and damage."""
    e=Engine(image)
    results={}
    for camp in (0,1):
        for tile in (*WALLS,0x85,0xc5,*OPEN):
            covered=tile not in OPEN
            def record(key,power):
                hit=bool(e.powers)
                if legacy:
                    # Only the 05 green guard checked $81. The other attacks
                    # and the chosen diagonal paths reproduce the old leak.
                    expect=not (key=='melee_811a' and tile==0x81)
                else:
                    expect=not covered
                assert e.powers==([power] if expect else []),(key,camp,hex(tile),e.powers,expect)
                assert e.damage()==((power-3) if expect else 0),(key,camp,hex(tile),e.damage())
                counts=results.setdefault(key,dict(shielded=0,through=0,open=0))
                counts[('through' if hit else 'shielded') if covered else 'open']+=1
            for kind,(_,_,_,power) in MELEE.items():
                e.reset(camp,kind)
                e.tile(41,24,tile)
                e.melee(kind)
                record(f'melee_{kind:x}',power)
            for kind,power,alarm in ((0x8004,4,0),(0x8004,4,1),(0x8010,5,0),(0x8114,5,0)):
                # Both centres and all four map probes are on the open side
                # of their respective tiles. The segment cuts the side tile.
                e.reset(camp,kind,(X+256,Z+256),(X+48,Z+24))
                e.w(A+44,64)
                e.tile(41,24,tile)
                e.contact(kind,alarm,covered and not legacy)
                record(f'contact_{kind:x}_{alarm}',power)
                if kind==0x8010:
                    assert e.rd(BASE+0x2220)==(49 if e.powers else 0)
                    assert bool(e.rd(A+2))!=bool(e.powers)
                if kind==0x8114:
                    assert e.rd(A+50)==(15 if e.powers else 0)
            for kind,(_,_,_,power) in RANGED.items():
                for label,heading,source,target in (
                    ('overlap',256,(X+48,Z+24),(X+256,Z+256)),
                    ('corner',128,(X+104,Z+100),(X+480,Z+480))):
                    e.reset(camp,kind,target,source)
                    e.tile(41,24,tile)
                    e.fire(kind,heading)
                    record(f'{label}_{kind:x}',power)
                    assert e.rd(S+58,4)==0xaac0
    return results


def transitions(before,image):
    e=Engine(image)
    orig=Engine(before)
    count=0
    for camp in (0,1):
        # A door opens and closes during 04's multi-tick attack.
        e.reset(camp,0x8004,(X+256,Z+256),(X+48,Z+24))
        e.contact(0x8004)
        for tile,expected in [(0xc4,1),(0xc5,1),(0xc6,2),(0xc7,3),(0xe2,3),(0x48,4)]:
            e.tile(41,24,tile)
            e.w(BASE+0x2294,0,4)
            e.run(0xcbde,0xbd5e)
            assert e.powers==[4]*expected and e.damage()==expected
            count+=1
        # A removed wall must not persist in a cached map.
        e.reset(camp,0x801d)
        for tile,n in [(0x81,0),(0,1),(0x81,1)]:
            e.tile(41,24,tile)
            e.melee(0x801d)
            assert e.powers==[8]*n
            count+=1
        # Exact diagonal, one tangent wall, then two touching blockers.
        for first,second,expected in [(0x81,0,True),(0,0x84,True),(0x81,0x81,False),
                                     (0xe2,0xa4,False),(0x81,0x84,False),(0x86,0x81,True)]:
            for start,end in [((X,Z),(X+256,Z+256)),((X+256,Z+256),(X,Z))]:
                e.reset(camp,0x811b,end,start)
                e.tile(41,24,first)
                e.tile(40,25,second)
                e.melee(0x811b)
                assert bool(e.powers)==expected
                count+=1
        for kind in MELEE:
            for delta in [512,513]:
                e.reset(camp,kind,(X-delta,Z+delta))
                e.melee(kind)
                assert bool(e.powers)==(delta==512)
                count+=1
            e.reset(camp,kind)
            e.w(BASE+0x106,1,1)
            e.melee(kind)
            assert e.powers and not e.damage()
            count+=1
        # Ordinary head-on impacts keep their original positions.
        for kind in RANGED:
            for tile in (*WALLS,0x85,0xc5,0):
                for machine in (orig,e):
                    machine.reset(camp,kind)
                    machine.tile(41,24,tile)
                    machine.fire(kind)
                assert e.powers==orig.powers and e.damage()==orig.damage()
                assert e.u.mem_read(S+8,6)==orig.u.mem_read(S+8,6)
                count+=1
        # Projectiles use the actual top and bottom at a rising panel.
        # The target overlaps the expanded projectile box before the wall.
        for tile,y,clear in [(0x85,133,True),(0xc5,134,False),(0x86,383,True),(0xc6,384,False),
                             (0x87,428,False),(0xc7,429,True),(0x81,429,False)]:
            e.reset(camp,0x800e,(X+256,Z+256),(X+48,Z+24))
            e.place(A,X+48,Z+24,y)
            e.place(P,X+256,Z+256,y)
            e.tile(41,24,tile)
            for off,value in [(26,9),(40,256),(44,16),(46,16),(52,6)]:
                e.w(A+off,value)
            e.run(0xa9da,0xbd5e)
            assert bool(e.powers)==clear,(hex(tile),y,e.powers)
            count+=1
        # Player shots keep the 05 path and do not hurt the shooter.
        for tile in (*WALLS,0,0x86,0x95):
            for machine in (orig,e):
                machine.reset(camp,0x800e,(X,Z),(X,Z))
                machine.tile(41,24,tile)
                for off,value in [(26,9),(40,256),(44,16),(46,16),(52,2)]:
                    machine.w(A+off,value)
                machine.run(0xa9da,0xbd5e)
            assert not e.powers and not orig.powers
            assert e.u.mem_read(A,86)==orig.u.mem_read(A,86)
            assert e.u.mem_read(GRID,4000)==orig.u.mem_read(GRID,4000)
            count+=1
    return count


def geometry(image):
    """Probe the melee guard on live map RAM. Probe both ways where both ends are free of walls and doors."""
    e=Engine(image)
    result=[]
    for camp in (0,1):
        for floor in range(16):
            raw=floor_data(image,e.ram,camp,floor)
            cells=raw[0x305a:0x305a+4000]
            walls=doors=across=0
            e.reset(camp,0x811a)
            e.w(BASE+0x106,1,1)
            e.u.mem_write(GRID,bytes(cells))
            def probe(ax,az,bx,bz):
                e.place(A,ax*256+128,az*256+128)
                e.place(P,bx*256+128,bz*256+128)
                e.run(0xc948,0xc978)
                assert not e.powers,(camp,floor,ax,az,bx,bz)
            for i,k in enumerate(cells):
                if k not in WALLS:
                    continue
                x,z=i%80,49-i//80
                if k in (0x81,0xc1):
                    walls+=1
                else:
                    doors+=1
                # A guard must also reject the endpoints, e.g. a closed
                # door at the current position, including the outer rim.
                probe(x,z,x,z)
                for dx,dz in ((1,0),(0,1)):
                    if dx and x in (0,79) or dz and z in (0,49):
                        continue
                    a=index(x-dx,z-dz)
                    b=index(x+dx,z+dz)
                    if cells[a] in WALLS or cells[b] in WALLS:
                        continue
                    for sign in (-1,1):
                        probe(x-dx*sign,z-dz*sign,x+dx*sign,z+dz*sign)
                        across+=1
            result.append(dict(campaign=camp,floor=floor,walls=walls,doors=doors,across=across))
    total={k:sum(r[k] for r in result) for k in ('walls','doors','across')}
    assert total['doors']==763 and total['walls']==27332
    return dict(total=total,floors=result)


def check_fights(folder,md05,x05):
    from build_game import digest
    from test_05 import collision
    report={}
    for name,before,is_mars in ((GEN,md05,False),(MARS,x05,True)):
        new=(folder/name).read_bytes()
        assert new==build(before,is_mars)
        assert before[0x3f0000:]==new[0x3f0000:]
        for at in (0x113e4,0x257ef6):
            assert all(new[at+(key&63)]==255 for key in (*WALLS,0x85,0x86,0x87))
        cases=attacks(new)
        data=dict(sha256=digest(new),control=attacks(before,True),cases=cases,
                  transitions=transitions(before,new),maps=geometry(new),
                  random=collision(new,bytes(65536)))
        report[name]=data
        print(name,data['maps']['total'],data['transitions'],
              {k:sum(r[k] for r in cases.values()) for k in ('open','shielded','through')},flush=True)
    return report


def play_check(out,x):
    from concurrent.futures import ThreadPoolExecutor
    from verify import compile_probe
    from play import play, stats
    exe=compile_probe(out)
    script='1 0\nsave\n250 16\nsave\n120 128\n90 16\n170 64\n100 32\n50 0\nsave\n'
    def task(args):
        c,r,dc=args
        rows=play(exe,out/(str(c)+r+dc),x,script,c,r,dc)
        assert len(set(q['yaw'] for q in rows))>=10
        assert len(set((q['x'],q['z']) for q in rows))>=10 and stats(rows)[6]==0x2106
        return str(c)+r+dc,stats(rows)
    with ThreadPoolExecutor(4) as pool:
        result=dict(pool.map(task,[(c,r,dc) for c in range(2) for r in ('US','Europe')
                                    for dc in ('enabled','disabled')]))
    (out/'results.json').write_text(json.dumps(result))


def integration(folder,inputs):
    # Reuse the private 04 inputs and the 05 protocol for the original GS0–GS2.
    from build_game import NAME,MD04,digest
    from effects05 import CART_SHA
    from test_05 import STATES,visual,replays
    from verify import verify
    cart=(inputs/NAME).read_bytes()
    md=(inputs/'Cyber-Cop_v39_test04.bin').read_bytes()
    assert digest(cart)==CART_SHA and digest(md)==MD04
    gs=[]
    for i,sha in enumerate(STATES):
        s=(inputs/(NAME[:-4]+'.gs'+str(i))).read_bytes()
        assert digest(s)==sha
        gs.append(s[9336:9336+65536])
    s=(inputs/'Cyber-Cop_39t03_32X_02.gs2').read_bytes()
    assert digest(s)=='ee087179aeec21bbafe787eafc0c12ad4371159f8bc19ed0a5f757e98e4625d1'
    seed=s[9336:9336+65536]
    m,x=[(folder/name).read_bytes() for name in (GEN,MARS)]
    visual(md,m,gs)
    results=replays(folder,cart,md,x,m,gs)
    for k in ('new','gen'):
        assert results[k+'0']['first']==[1787,9280,1787,9300]
        assert results[k+'2']['yaw']>20
        assert all(not results[k+j]['hits'] and not results[k+j]['damage'] for j in ('1','2'))
    assert verify(m,seed,x,folder/'us',20)
    assert verify(m,seed,x,folder/'pal',4,'Europe','enabled')
    play_check(folder/'drive',x)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('md05','mars05','build'):parser.add_argument(key,type=Path)
    parser.add_argument('--integration',type=Path,help='Folder with private 04 and 02 regression inputs')
    args=parser.parse_args()
    if not __debug__:raise SystemExit('Run with assertions enabled')
    folder=args.build.resolve()
    data=check_fights(folder,args.md05.read_bytes(),args.mars05.read_bytes())
    with (folder/'attacks.json').open('x') as out:
        json.dump(data,out,indent=2)
    if args.integration:integration(folder,args.integration)

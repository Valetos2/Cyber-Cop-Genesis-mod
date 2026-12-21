"""Private GX trace for Original campaign 4F GS1. See RENDER_38T20.md.
python trace_20.py cart.bin gx.so big-endian-64k.ram 20.bin prefix [16]
"""
import csv,sys,struct,hashlib,contextlib,io
from pathlib import Path
from collections import Counter
import profile_15 as gx
from probe import Replay

STOCK='98838ed8d69349ab64a99e4a4e0ea72843d47b175b69fda36957283932f0aba9'
ENTRIES=(0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72)
PHASES='reset grid actors sort depth backdrop clear lights dispatch faces sprites done'.split()

def prepare(buf,mod,stock,narrow):
    r=bytearray(buf)
    assert r[0x2606:0x2608]==b'\0\1' and r[0x800:0x802]==b'\0\0'
    assert r[0x2622:0x2628].hex()=='2c9300ee0ec6' and r[0x260c:0x260e].hex()=='03f0'
    if stock:
        # Restore empty cells at the lamp insertions, not arbitrary 82 bytes.
        p=struct.unpack_from('>I',mod,0x24839c+4)[0]
        ids=struct.unpack_from('>160H',mod,p)
        lights=set(ids[:ids.index(0xffff)])
        assert len(lights)==146 and lights=={i for i,x in enumerate(r[0x305a:0x3ffa]) if x==0x82}
        for i in lights:r[0x305a+i]=0
        for address in (0x284c,0x296c):
            r[address:address+32]=gx.rom[0x10bfc:0x10c1c]
    # The unmodified cartridge hardcodes 70, not 70+pitch.
    if stock or narrow:
        r[0x1a8:0x1aa]=bytes(2)
        r[0x1c0:0x1c2]=b'\0F'
        r[0xf0c:0xf0e]=b'\x10\0'
    r[0x2240:0x2242]=bytes(2)
    r[0x23b0:0x23b2]=b'\xff\xff'
    return bytes(r)

def trace(prefix,buf):
    def ram(a,n):
        return gx.np.frombuffer(gx.c.string_at(gx.base+a,n),gx.np.uint16).byteswap().tobytes()
    gx.r.ram=buf
    with contextlib.redirect_stdout(io.StringIO()):
        expected=gx.measure()
    goal=gx.tick.value//7
    check=Replay(sys.argv[1],sys.argv[3])
    check.u.mem_write(0xffff0000,buf)
    gx.c.memmove(gx.base,gx.np.frombuffer(buf,gx.np.uint16).byteswap().tobytes(),65536)
    for i in range(15):gx.put(i,0)
    gx.put(17,0x2700)
    gx.tick.value=0
    q=0
    frames=[]
    counts=Counter()
    spent=Counter()
    cells={}
    actors=[]
    def snapshot(at):
        v=(at,phase,counts['proj'],counts['faces'],counts['sprites'],len(cells))
        frames.append(struct.pack('<6i',*v)+ram(0x8934,12288))
    for stage,entry in enumerate(ENTRIES):
        phase=stage
        gx.put(15,0xfffffe00)
        gx.wr(0xfe00,0x1efff0,4)
        gx.put(16,entry)
        for _ in range(600000):
            pc=gx.pc.value
            if pc==0x1efff0:break
            t=gx.tick.value
            if pc==0xcf02 and stage==1:
                k=(gx.get(11)&65535)-0x305a
                assert 0<=k<4000 and buf[0x305a+k]==0x81
                cells.setdefault(k,t//7)
            if pc==0x4c86:counts['proj']+=1
            if pc==0xcf9c:
                fn=gx.get(12)
                if fn==0xe6e0:phase=10
                elif fn!=0xb426:
                    phase=9
                    counts['faces']+=1
            if pc==0xe81c:
                counts['sprites']+=1
                actors.append(gx.word((gx.get(8)&65535)+32))
            if pc==0xcf9e:phase=8
            if t>=7*q:
                snapshot(q)
                q+=10000
            gx.step(t+1)
            spent[phase]+=gx.tick.value-t
        else:raise RuntimeError(hex(pc))
        check.run(entry)
    phase=11
    snapshot(gx.tick.value//7)
    assert gx.tick.value//7==goal
    for a,n in ((0x8934,12288),(0x2d40,512),(0x23b2,160)):
        assert ram(a,n)==expected[a:a+n]==check.u.mem_read(0xffff0000+a,n)
    print(prefix,goal,counts,actors,len(cells),flush=True)
    Path(prefix+'.dat').write_bytes(b''.join(frames))
    Path(prefix+'.bg').write_bytes(buf[0x284c:0x286c]+bytes(2)+gx.rom[0x10c1c:0x10c2a]+ram(0x2d40,512))
    Path(prefix+'.grid').write_bytes(buf[0x305a:0x3ffa])
    with open(prefix+'.cells','w') as f:
        for i,t in cells.items():print(i%80,49-i//80,t,file=f)
    with open(prefix+'.csv','w') as f:
        out=csv.writer(f)
        out.writerow(('phase','clocks'))
        for i,name in enumerate(PHASES[:-1]):out.writerow((name,spent[i]//7))
        out.writerow(('total',goal))

if __name__=='__main__':
    mod=Path(sys.argv[4]).read_bytes()
    stock=hashlib.sha256(gx.rom).hexdigest()==STOCK
    assert (stock or gx.rom==mod) and mod[0x1f98ce:0x1f98d3]==b'38t20'
    trace(sys.argv[5],prepare(gx.r.ram,mod,stock,sys.argv[6:]==['16']))

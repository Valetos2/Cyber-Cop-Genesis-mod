"""Private LAB04 GS1 at the seam. No saved data in the repository."""
import sys
import tempfile
from pathlib import Path
from probe import Replay
from unicorn import UC_HOOK_CODE

def test(before,after,gs):
    ram = Path(gs).read_bytes()[0x2478:0x12478]
    assert int.from_bytes(ram[0x2622:0x2624],'big')==6002
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'state.ram'
        path.write_bytes(ram)
        old,r=[Replay(s,path) for s in (before,after)]
    args=(1,6002,4577,776,13,3)
    p=old.scene(*args,reach=20)
    assert p.count(6)==64
    on=r.scene(*args,reach=20)
    if on!=bytes([102])*12288:
        # LAB07: a shared edge darkens exactly one pixel per row.
        assert set(on)<={0x66,0x65,0x56}
        assert all(sum(x!=0x66 for j in range(24)
                       for x in on[j*512+4*y:j*512+4*y+4])==1 for y in range(128))
        clean=r.ram
        r.ram=clean[:0xf16]+b'\xff'+clean[0xf17:]
        assert r.scene(*args,reach=20)==bytes([102])*12288
        r.ram=clean
    assert old.rd(0x23b2)==r.rd(0x23b2)==0
    assert old.u.mem_read(0xffff40ce,192)==r.u.mem_read(0xffff40ce,192)
    def restored(u,pc,size,user):
        assert r.rd(0x2622)==r.rd(0xf20) and r.rd(0x2626)==r.rd(0xf22)
        assert not r.rd(0xf24,1)
        r.calls['restored']+=1
    r.u.hook_add(UC_HOOK_CODE,restored,begin=0xb46e,end=0xb46e)
    count=0
    for off in [0,1,8,12,16,24,32,40,48,56,64,80,96,112,128]:
        for a in range(704,833,8):
            for z in range(0,256,16):
                x=5888+off
                p=r.scene(3,x,4352+z,a,13,3,reach=20)
                assert all(b>>4 and b&15 for b in set(p)),(off,a,z)
                assert r.calls['restored']==1
                assert r.rd(0x441a)==x and r.rd(0x441e)==4352+z
                # The player callback must be able to advance the bob for next frame.
                for src,dst,table in [(0x441a,0x2622,0xb030),(0x441e,0x2626,0xb050)]:
                    delta=int.from_bytes(r.u.mem_read(table+r.rd(0x221a),2),'big',signed=True)
                    assert r.rd(dst)==r.rd(src)+delta
                count+=1
    print('PASS seam, depth, camera restore and near-wall views:',count)

if __name__=='__main__':
    test(*sys.argv[1:])

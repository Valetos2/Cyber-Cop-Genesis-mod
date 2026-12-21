"""Use actual LAB bytes in the v38 CPU fixtures. Args v37.bin LAB.bin."""
import sys,runpy
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'v38'
sys.path.insert(0,str(src))
import build
data=Path(sys.argv[2]).read_bytes()
build.build=lambda old:data
from test_psi_input import verify,click,start,PSI,HEAD,EYES,FIRE,UI,HUMAN
from test_storage import rd,w,run
for camp in (0,1):
    verify(camp)
    u=start(camp)
    w(u,HUMAN,255,1)
    w(u,0xffff0104,255,1)
    w(u,PSI,32)
    run(u,0x6ab2)
    assert rd(u,PSI)==0
    w(u,0xffff0104,0,1)
    w(u,0xffff0f14,255,1)
    w(u,PSI,1)
    run(u,0x32e0)
    assert rd(u,PSI)==32
    for i in range(8):
        w(u,PSI,0)
        w(u,0xffff2f92,10)
        w(u,0xffff2a24,2)
        w(u,0xffff2a23,5,1)
        w(u,0xffff26fb,0,1)
        w(u,0xffff26e5,0,1)
        click(u,HEAD)
        for k,pos in enumerate(EYES):
            for _ in range(1+((i>>k)&1)):
                click(u,pos)
        power=rd(u,0xffff2a26)
        click(u,FIRE)
        assert not rd(u,UI) and rd(u,PSI)==32
        assert rd(u,0xffff2a24)==2+(i==2)-(i==3)
        assert rd(u,0xffff2a23,1)==5+(i==5)-(i==6)
        assert bool(rd(u,0xffff26e5,1))==(i==0)
        assert bool(rd(u,0xffff26fb,1))==(i==4)
        if i==1:assert rd(u,0xffff2f92)==5
        if i==4:assert rd(u,0xffff2728)==512
        if i==7:assert rd(u,0xffff2a26)==power
    w(u,0xffff0f14,0,1)
    run(u,0x6ab2)
    assert rd(u,PSI)==0
    print('PASS 8 unlimited actions, heal, PSI reset',camp)
for f in ('test_robot_range','test_psi_actors'):
    runpy.run_path(str(src/(f+'.py')),run_name='__main__')

from test_robot_range import spawn,setup,MAP,P,X,Z,A0
for cells in (1,4,5,7):
    u=setup(1,9)
    a=spawn(u)
    w(u,MAP+24*80+40,0,1)
    w(u,P+8,X)
    w(u,P+12,Z+cells*256)
    w(u,P+10,0xc0)
    assert rd(u,a+0x1a)==15
    run(u,0x6ac2)
    b=u.reg_read(A0)
    assert rd(u,b+2)==0x8015 and rd(u,b+0x1a)==25
    run(u,0x76de)
    assert rd(u,a+2)==(0x1d if cells<=5 else 0x801d)
    assert rd(u,a+0x1a)==(65526 if cells<=5 else 15)
print('PASS Eye vs 1D at 1/4/5/7 cells')

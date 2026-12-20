"""38t9. Run with the same ILGL and v37 arguments as test_equipment."""
from itertools import product
from test_equipment import start, frame, VIEW, FOCUS, P, MODE, N, ITEM
from test_storage import rd, run, w
from unicorn import UC_HOOK_CODE

UI, HUMAN, PSI = 0xffff0890, 0xffff26f3, 0xffff2a34
HEAD = (27,20)
EYES = ((288,40),(280,56),(296,56))
FIRE = (290,116)


def click(u,p):
    for held,edge in ((1,1),(1,0),(0,0)):
        frame(u,p,held,edge)


def press(u,k):
    for old,new in ((255,255-k),(255-k,255-k),(255-k,255)):
        w(u,0xffff0004,new)
        w(u,0xffff0006,old)
        run(u,0x53ea)


def verify(camp):
    u = start(camp)
    w(u,HUMAN,255,1)
    called = []
    u.hook_add(UC_HOOK_CODE,lambda c,p,*_:called.append(p),begin=0x69e2,end=0x69e2)
    for charge in (29,30,31,32):
        for states in product(range(3),repeat=3):
            w(u,PSI,charge)
            w(u,0xffff2a24,2)
            w(u,0xffff2a23,5,1)
            w(u,0xffff26fb,0,1)
            w(u,0xffff26e5,0,1)
            w(u,0xffff7c98,0xffff7c9c,4)  # Eye: actor pool full
            click(u,HEAD)
            assert rd(u,UI+3,3)==0 and rd(u,UI,1)
            for pos,n in zip(EYES,states):
                for _ in range(n):
                    click(u,pos)
            assert tuple(u.mem_read(UI+3,3))==states
            click(u,FIRE)
            if charge==29:
                assert rd(u,UI,1) and rd(u,0xffff7d1c)==0x35
                click(u,HEAD)
            assert not rd(u,UI)
            cast = min(states)>0 and charge>=30
            assert rd(u,PSI)==(0 if cast else charge)
            if cast:
                top,left,right=states
                i=(top-1)+2*(left-1)+4*(right-1)
                assert rd(u,0xffff2a24)==2+(i==2)-(i==3)
                assert rd(u,0xffff2a23,1)==5+(i==5)-(i==6)
                assert bool(rd(u,0xffff26e5,1))==(i==0)
                assert bool(rd(u,0xffff26fb,1))==(i==4)
                assert rd(u,0xffff7d1c)==0x2f
    assert not called  # never jump through the stale ST selector
    w(u,HUMAN,0,1)
    click(u,HEAD)
    assert not rd(u,UI)
    w(u,HUMAN,255,1)
    click(u,HEAD)
    for v in (0x8358,0x87c8,0x77a8):
        w(u,VIEW,v,4)
        before = rd(u,ITEM),rd(u,UI,4)
        for pos in (HEAD,*EYES,FIRE):
            click(u,pos)
        assert before==(rd(u,ITEM),rd(u,UI,4))
    w(u,VIEW,0x2106,4)
    click(u,HEAD)
    w(u,N,0)
    w(u,P,0)
    w(u,MODE,255,1)
    # All nine native inventory nodes (both scroll halves included).
    for node in range(0x561c,0x56bd,20):
        w(u,FOCUS,node,4)
        press(u,1)
        assert rd(u,UI+1,1)==1 and rd(u,FOCUS,4)==node
        # Check before native idle validation skips any disabled slot.
        w(u,0xffff0004,253)
        w(u,0xffff0006,255)
        run(u,0x53ea)
        assert not rd(u,UI) and rd(u,FOCUS,4)==node
    w(u,HUMAN,0,1)
    press(u,1)
    assert not rd(u,UI)
    w(u,HUMAN,255,1)
    w(u,FOCUS,0x566c,4)
    w(u,0xffff214c,1)
    w(u,0xffff0006,239)
    w(u,0xffff0004,254)
    run(u,0x53ea)
    assert not rd(u,UI) and not rd(u,0xffff214c)
    press(u,1)
    press(u,16)
    for k,target in [(2,3),(8,4),(2,5),(1,4),(4,3),(2,5),(1,3),(1,2)]:
        press(u,k)
        assert rd(u,UI+1,1)==target
    run(u,0x1f290e)
    assert not rd(u,UI) and not rd(u,MODE,1)
    w(u,MODE,255,1)
    press(u,1)
    press(u,16)
    assert rd(u,UI,1)
    run(u,0x2f80,0x1612)
    assert not rd(u,UI)
    print('PASS clicks, 108 combinations/charges, panels, all pad slots, repair, exit',camp)


if __name__=='__main__':
    for c in (0,1):
        verify(c)

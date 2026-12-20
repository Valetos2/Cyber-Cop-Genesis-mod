"""38t12. Exercise type 1D decisions from its actual spawn and AI."""
from unicorn.m68k_const import UC_M68K_REG_A0 as A0, UC_M68K_REG_D0 as D0, UC_M68K_REG_D2 as D2
from test_storage import MAP, S, ROM, OLD, rd, run, w
from test_beam import setup

THINK = S['robot36_c8a4']
WALK = S['robot36_c9b8']
ATTACK = S['robot36_c92c']
P = 0xffff4412
X, Z = 0x2880, 0x1980


def spawn(u):
    w(u,MAP+24*80+40,0x8e,1)
    u.reg_write(D0,X)
    u.reg_write(D2,Z)
    run(u,S['robot_spawn36'])
    a=u.reg_read(A0)
    assert rd(u,a+2)==0x801d
    # Finish the scripted exit from the spawn cell.
    w(u,a+0x38,0)
    run(u,S['robot_spawn_walk36'],0xbd5e)
    assert rd(u,a+0x3a,4)==THINK
    return a


def verify():
    u=setup(1,9)
    a=spawn(u)
    w(u,MAP+24*80+40,0,1)
    w(u,P+8,X)
    w(u,P+12,Z+0x1000)
    for depth in (0x2ff,0x300,0xbff,0xc00,0xc01,0x1000,0x2000):
        for seed in range(8):
            w(u,a,depth)
            w(u,a+0x28,0x200)
            w(u,0xffff2294,seed,4)
            u.reg_write(A0,a)
            run(u,THINK,S['robot36_c90c'])
            assert rd(u,a+0x3a,4)==(ATTACK if depth<0x300 else WALK)
            assert rd(u,a+0x28)==0
            assert rd(u,0xffff2294,4)==seed
    run(u,0x6ab2)
    u.reg_write(A0,a)
    run(u,THINK,S['robot36_c90c'])
    assert rd(u,0xffff2728)==511
    # Starting the attack and delivering a hit are independent tests.
    for delta in (0x200,0x201):
        w(u,P+12,Z+delta)
        w(u,a+0x34,4)
        w(u,0xffff2702,0)
        u.reg_write(A0,a)
        run(u,ATTACK,S['robot36_c978'])
        assert bool(rd(u,0xffff2702))==(delta==0x200)
    assert ROM[0xc8a4:0xca60]==OLD[0xc8a4:0xca60]
    print('PASS Mission spawn, 56 decisions, panic, melee limits, native 1A intact')


if __name__=='__main__':
    verify()

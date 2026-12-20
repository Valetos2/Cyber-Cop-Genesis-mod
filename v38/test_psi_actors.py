"""38t10: python v38/test_psi_actors.py v37.bin with local ILGL."""
from test_beam import setup
from test_storage import rd,w,run,MAP
from test_robot_blast import explode
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0 as A0, UC_M68K_REG_D0 as D0, UC_M68K_REG_D2 as D2

P=0xffff4412


def case(mode, campaign=1):
    u=setup(campaign,12)
    # Fixed overlap, bypass random placement and the grenade flight.
    x,z=0x2880,0x1980
    w(u,P+8,x);w(u,P+12,z);w(u,P+10,0xc0)
    w(u,MAP+24*80+40,0,1)
    if mode.startswith('bot'):
        run(u,0xa3ea)
    else:
        u.reg_write(D0,x);u.reg_write(D2,z)
        run(u,0xa4ec)
    a=u.reg_read(A0)
    if mode=='bot_low':
        w(u,a+10,0x130)
        w(u,a+0x3a,0xbb7e,4)
    if mode=='bot_floor':
        w(u,a+10,0x21)
        run(u,0xbbf6,0xbd5e)
    if mode=='slime_low':
        w(u,a+10,0x130)
    if mode=='slime_floor':
        w(u,P+8,x+0x1000)
        run(u,0xa5e2,0xa62e)
        w(u,P+8,x)
    return u,a


def hit(mode,weapon):
    u,a=case(mode)
    if weapon=='bomb':
        explode(u,a)
    elif weapon=='eye':
        run(u,0x763c)
        run(u,0x76de)
    else:
        w(u,0xffff2172,0x8016 if weapon=='grenade' else 0x8017)
        run(u,0x8058)
        e=u.reg_read(A0)
        run(u,0x818e,0x81ba)
        run(u,rd(u,e+0x3a,4))
    result=rd(u,a+2),rd(u,a+0x3a,4)
    if weapon=='stun' and mode.endswith('_floor'):
        # Run the next real motion calculation up to the obstacle test.
        u.reg_write(A0,a)
        w(u,a+0x28,0)
        w(u,a+0x2a,0x4000)
        run(u,0xbd66,0xbd92)
        assert bool((u.reg_read(D0)|u.reg_read(D2)) & 0xffff) == (mode=='bot_floor')
        assert not rd(u,a+2)&0x200
    return result


def panic():
    u,a=case('slime_floor')
    run(u,0x6ab2)
    # Force the exact shot tick; a blocked shot must skip projectile creation.
    fired=[]
    u.hook_add(UC_HOOK_CODE,lambda c,p,*_:fired.append(p),begin=0xca72,end=0xca72)
    for pc,stage,skip in ((0xc21a,4,0xc256),(0xc342,2,0xc388),(0xc57a,6,0xc5c2)):
        for on in (0,1):
            w(u,0xffff26fb,on,1)
            w(u,a+0x34,stage)
            u.reg_write(A0,a)
            run(u,pc,skip if on else 0xca72)
            assert not fired
    assert rd(u,0xffff2728)==512
    for alarm in (0,1):
        w(u,0xffff29ba,alarm)
        w(u,a+0x38,0)
        u.reg_write(A0,a)
        run(u,0xa62e,0xa654)
        assert rd(u,0xffff2728)==512-alarm
    for _ in range(511):
        run(u,0xbc16)
    assert rd(u,0xffff26fb,1) and not rd(u,0xffff2728)
    run(u,0xbc16)
    assert not rd(u,0xffff26fb,1)


if __name__=='__main__':
    drop=(0x8010,0xbb7e)
    dead=(0x10,0xaac0)
    burst=(0x114,0xa6ce)
    drip=(0x8114,0xa594)
    tagged=(0x8314,0xa594)
    expected={
        'bot':[(0x8010,0xb960),drop,(0x8010,0xb960),drop],
        'bot_low':[dead,dead,drop,dead],
        'bot_floor':[dead,dead,(0x8010,0xbc54),dead],
        'slime':[drip,drip,tagged,drip],
        'slime_low':[drip,drip,tagged,drip],
        'slime_floor':[burst,burst,(0x8314,0xa62e),burst],
    }
    for mode,outcomes in expected.items():
        for weapon,result in zip(('grenade','bomb','stun','eye'),outcomes):
            got=hit(mode,weapon)
            assert result==got,(mode,weapon,got)
    panic()
    print('PASS 24 actor hits; alarm gate and shared panic counter')

"""38t12. Run python v38/test_ambient.py v37.bin with the build ILGL."""
from test_beam import setup
from test_storage import rd, run, w, MAP
from test_psi_actors import case
from unicorn.m68k_const import UC_M68K_REG_A0


def spawn(campaign,floor,odd):
    u=setup(campaign,floor)
    # Choose a legal empty cell under a deterministic RNG for the slime.
    # Do not call the constructor or set the callback by hand.
    w(u,0xffff441a,0x2880)
    w(u,0xffff441e,0x1980)
    w(u,0xffff2294,0,4)
    w(u,MAP+(49-18)*80+33,0,1)
    w(u,0xffff2798,odd)
    before=rd(u,0xffff7c98,4)
    run(u,0x3392)
    after=rd(u,0xffff7c98,4)
    if floor==6:
        assert before==after
        return
    assert before-after==4, (campaign,floor,odd)
    actor=rd(u,after,4)
    slime=floor>=12 or (floor>=4 and odd)
    assert rd(u,actor+2)==(0x8114 if slime else 0x8010)
    assert rd(u,actor+0x3a,4)==(0xa594 if slime else 0xb960)


P=0xffff4412


def prepare(mode,campaign,armor,invincible):
    u,a=case(mode,campaign)
    w(u,P+2,0x8002)
    w(u,P+0x2c,120)
    w(u,P+0x2e,0xc0)
    w(u,0xffff2a24,armor)
    w(u,0xffff0106,int(invincible),1)
    w(u,0xffff2294,1,4)
    for i in range(10):
        w(u,0xffff2f90+i*8,100)
        w(u,0xffff2f92+i*8,0)
    return u,a


def damage(u):
    return sum(rd(u,0xffff2f92+i*8) for i in range(10))


def slime(c,armor,invincible,amount):
    u,a=prepare('slime_floor',c,armor,invincible)
    for tick in range(16):
        # Pin the slime to the player. Keep RNG off the random death roll.
        w(u,0xffff2294,1,4)
        u.reg_write(UC_M68K_REG_A0,a)
        run(u,0xa62e,0xbd5e)
        assert damage(u)==amount*(1+int(tick==15)), (tick,damage(u))
        assert rd(u,a+2)==0x8114 and rd(u,0xffff2732)==1
        assert rd(u,a+0x38)==15
    # Normal death still frees exactly one place.
    w(u,0xffff2294,0x00470000,4)
    u.reg_write(UC_M68K_REG_A0,a)
    run(u,0xa690,0xbd5e)
    assert rd(u,a+0x3a,4)==0xa6ce
    for tick in range(6):
        u.reg_write(UC_M68K_REG_A0,a)
        run(u,0xa6ce,0xbd5e if tick!=5 else 0x1efff0)
    assert not rd(u,a+2) and not rd(u,0xffff2732)


def bot(c,armor,invincible,amount):
    u,a=prepare('bot_floor',c,armor,invincible)
    # A previous bot is already attached, re-use the timer only once.
    w(u,0xffff202e,0xbca2,4)
    w(u,0xffff2220,1)
    u.reg_write(UC_M68K_REG_A0,a)
    run(u,0xbc54)
    assert not rd(u,a+2) and not rd(u,0xffff2730)
    assert rd(u,0xffff2220)==50
    for tick in range(51):
        # Force two successful rolls among 50 attempts.
        w(u,0xffff2294,0 if tick in (0,49) else 1,4)
        run(u,0x67ac)
        assert damage(u)==amount*(1+int(tick>=49)), (tick,damage(u))
    assert not any(u.mem_read(0xffff202e,128))


if __name__=='__main__':
    for c in (0,1):
        for f in range(16):
            for bit in (0,1):
                spawn(c,f,bit)
        for armor in range(5):
            for immune in (False,True):
                for actor in (slime,bot):
                    actor(c,armor,immune,0 if immune else max(0,2-armor))
    print('PASS 64 floor selections, 40 contacts, armour 0..4, immunity, cooldown, release')

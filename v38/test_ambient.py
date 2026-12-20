"""38t11. Run python v38/test_ambient.py v37.bin with the build ILGL."""
from test_beam import setup
from test_storage import rd, run, w, MAP
from test_psi_actors import case
from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_D1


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


def contact(armor):
    u,a=case('slime_floor')
    w(u,0xffff2a24,armor)
    w(u,0xffff0106,0,1)
    w(u,0xffff2702,0)
    for i in range(10):
        w(u,0xffff2f90+i*8,100)
        w(u,0xffff2f92+i*8,0)
    u.reg_write(UC_M68K_REG_A0,a)
    u.reg_write(UC_M68K_REG_D1,2)  # collision with player
    run(u,0xa65a)
    assert rd(u,0xffff2702)==0xffff
    assert not sum(rd(u,0xffff2f92+i*8) for i in range(10))
    assert not rd(u,a+2)
    # Native quirk: contact releases the actor without decrementing the cap.
    assert rd(u,0xffff2732)==1


if __name__=='__main__':
    for c in (0,1):
        for f in range(16):
            for bit in (0,1):
                spawn(c,f,bit)
    for armor in range(5):
        contact(armor)
    print('PASS 64 floor dispatches, armour 0..4 and slime contact')

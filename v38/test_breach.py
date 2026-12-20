"""python v38/test_breach.py /path/to/v37.bin /path/to/v38_test02.bin"""
from pathlib import Path
import sys
from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_A5, UC_M68K_REG_D0
from test_storage import (S, ROM, MAP, EMPTY, INV, machine, new, load, rd, w, run,
                          travel, contents, check, save, resume, drop, fill)
from test_respawn import actors, plant, cell, row, VIEW, free, hit
from respawn import BREACH, WORLD, ROWS, POOL


def room(c,f,rom=ROM,sram=EMPTY):
    u=new(c,sram,rom)
    load(u,f)
    return u


def walls(u):
    return {i for i,v in enumerate(u.mem_read(MAP,4000)) if v==0x81}


def arm(u,i):
    # The HUD stub must return with N clear for the caller at $95F4.
    u.mem_write(0x6738,bytes.fromhex('70004e75'))
    u.mem_write(INV,b'\x0b'+b'\xff'*51)
    w(u,0xffff2442,MAP+i,4)
    w(u,0xffff2740,0)
    run(u,0x95f0,0x960a)
    assert rd(u,0xffff2192,4)==MAP+i and cell(u,i)==0x38
    assert rd(u,INV,1)==255


def detonate(u):
    # Enter the timer's scheduled callback, stop before triggering alarm/audio.
    u.reg_write(UC_M68K_REG_A5,0xffff2032)
    run(u,0x96fa,0x977e)


def stock(c):
    u=machine(c)
    u.reg_write(UC_M68K_REG_D0,11)
    u.reg_write(UC_M68K_REG_A0,0xffff441c)
    w(u,0xffff441c+44,0xffff5000,4)
    run(u,0xfd84,0xfdb0)
    assert rd(u,0xffff5000)==65535
    for f in range(16):
        v=room(c,f,T2)
        assert not any((raw&63)==0x38 for raw in contents(v).values())
        u=room(c,f)
        assert u.mem_read(MAP,4000)==v.mem_read(MAP,4000)
        assert actors(u)==actors(v)


def compare(c):
    count=0
    for f in range(16):
        ref=room(c,f,T2)
        holes=free(ref)
        # Compare actual terrain against test02, including clipping at the rim.
        for x,y in [(1,1),(78,1),(1,48),(78,48),(39,25)]:
            i=min(holes,key=lambda p:(p%80-x)**2+(p//80-y)**2)
            v=room(c,f,T2)
            u=room(c,f)
            before=walls(v)
            for t in (u,v):
                arm(t,i)
                if t is u:
                    assert rd(t,BREACH)==65535
                detonate(t)
            assert rd(u,BREACH)==f*4096+i
            # Retain lift panels and exits; Mission uses Amiga terrain outcomes.
            expected=v.mem_read(MAP,4000)
            for j,raw in enumerate(ref.mem_read(MAP,4000)):
                if raw in (0x1b,0xa3):
                    expected[j]=raw
                elif c and raw in (0x9c,0x9d,0x9e) and expected[j]==0:
                    expected[j]={0x9c:0x9c,0x9d:0x5d,0x9e:0x5e}[raw]
            assert u.mem_read(MAP,4000)==expected
            goal=walls(v)
            count+=len(before-goal)
            assert all(0<j%80<79 and 0<j//80<49 for j in before-goal)
            other=5 if f!=5 else 0
            travel(u,other)
            assert walls(u)==walls(room(c,other,T2))
            travel(u,f)
            assert walls(u)==goal,(c,f,i,goal^walls(u))
            travel(u,other)
            w(u,row(f),1)
            w(u,VIEW,0x2106,4)
            run(u,0x3302)
            # Save while away, including both airlock destinations.
            u=resume(c,save(u),other)
            travel(u,f)
            assert walls(u)==goal and rd(u,row(f))==0
            assert actors(u)==actors(ref)
    print('PASS 80 native blast comparisons + travel, expired rows, cold return:',c,count,flush=True)


def warehouse(c,sram):
    f=0 if c==0 else 15
    u=room(c,f,sram=sram)
    original=walls(u)
    at=min(free(u),key=lambda p:(p%80-40)**2+(p//80-25)**2)
    arm(u,at)
    detonate(u)
    goal=walls(u)
    cells=sorted(original-goal)
    assert len(cells)>=2
    pickups=contents(u)
    drop(u,pickups,cells[0],0x67)
    plant(u,cells[1])
    assert cell(u,cells[1])==0x12
    fill(u,pickups,64)
    sram=save(u,1)
    u=resume(c,sram,1)
    travel(u,f)
    assert walls(u)==goal and cell(u,cells[1])==0x12
    check(u,pickups)
    w(u,row(f),1)
    w(u,VIEW,0x2106,4)
    run(u,0x3302)
    travel(u,1)
    travel(u,f)
    assert walls(u)==goal and cell(u,cells[1])==0
    check(u,pickups)
    return save(u), (f,goal,pickups)


def upgrade(c):
    u=room(c,0,T2)
    i=free(u)[0]
    plant(u,i)
    hit(u,u.mem_read(MAP,4000).index(0x89))
    goal=contents(u)
    fill(u,goal,64)
    data=bytearray(save(u,1))
    # Unused padding in an older bank can resemble a valid centre.
    base=c*8192
    data[base+0x1fd3:base+0x1fd7:2]=b'\x07\xf8'
    u=resume(c,bytes(data),1)
    assert rd(u,BREACH)==65535 and rd(u,row(0))>0
    travel(u,0)
    v=resume(c,save(u),0)
    check(v,goal)
    assert rd(v,BREACH)==65535 and cell(v,i)==0x12
    assert walls(v)==walls(room(c,0,T2))
    print('PASS test02 upgrade ignores stale padding, preserves timers, devices and 64 items',c)


def guards(c):
    u=room(c,0)
    arm(u,free(u)[0])
    w(u,0xffff7c98,0xffff7c9c,4)
    run(u,0x96fa)
    assert rd(u,BREACH)==65535
    u=room(c,0)
    arm(u,free(u)[0])
    w(u,0xffff026c,0x100+c)
    detonate(u)
    assert rd(u,BREACH)==65535 and save(u,1)==EMPTY
    w(u,BREACH,0x1234)
    run(u,0x2944)
    assert rd(u,BREACH)==65535


if __name__=='__main__':
    T2 = Path(sys.argv[2]).read_bytes()
    assert T2[S['text36_33']:S['text36_33']+4] == b'38t2'
    sram=EMPTY
    states=[]
    for c in (0,1):
        stock(c)
        guards(c)
        upgrade(c)
        compare(c)
        sram,state=warehouse(c,sram)
        states.append(state)
    for c,(f,goal,pickups) in enumerate(states):
        v=resume(c,sram,f)
        assert walls(v)==goal
        check(v,pickups)
    print('PASS both banks, breach pickups and devices, full warehouses, lab and new-game guards')

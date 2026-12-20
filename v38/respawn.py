"""38t8. GNU binutils (m68k-linux-gnu), Unicorn 2.1.4. No assets in source."""
import ambient
import equipment
import shot
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

START, TABLE = 0x1f4400, 0x1f5000
WORLD = 0xffff1900
ROWS, POOL = 16*22, 160
BREACH = WORLD + ROWS + POOL*2
EXT = BREACH - WORLD + 2
assert EXT <= 695

# Per campaign, build 16 offset-sorted lists of breakable scenery from the
# actual v37 map loader. Never infer cell identity from the mutable live grid.
def scenery(rom, symbols):
    from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
    from unicorn.m68k_const import (UC_CPU_M68K_M68000, UC_M68K_REG_PC,
                                    UC_M68K_REG_SR, UC_M68K_REG_A7)
    data = bytearray(32*4)
    for c in (0,1):
        u = Uc(UC_ARCH_M68K,UC_MODE_BIG_ENDIAN)
        u.ctl_set_cpu_model(UC_CPU_M68K_M68000)
        u.mem_map(0,len(rom))
        u.mem_write(0,rom)
        u.mem_map(0xffff0000,65536)
        u.reg_write(UC_M68K_REG_SR,0x2700)
        u.mem_write(symbols['CAMP'],struct.pack('>H',c))
        damage = symbols['destruction36c_table'] if c else 0x113e4
        for f in range(16):
            u.mem_write(0xffff2606,struct.pack('>H',f))
            for pc in (0x2360,0x2944,0x4882):
                u.reg_write(UC_M68K_REG_A7,0xfffffe00)
                u.mem_write(0xfffffe00,struct.pack('>I',0x1efff0))
                u.emu_start(pc,0x1efff0,count=3000000)
                assert u.reg_read(UC_M68K_REG_PC)==0x1efff0
            struct.pack_into('>I',data,(c*16+f)*4,TABLE+len(data))
            n = 0
            for i,raw in enumerate(u.mem_read(0xffff305a,4000)):
                # Exclude interactive triggers, scripted spawn points and
                # occupied embryo capsules (the latter produce a pickup).
                if raw not in (0x89,0x8a,0x8f,0x90,0x91,0x93,0x94,0x95,
                               0x97,0x99,0x9d,0x9e,0xa0):
                    continue
                broken = rom[damage+(raw&63)]
                assert broken != 255
                data.extend(struct.pack('>HBB',i,raw,broken))
                n += 1
            assert n<=144
            data.extend(b'\xff\xff')
    return data


def install(rom, r, symbols, storage):
    table = scenery(rom,symbols)
    with TemporaryDirectory() as td:
        def tool(name,*args,src=None):
            return subprocess.check_output(['m68k-linux-gnu-'+name,*args],
                    cwd=td,input=src,text=True)
        pre = dict(world=WORLD,pool=WORLD+ROWS,breach=BREACH,slots=WORLD+EXT,
                   mission_damage=symbols['destruction36c_table'],
                   nslots=POOL,table=TABLE,place16=storage['place'],
                   consume=symbols['disruptor_consume17'],fuse=symbols['fuse_tick16'])
        definitions = ''.join(f'.equ {k},0x{v:x}\n' for k,v in pre.items())
        tool('as','-m68000','--register-prefix-optional','-o','code.o','-',
             src=definitions+ASM+equipment.ASM+shot.ASM+ambient.ASM)
        tool('ld','-Ttext',hex(START),'-e','arrive','code.o','-o','code')
        tool('objcopy','-O','binary','-j','.text','code','raw')
        code = Path(td,'raw').read_bytes()
        labels = {s[2]:int(s[0],16) for line in tool('nm','code').splitlines()
                  if len(s:=line.split())==3}
    assert START+len(code)<=TABLE and TABLE+len(table)<=0x1f8000
    assert set(r[START:TABLE+len(table)])=={255}
    r[START:START+len(code)] = code
    r[TABLE:TABLE+len(table)] = table
    equipment.install(r, labels)
    shot.install(r, labels)
    ambient.install(r, labels)
    post = symbols['original_lamps36_done'] + 4
    assert r[post:post+6] == bytes.fromhex('4ef900004966')
    assert r[0x9784:0x978c] == bytes.fromhex('98fc028804430008')
    # Both damage paths also run on an already broken emitter ($4A).
    assert r[0x97e0:0x97ea] == bytes.fromhex('4beb0001421d421d421d')
    assert r[0xab98:0xaba2] == bytes.fromhex('49ea0001421c421c421c')
    assert r[0x97b8:0x97c8] == bytes.fromhex('0c0600086e04421360280c06002367f6')
    assert r[0x97c8:0x97d2] == bytes.fromhex('4bf9000113e41c356000')
    p = symbols['destruction36c_table']
    assert [i for i in range(64) if r[p+i]!=r[0x113e4+i]] == [28,29,30]
    # Keep Parking victory sensors intact in both Bomb and cell-hit paths.
    for damage in (0x113e4, p):
        assert r[damage+0x1b] == 0
        r[damage+0x1b] = 0xff
    assert r[0x4a72:0x4a7a] == bytes.fromhex('d272200013831000')
    assert r[0x983c:0x9842] == bytes.fromhex('2829004a670c')
    assert r[0xaf1c:0xaf22] == bytes.fromhex('08e800020002')
    for p,label in [(0x9784,'record_blast'),(post,'finish_map'),
                    (0x983c,'blast_actor'),
                    (0x4a72,'place_pickup'),
                    (0x97b8,'blast_cell'),
                    (0x97e0,'bomb_beam'),(0xab98,'hit_beam'),
                    (0x4a40,'arrive'),(0x4a80,'snapshot'),(0x3fc2,'spawn'),
                    (0x68d8,'release'),(0x7fe8,'plant'),(0x3302,'tick'),
                    (0x49f0,'beam')]:
        struct.pack_into('>HI',r,p,0x4ef9,labels[label])
    # Disruptor must look up a cell, not apply Eye/grenade damage ($AB72)
    # to the player's position while resolving the target ($AB3E).
    p = symbols['disruptor_place17']+28
    assert r[p:p+6]==bytes.fromhex('4eb90000ab3e')
    struct.pack_into('>I',r,p+2,labels['lookup'])


ASM = """
.text
.globl arrive
.equ floor,0xffff2606
.equ oldfloor,0xffff2608
.equ lab,0xffff026c
.equ grid,0xffff305a
.equ camp,0xffff0800

/* Use the actual Bomb overlap list. A0 is the blast, A1 the victim.
   The Disruptor tail expects A0 = actor and D4 = normalized cell type.
   A second hit must not restart a pending removal. */
blast_actor:
    cmpi.b #0x1c,3(a1)
    bne.s 1f
    btst #2,2(a1)
    bne.s 2f
    move.l a0,-(sp)
    movea.l a1,a0
    moveq #0x12,d4
    jsr 0xaf1c
    movea.l (sp)+,a0
    bra.s 2f
1:  move.l 0x4a(a1),d4
    beq.s 2f
    jmp 0x9842
2:  jmp 0x984e

/* D6 already holds the low six bits. Leave lift panels and the temporary
   open state of lifts/keypads intact: $9D00 needs bit 6 to close them. */
blast_cell:
    cmpi.b #8,d6
    blo.s 1f
    beq.s 2f
    cmpi.b #0x23,d6
    beq.s 2f
    tst.w camp
    beq.s 3f
    lea mission_damage,a5
    jmp 0x97ce
3:  jmp 0x97c8
1:  clr.b (a3)
2:  jmp 0x97ea

/* Preserve the native end pointers. Never clear a pickup, disruptor
   or unrelated cell on the old path, including past the blast edge. */
bomb_beam:
    lea 1(a3),a5
    .rept 3
    cmpi.b #0x4b,(a5)
    bne.s 1f
    clr.b (a5)
1:  addq.l #1,a5
    .endr
    jmp 0x97ea
hit_beam:
    lea 1(a2),a4
    .rept 3
    cmpi.b #0x4b,(a4)
    bne.s 1f
    clr.b (a4)
1:  addq.l #1,a4
    .endr
    rts

/* Only reached on actual detonation, after allocation and removal of
   the armed bomb. A4 is the actual cell, not the player position. */
record_blast:
    tst.w lab
    bne.s 1f
    move.l a4,d0
    subi.l #grid,d0
    cmpi.l #4000,d0
    bhs.s 1f
    move.w d0,breach
    move.w floor,d0
    ror.w #4,d0
    or.w d0,breach
1:  suba.w #648,a4
    subi.w #8,d3
    jmp 0x978c

/* A stored item in a breach must not mask a wall used by $4966 to
   orient an adjacent, surviving door. Delay that store to the second
   placement pass, after clear_square has removed the wall. */
place_pickup:
    add.w (a2,d2.w),d1
    cmpi.b #0x81,(a1,d1.w)
    bne.s 1f
    tst.w lab
    bne.s 1f
    cmpi.w #-1,breach
    beq.s 1f
    move.l d2,-(sp)
    move.w breach,d2
    rol.w #4,d2
    andi.w #15,d2
    cmp.w floor,d2
    movem.l (sp)+,d2
    beq.s 2f
1:  move.b d3,(a1,d1.w)
2:  jmp 0x4a7a

/* All ordinary doors are still $84 here. Remove destroyed ones before
   $4966 can recreate their triggers on top of stored items. Surviving
   doors must still see the original walls for orientation. */
finish_map:
    tst.w lab
    bne.s normal_map
    movem.l d0-d7/a0-a2,-(sp)
    move.w floor,d6
    ror.w #4,d6
    moveq #0,d0
    move.w breach,d0
    eor.w d6,d0
    cmpi.w #4000,d0
    blo.s breached
    movem.l (sp)+,d0-d7/a0-a2
normal_map:
    jmp 0x4966
breached:
    move.w d0,d7
    move.w #0x84,d5
    bsr.s clear_square
    jsr 0x4966
    moveq #0,d0
    move.w d7,d0
    move.w #0x81,d5
    bsr.s clear_square
    bsr put_devices
    /* A surviving door just outside the square can regenerate a trigger
       inside it. Give saved pickups precedence over that trigger. */
    jsr place16
    movem.l (sp)+,d0-d7/a0-a2
    rts

/* D0 = cell offset, D5.b = raw type. Both axes [-8,+7], no outer rim. */
clear_square:
    lea grid,a2
    lea (a2,d0.w),a0
    suba.w #648,a0
    divu.w #80,d0
    move.w d0,d2
    swap d0
    subi.w #8,d0
    subi.w #8,d2
    moveq #15,d4
next_row:
    cmpi.w #1,d2
    blt.s skip_row
    cmpi.w #49,d2
    bge.s break_done
    moveq #0,d3
1:  move.w d0,d1
    add.w d3,d1
    cmpi.w #1,d1
    blt.s 2f
    cmpi.w #79,d1
    bge.s skip_row
    cmp.b (a0,d3.w),d5
    bne.s 2f
    clr.b (a0,d3.w)
2:  addq.w #1,d3
    cmpi.w #16,d3
    blo.s 1b
skip_row:
    lea 80(a0),a0
    addq.w #1,d2
    dbra d4,next_row
break_done:
    rts

/* d7 = floor; a4 = row; a3 = list; a2 = grid; d6 = packed tag */
context:
    move.w d7,d6
    ror.w #4,d6
    move.w d7,d0
    mulu.w #22,d0
    lea world,a4
    adda.w d0,a4
    move.w d7,d0
    tst.w camp
    beq.s 1f
    addi.w #16,d0
1:  lsl.w #2,d0
    lea table,a3
    movea.l (a3,d0.w),a3
    lea grid,a2
    rts

/* Timers run only during the same world updates as the fuse divider.
   Negative means expired; do not touch the loaded room until re-entry. */
tick:
    cmpi.l #0x2106,0xffff26b8
    bne.s 3f
    tst.w lab
    bne.s 3f
    movem.l d0/a0,-(sp)
    lea world,a0
    moveq #15,d0
1:  tst.w (a0)
    ble.s 2f
    subq.w #1,(a0)
    bne.s 2f
    move.w #-1,(a0)
    /* Reclaim devices even when a floor will not be visited again.
       Never modify the live map or free an active actor from a tick. */
    movem.l d0-d1/d6/a0,-(sp)
    moveq #15,d6
    sub.w d0,d6
    ror.w #4,d6
    bsr clear_pool
    movem.l (sp)+,d0-d1/d6/a0
2:  lea 22(a0),a0
    dbra d0,1b
    movem.l (sp)+,d0/a0
3:  jmp fuse

/* Erase only a row marked expired. Shared disruptor entries are
   floor:4, cell:12, with $ffff as the idle sentinel. */
arrive:
    movem.l d0-d7/a0-a6,-(sp)
    lea slots,a0
    moveq #9,d0
1:  clr.l (a0)+
    dbra d0,1b
    tst.w lab
    bne.w arrive_done
    move.w floor,d7
    bsr context
    tst.w (a4)
    bpl.s draw_props
    movea.l a4,a0
    moveq #10,d0
2:  clr.w (a0)+
    dbra d0,2b
    bsr clear_pool
    bra.s arrive_done
draw_props:
    lea 4(a4),a1
    moveq #0,d1
1:  move.w (a3)+,d0
    bmi.s draw_pool
    btst d1,(a1)
    beq.s 2f
    move.b 1(a3),(a2,d0.w)
    cmpi.b #0x8a,(a3)
    bne.s 2f
    lea (a2,d0.w),a0
    clr.b 1(a0)
    clr.b 2(a0)
    clr.b 3(a0)
2:  addq.l #2,a3
    addq.w #1,d1
    btst #3,d1
    beq.s 1b
    addq.l #1,a1
    moveq #0,d1
    bra.s 1b
draw_pool:
    bsr put_devices
arrive_done:
    movem.l (sp)+,d0-d7/a0-a6
    jmp place16

put_devices:
    lea pool,a0
    move.w #nslots-1,d1
1:  move.w (a0)+,d0
    eor.w d6,d0
    cmpi.w #4000,d0
    bhs.s 2f
    tst.b (a2,d0.w)
    beq.s 3f
    /* A trigger just inside the blast may have been regenerated by
       a surviving adjacent door. A device installed there wins. */
    cmpi.b #3,(a2,d0.w)
    beq.s 3f
    cmpi.b #0x43,(a2,d0.w)
    bne.s 2f
3:  move.b #0x12,(a2,d0.w)
2:  dbra d1,1b
    rts

clear_pool:
    lea pool,a0
    move.w #nslots-1,d1
1:  move.w (a0),d0
    eor.w d6,d0
    cmpi.w #4000,d0
    bhs.s 2f
    move.w #-1,(a0)
2:  addq.l #2,a0
    dbra d1,1b
    rts


/* Mirror the original constructor loop, advancing the ordinal even for
   a skipped or failed constructor. Never identify an enemy by its tile. */
spawn:
    movea.l (a5,d7.w),a5
    movem.l d0-d7/a0-a4,-(sp)
    move.w floor,d7
    bsr context
    move.w 2(a4),d5
    moveq #0,d6
    lea slots,a3
1:  move.w (a5)+,d0
    bmi.s 4f
    btst d6,d5
    bne.s 2f
    move.w (a5)+,d2
    movea.l (a5)+,a4
    movem.l d5-d6/a3,-(sp)
    jsr (a4)
    movem.l (sp)+,d5-d6/a3
    bmi.s 3f
    move.l a0,(a3)
    movea.l (a5)+,a4
    movem.l d5-d6/a3,-(sp)
    jsr (a4)
    movem.l (sp)+,d5-d6/a3
    bra.s 5f
2:  addq.l #6,a5
3:  addq.l #4,a5
5:  addq.l #4,a3
    addq.w #1,d6
    bra.s 1b
4:  movem.l (sp)+,d0-d7/a0-a4
    rts

/* A slot can be reused by an unrelated reinforcement or a projectile.
   Retire the binding before the native allocator can reuse it. */
release:
    movem.l d0/a1,-(sp)
    lea slots,a1
    moveq #9,d0
1:  cmpa.l (a1)+,a0
    beq.s 2f
    dbra d0,1b
    bra.s 3f
2:  move.l #-1,-4(a1)
3:  movem.l (sp)+,d0/a1
    movea.l 0xffff7c98,a1
    jmp 0x68de

snapshot:
    movem.l d0-d7/a0-a6,-(sp)
    tst.w lab
    bne.w saved
    move.w oldfloor,d7
    bsr context
    tst.w (a4)
    bmi.w saved
    move.w 2(a4),d5
    lea slots,a0
    moveq #0,d1
1:  move.l (a0)+,d0
    beq.s 3f
    cmpi.l #-1,d0
    beq.s 4f
    movea.l d0,a1
    /* Normal 1C shutdown is reversible. Disruption is final even when
       the sprite has not been submitted enough times to release it. */
    cmpi.b #0x1c,3(a1)
    bne.s normal_health
    btst #2,2(a1)
    bne.s 4f
    bra.s 3f
normal_health:
    tst.w 0x1a(a1)
    bpl.s 3f
4:  bset d1,d5
3:  addq.w #1,d1
    cmpi.w #10,d1
    blo.s 1b
    move.w d5,2(a4)
    lea 4(a4),a1
    moveq #0,d1
props:
    move.w (a3)+,d0
    bmi.s devices
    move.b (a2,d0.w),d2
    cmp.b (a3),d2
    beq.s 1f
    bset d1,(a1)
    moveq #1,d5
1:  addq.l #2,a3
    addq.w #1,d1
    btst #3,d1
    beq.s props
    addq.l #1,a1
    moveq #0,d1
    bra.s props
devices:
    lea pool,a0
    move.w #nslots-1,d1
1:  move.w (a0),d0
    eor.w d6,d0
    cmpi.w #4000,d0
    bhs.s 2f
    cmpi.b #0x12,(a2,d0.w)
    beq.s 3f
    move.w #-1,(a0)
    bra.s 2f
3:  moveq #1,d5
2:  addq.l #2,a0
    dbra d1,1b
    tst.w d5
    beq.s saved
    tst.w (a4)
    bne.s saved
    cmp.w floor,d7
    bne.s arm
    /* At the accepted lift checkpoint the destination has not yet been
       written to floor. A password-only checkpoint must not arm a timer. */
    cmpi.l #0x1f23f6,60(sp)
    bne.s saved
    move.w 0xffff218e,d0
    lea 0x8e58,a0
    cmp.w (a0,d0.w),d7
    beq.s saved
arm:
    move.w d7,d0
    mulu.w #317,d0
    add.w 0xffff2798,d0
    add.w 0xffff2296,d0
    andi.w #1023,d0
    addi.w #4608,d0
    move.w d0,(a4)
saved:
    movem.l (sp)+,d0-d7/a0-a6
    move.w oldfloor,d7
    jmp 0x4a86

/* A disruptor is not a pickup. Refuse before consuming if the pool is
   full. The 12-bit offset is unique even at the edges of the map. */
lookup:
    move.w d2,d1
    lsr.w #8,d1
    add.w d1,d1
    lea 0xffff404a,a2
    move.w (a2,d1.w),d1
    move.w d0,d3
    lsr.w #8,d3
    add.w d3,d1
    lea grid,a2
    adda.w d1,a2
    rts
plant:
    tst.w lab
    bne.s place
    movem.l d0-d2/a0,-(sp)
    move.w floor,d0
    ror.w #4,d0
    move.l a2,d1
    subi.l #grid,d1
    or.w d1,d0
    lea pool,a0
    move.w #nslots-1,d2
1:  cmpi.w #-1,(a0)
    beq.s 2f
    addq.l #2,a0
    dbra d2,1b
    movem.l (sp)+,d0-d2/a0
    rts
2:  move.w d0,(a0)
    movem.l (sp)+,d0-d2/a0
place:
    move.b #0x12,(a2)
    jmp consume

/* A pickup can legally occupy one of three cleared beam cells. Suppress
   the emitter for this visit rather than overwrite that pickup. */
beam:
    .irp off,0,1,2
    move.b \\off(a0),d1
    cmpi.b #0x12,d1
    beq.s 1f
    andi.b #63,d1
    cmpi.b #37,d1
    bhs.s 1f
    .endr
    move.b #0x4b,(a0)
    move.b #0x4b,1(a0)
    jmp 0x49fa
1:  move.b #0x4a,-1(a0)
    jmp 0x4a00
"""

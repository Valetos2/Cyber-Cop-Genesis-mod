"""Separate PSI switch; reuse the native cheat labels, rows and effects."""
def install(r,assemble,jump):
    assert r[0x1f9782:0x1f978c].hex()=='0c79001effff2a346532'
    assert r[0x6ac6:0x6acc].hex()=='4279ffff2a34'
    assert r[0x32e0:0x32e6].hex()=='3039ffff29ac'
    addr=0x1aaa00
    raw,sym=assemble(addr,"""
.equ unlimited,0xffff0f14
.equ charge,0xffff2a34
regen:
 tst.b unlimited
 bne.s full
 move.w 0xffff29ac,d0
 jmp 0x32e6
spent:
 tst.b unlimited
 bne.s full
 clr.w charge
 rts
full:
 move.w #32,charge
 rts
confirm:
 tst.b unlimited
 beq.s native
 bsr.s full
native:
 cmpi.w #30,charge
 jmp 0x1f978a
front_action:
 cmpi.w #1,d1
 blo.s energy
 bhi.s later
 andi.w #0x7c,d4
 beq.s idle
 not.b unlimited
 jmp 0xf68f4
idle:
 jmp 0xf67d4
energy:
 jmp 0xf6838
later:
 subq.w #1,d1
 jmp 0xf684c
front_row:
 lea psi_label(pc),a5
 move.w #0xe30e,d3
 moveq #23,d7
 move.w #0x2000,d6
 jsr 0xffbe
 lea 0xf9e2c,a5
 tst.b unlimited
 beq.s 1f
 lea 0xf9e2f,a5
1:
 move.w #0xe334,d3
 moveq #2,d7
 move.w #0x2000,d6
 jsr 0xffbe
 lea 0xf9e32,a5
 jmp 0xf6970
psi_label: .ascii "infinite psi            "
""")
    assert set(r[addr:addr+len(raw)])=={255}
    r[addr:addr+len(raw)]=raw
    for p,label in [(0x6ac6,'spent'),(0x32e0,'regen'),(0x1f9782,'confirm')]:
        jump(r,p,sym[label])
    assert r[0xf9e14:0xf9e23]==b'infinite energy'
    jump(r,0xf6830,sym['front_action'])
    jump(r,0xf696a,sym['front_row'])
    for p in (0xf680d,0xf681f,0xf68cf):
        assert r[p] in (5,6)
        r[p]+=1
    for p in (0xf6970,0xf6992,0xf69ae,0xf69c6,0xf69e8,0xf6a04,
              0xf6a1c,0xf6a3e,0xf6a5a,0xf6a72,0xf6a9c,0xf6ab2):
        assert r[p:p+2].hex()=='363c'
        r[p+2]+=1

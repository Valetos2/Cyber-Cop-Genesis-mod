"""Generate map-independent candidate streams for ordinary floors."""
import struct
from visibility import lists
from distance import BIAS, STRIDE


def blockers(x,z):
    # A complete transverse slice of the convex hull of both unit
    # squares must be solid. A door, an actor or a hole fails the test.
    # No assumption here about the map at level load or after a blast.
    side=abs(x)>abs(z)
    c,d=(x,z) if side else (z,x)
    n=abs(c)
    cuts=[]
    for k in range(1,n-1):
        m=k if c>0 else -k
        l,h=sorted(((2*k-1)*d,(2*k+1)*d))
        cells=tuple(m-80*t if side else t-80*m for t in range(l//(2*n),1-(-h//(2*n))))
        assert 1<=len(cells)<=3
        cuts.append(cells)
    return sorted(cuts,key=len)[:2]


def install(obj):
    rom=obj.r
    orders=list(lists(rom))
    mask=struct.unpack_from('>I',rom,0x1a5072)[0]
    table=[]
    checks={}
    def stream(points):
        data=bytearray()
        for x,z in points:
            key=x-80*z
            assert -BIAS<=key<=BIAS
            groups=blockers(x,z)
            assert checks.setdefault(key,groups)==groups
            data.extend(struct.pack('>hH',key,((x<<8)+z)&65535))
        data.extend(b'\x7f\xff')
        table.append(obj.add(data))
    for order in orders:stream(order)
    for i in range(128):
        octant=(((i+4)&63)>>3)
        seen=set(orders[octant])
        addr=mask+(octant+8*(i>>6))*STRIDE
        points=[(x,z) for z in range(-28,29) for x in range(-28,29)
                if 196<=x*x+z*z<=784 and (x,z) not in seen
                and rom[addr+x-80*z] & (1<<(i&7))]
        stream(sorted(points,key=lambda p:p[0]**2+p[1]**2))
    tab=obj.add(struct.pack('>136I',*table))
    # One shared, short-circuiting wall test per distinct guard sequence.
    # D7.b holds $81. Every exit leaves Z set iff occluded.
    code=['visible: moveq #1,d3',' rts','covered: moveq #0,d3',' rts']
    names={(): 'visible'}
    for groups in checks.values():
        pattern=tuple(groups)
        if pattern in names:continue
        name='slice'+str(len(names))
        names[pattern]=name
        code.append(name+':')
        for k,g in enumerate(groups):
            final=k==len(groups)-1
            for j,d in enumerate(g):
                code.append(f' cmp.b {d}(a2),d7')
                if j+1<len(g):code.append(' bne.s 1f')
                elif final:code.append(' rts')
                else:code.append(' beq.s 2f')
            code.append('1:')
        code.extend(('2: rts',))
    symbols=obj.asm('\n'.join(code))
    addresses=[symbols[names[tuple(checks.get(d,()))]] for d in range(-BIAS,BIAS+1)]
    guards=obj.add(struct.pack('>'+str(len(addresses))+'I',*addresses))+4*BIAS
    obj.asm(f"""
.equ test,0xffff026c
.equ root,{tab}
.equ guards,{guards}
.equ reach,0xffff0f0c
blast14:
 cmpi.w #0x102,test
 beq.s 1f
 jmp 0x1f44ae
1: jmp 0x1a4000
near14:
 cmpi.w #0x102,test
 bne.s 1f
 jmp 0x1a401c
1: lea 0xffff263a,a0
 btst #1,0xffff0f01
 beq.s native14
 move.w 8(a3),d4
 andi.w #0xff00,d4
 move.w d4,0xffff2612
 move.w 12(a3),d5
 andi.w #0xff00,d5
 move.w d5,0xffff2614
 bsr origin
 bcs.s native14
 move.w 0xffff260c,d0
 addi.w #64,d0
 lsr.w #5,d0
 andi.w #28,d0
 moveq #0,d5
 bra.w common14
native14: jmp 0x3b88
far14:
 jsr 0xf2d88
 cmpi.w #0x102,test
 bne.s 1f
 jmp 0x1a502a
1:
 cmpi.w #0x1000,reach
 bls.s 3f
 movem.l d0-d7/a0-a6,-(sp)
 move.w 0xffff2622,d4
 andi.w #0xff00,d4
 move.w 0xffff2626,d5
 andi.w #0xff00,d5
 bsr.s origin
 bcs.s 2f
 lea 0xffff263a,a0
 move.w 0xffff260c,d0
 lsr.w #2,d0
 andi.w #252,d0
 addi.w #32,d0
 cmpi.w #0x1800,reach
 bne.s 4f
 addi.w #256,d0
4:
 moveq #1,d5
 bsr.s common14
2:
 movem.l (sp)+,d0-d7/a0-a6
3: rts
origin:
 cmpi.w #0x5000,d4
 bhs.s 2f
 cmpi.w #0x3200,d5
 bhs.s 2f
 move.w d4,d0
 lsr.w #8,d0
 lsr.w #8,d5
 or.w d5,d4
 add.w d5,d5
 lea 0xffff404a,a1
 add.w (a1,d5.w),d0
 lea 0xffff305a,a2
 adda.w d0,a2
 moveq #0,d0
 rts
2: ori #1,ccr
 rts
common14:
 lea root,a1
 movea.l (a1,d0.w),a1
 movem.l d7/a6,-(sp)
 lea guards,a6
 moveq #-127,d7
next14:
 move.w (a1)+,d0
 cmpi.w #0x7fff,d0
 beq.w done14
 move.w (a1)+,d1
 moveq #0,d2
 move.b (a2,d0.w),d2
 beq.s next14
 add.w d4,d1
 cmpi.b #50,d1
 bhs.s next14
 cmpi.w #0x5000,d1
 bhs.s next14
 lea (a2,d0.w),a3
 cmp.b d7,d2
 bne.s dynamic14
 btst #1,0xffff0f01
 beq.s target14
 lsl.w #2,d0
 movea.l (a6,d0.w),a5
 jsr (a5)
 beq.s next14
 bra.s target14
dynamic14:
 tst.w d5
 bne.s next14
target14:
 move.w d1,d0
 andi.w #0xff00,d0
 move.w d0,8(a0)
 lsl.w #8,d1
 move.w d1,12(a0)
 tst.w d5
 bne.s distant14
 move.w d2,d3
 andi.w #63,d2
 beq.s next14
 cmpi.w #7,d2
 bhi.s 1f
 cmpi.w #4,d2
 bls.s 1f
 subq.b #1,(a3)
1:
 move.w d3,d0
 lsl.w #2,d2
 lea 0x6588,a5
 movea.l (a5,d2.w),a5
 bra.s emit14
distant14:
 cmpi.l #0xffff6bc8,0xffff5724
 bhs.s done14
 cmpi.l #0xffff51e8,0xffff4fd4
 bhs.s done14
 lea 0xcf02,a5
emit14:
 movem.l d4-d5/d7/a0-a2/a6,-(sp)
 lea 0xffff305a,a2
 jsr (a5)
 movem.l (sp)+,d4-d5/d7/a0-a2/a6
 bra.w next14
done14:
 movem.l (sp)+,d7/a6
 rts
""")
    obj.link(0x9784,'blast14')
    obj.link(0x3b82,'near14')
    obj.link(0x1a5024,'far14')

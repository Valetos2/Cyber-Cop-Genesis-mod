"""Direct 8x8 glyph copies into the sleep framebuffer; incremental Options."""
def install(r, V, W, F, assemble, jump, debug=False):
    text = {}
    def string(s):
        return text.setdefault(s, 'word' + str(len(text)))

    def print_at(s, x, y):
        return f' lea {string(s)}(pc),a0; lea {0xffff8934+x*512+4*y:#x},a1; bsr glyphs\n'

    def flag(addr, x, y, inverse=True):
        a,b = ('on','off') if inverse else ('off','on')
        return (f' lea {string(a)}(pc),a0; tst.b {addr:#x}; beq.s 1f; lea {string(b)}(pc),a0\n'
                f'1: lea {0xffff8934+x*512+4*y:#x},a1; bsr glyphs\n')

    # The old first page was copied at y=32 and shifted up a row by the
    # Lamps patch. Render at the final position and retain the arrow owner.
    s = """
sleep:
 movem.l d0-d7/a0-a6,-(sp)
 jsr 0xdf6a
 cmpi.b #4,0xffff0119
 bhs cheats
"""
    for i,(name,addr) in enumerate(zip(('music','sound fx','wall dithering','wall stripe','lamps'),
                                       (0xffff2710,0xffff2711,None,0xffff0108,0xffff0856))):
        y = 8+i*12
        s += print_at(name,1,y)
        if name=='wall stripe':
            s += (' moveq #0,d0; move.b 0xffff0f16,d0; add.b d0,d0; add.b 0xffff0108,d0; neg.b d0\n'
                  ' andi.w #3,d0; lea styles(pc),a0; mulu.w #5,d0; adda.w d0,a0; lea 0xffffa9e4,a1; bsr glyphs\n')
        elif addr:
            s += flag(addr,16,y)
        else:
            s += f' jsr {V["dither19_index"]:#x}; lsl.w #2,d0; lea dith(pc),a0; adda.w d0,a0; lea 0xffffa9b4,a1; bsr glyphs\n'
    s += print_at('renderer',1,68)
    s += f' lea {string("tilt")}(pc),a0; btst #0,0xffff0f01; bne.s 1f; lea {string("pan")}(pc),a0\n1: lea 0xffffaa44,a1; bsr glyphs\n'
    s += print_at('wall range',1,80)
    s += f' lea {string("20")}(pc),a0; cmpi.w #0x1400,0xffff0f0c; beq.s 2f; lea {string("16")}(pc),a0; blo.s 2f; lea {string("24")}(pc),a0\n2: lea 0xffffaa74,a1; bsr glyphs\n'
    s += ' tst.w 0xffff0226; beq finish\n'
    s += print_at('mouse',1,96)
    s += f' lea {string("on")}(pc),a0; tst.w 0xffff0200; bne.s 1f; lea {string("off")}(pc),a0\n1: lea 0xffffaab4,a1; bsr glyphs; bra finish\n'
    s += 'cheats:\n'
    for i,(name,addr) in enumerate(zip(('infinite energy','infinite psi','infinite battery','invincibility','auto sleep','access level'),
                                       (0xffff0104,0xffff0f14,0xffff0105,0xffff0106,0xffff012c,None))):
        y = (16 if debug else 24)+i*16
        s += print_at(name,1,y)
        if addr:
            s += flag(addr,18,y,False)
    if debug:
        s += print_at('debug hud',1,112)
        s += flag(0xffff0f18,18,112,False)
    s += f"""
 move.w 0xffff26bc,d0
 lsr.w #5,d0
 andi.w #7,d0
 addi.w #27,d0
 lea {0xffffaeb4 if debug else 0xffffaed4:#x},a1
 bsr.s single
finish:
 movem.l (sp)+,d0-d7/a0-a6
 jmp {F['sleep_lamps_draw_native36c']:#x}
glyphs:
 moveq #0,d0
 move.b (a0)+,d0
 bmi.s done
 bsr.s single
 bra.s glyphs
single:
 lsl.w #5,d0
 lea 0x30716,a2
 adda.w d0,a2
 .rept 8
 move.l (a2)+,(a1)+
 .endr
 lea 480(a1),a1
done:
 rts

/* Keep native ASCII and $FFBE. Redraw dynamic fields in place.
 * Wipe only the optional rows when mouse availability changes. */
first:
 jsr {W['options35_max']:#x}
 move.w d2,0xffff0ff0
 jmp {W['options35_draw']:#x}
move_arrow:
 move.w d1,0xffff4416
 cmp.w 0xffff0ff0,d2
 bne.s changed
 jsr {W['options35_arrow']+6:#x}
 jmp {W['options35_loop']:#x}
changed:
 jmp {W['options35_redraw']:#x}
values:
 jsr {W['options35_max']:#x}
 cmp.w 0xffff0ff0,d2
 beq.s fields
 move.w d2,0xffff0ff0
 move.w #0xea0e,d3
wipe:
 move.w d3,-(sp)
 lea 0x1d60e8,a5
 moveq #25,d7
 move.w #0x2000,d6
 jsr 0xffbe
 move.w (sp)+,d3
 addi.w #256,d3
 cmpi.w #0xed0e,d3
 blo.s wipe
fields:
 moveq #0,d0
 jmp 0x185e2c
"""
    def encoded(value):
        return ' .byte ' + ','.join(str(0 if c==' ' else ord(c)-(21 if c.isdigit() else 96)) for c in value) + ',255\n'
    s += 'dith:\n' + ''.join(encoded(t) for t in ('off','2x2','4x4','4x8','bar'))
    s += 'styles:\n' + ''.join(encoded(t) for t in ('both','vert','horz','off '))
    for t,k in text.items():
        s += k + ':\n' + encoded(t)
    raw, sym = assemble(0x1a0000, s)
    assert len(raw) < 0x1000 and r[0x185e2c:0x185e32] == bytes.fromhex('4a39ffff2710')
    # Preserve the cursor overlay data at $1D0000 and the slider graphics.
    lamps = F['sleep_lamps_text36c_0']
    banks = [(0x1a0000,0x1d0000),(0x1d0800,0x1d0f80),(0x1d1000,0x1d4300),
             (0x1d5000,0x1d5400),(0x193000,0x194400),(lamps,lamps+2048)]
    for a,b in banks:
        r[a:b] = (b'\x51\x09'*((b-a)//2) if a >= 0x200000 else b'\xff'*(b-a))
    r[0x1a0000:0x1a0000+len(raw)] = raw
    jump(r, W['sleep_draw_native'], sym['sleep'])
    r[W['mouse_text']:W['mouse_text']+2] = b'\x4e\x75'
    jump(r, W['options35_loop']-28, sym['first'], True)
    jump(r, W['options35_store'], sym['move_arrow'])
    jump(r, W['options35_redraw'], sym['values'], True)
    jump(r, W['options35_exit']+6, sym['values'], True)
    print('sleep bytes reclaimed:', sum(b-a for a,b in banks)-len(raw))

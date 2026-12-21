"""LAB04: pair whole pixels, reuse repeated source rows and packed columns."""
import struct

START = 0x1a6000
DUP = 0x1a9000


def install(rom, assemble, jump):
    # Even/odd refers to the source pixel, NOT the byte in the framebuffer.
    slots = (0xe998, 0xe99c, 0xe9a0, 0xe9a4)
    native = (0xf3ad2, 0xf39cc, 0xf37c0, 0xf38c6)
    assert tuple(struct.unpack_from('>4I', rom, slots[0])) == native
    src = prepare
    for mode in ('down', 'up', 'run'):
        src += f"{mode}_table:\n .long "+','.join(f'{mode}_{t}' for t in ('hh','hl','lh','ll'))+'\n'
        for tag in ('hh','hl','lh','ll','packed','high','low'):
            if mode == 'run':
                src += grouped(tag)
            else:
                src += column(tag, mode=='up')
    src += maps
    for tag in ('left_hi','left_lo','right_hi','right_lo'):
        src += edge(tag)
    raw, sym = assemble(START, src)
    assert START+len(raw) <= DUP
    assert set(rom[START:DUP+512]) == {255}
    rom[START:START+len(raw)] = raw
    # Colour 0 remains transparent, all nonzero nibbles become opaque pairs.
    rom[DUP:DUP+512] = bytes(((p >> shift) & 15)*17 for shift in (4,0) for p in range(256))
    assert rom[0xe8ee:0xe8f4].hex() == '53466b0000a4'
    assert rom[0xe958:0xe95e].hex() == '4a39ffff2705'
    jump(rom, 0xe8ee, sym['begin'])
    jump(rom, 0xe958, sym['finish'])
    for addr, tag in zip((0xe8d6, 0xe8da, 0xe9a8, 0xe9ac),
                         ('left_hi','left_lo','right_hi','right_lo')):
        struct.pack_into('>I', rom, addr, sym[tag])
    # A0 now selects the row strategy for the entire object. Read the
    # actual stride pointer from its saved slot, and index this table.
    assert rom[0xe912:0xe916].hex() == '2a68004e'
    assert rom[0xe92a:0xe92e].hex() == '2a7b206c'
    rom[0xe912:0xe916] = bytes.fromhex('2a6f0104')
    rom[0xe92a:0xe92e] = bytes.fromhex('2a702000')
    assert rom[0xea0c:0xea12].hex() == '3cc3da874845'
    assert rom[0xea42:0xea48].hex() == 'da8348453605'
    jump(rom, 0xea0c, sym['map_x'])
    jump(rom, 0xea42, sym['map_y'])


def dispatch(name, tag):
    other = {'hh':'high','ll':'low','hl':'packed'}.get(tag)
    if other is None:
        return ''
    mode = name.split('_')[0]
    return f' cmpa.l a1,a2; beq.w {mode}_{other}\n'


def sample(tag, up):
    pair = len(tag) == 2
    dup = tag in ('high','low')
    inc = '+' if up else ''
    load = f" move.b (a1){inc},d0\n"
    if dup:
        load += " move.b (a5,d0.w),d0\n"
    if pair:
        load += " and.w d2,d0\n" if tag[0]=='h' else " lsl.b #4,d0\n"
        load += f" move.b (a2){inc},d1\n"
        load += " and.w d3,d1\n" if tag[1]=='l' else " lsr.b #4,d1\n"
        load += " or.b d1,d0\n"
    return load


def column(tag, up):
    name = ('up_' if up else 'down_') + tag
    pair = len(tag) == 2
    dup = tag in ('high','low')
    setup = f" lea {DUP + 256*(tag=='low'):#x},a5" if dup else " lea 0xeb4a,a5"
    step = ' adda.w d7,a1\n' + (' adda.w d7,a2\n' if pair else '')
    load = sample(tag, up)
    out = f"{name}:\n{dispatch(name,tag)}{setup}\n"
    # First delta skips top clipping. Further deltas are 0 or 1 for
    # enlargement. When shrinking they can exceed 1, but are never zero.
    if up:
        out += ' move.w (a4)+,d7\n'+step+f'{name}_sample:\n'
    else:
        out += f'{name}_sample:\n move.w (a4)+,d7\n'+step
    out += load+f" beq.s {name}_skip\n"
    if not dup:
        out += f" move.b (a5,d0.w),d4\n bne.s {name}_mixed\n"
    states = [('opaque',' move.b d0,(a3)\n'),('skip','')]
    if not dup:
        states.append(('mixed',' and.b d4,(a3)\n or.b d0,(a3)\n'))
    for state,store in states:
        label = f"{name}_{state}"
        out += label+':\n'+store+" addq.l #4,a3\n"
        if up:
            out += f""" dbra d5,{label}_next
 rts
{label}_next:
 tst.w (a4)+
 beq.s {label}
 bra.s {name}_sample
"""
        else:
            out += f" dbra d5,{name}_sample\n rts\n"
    return out

# The scaled Y table is shared by all columns. Keep native table intact for
# odd edge pixels. $E8EE/$E958 are the sole entrance/exit of the pair loop.
# At most 128 runs of 4-byte vertical steps. One signed displacement per run.
prepare = """
begin:
 subq.w #1,d6
 bmi.w no_pairs
 move.l a0,-(sp)
 move.l 0x4e(a0),-(sp)
 lea -260(sp),sp
 move.w 0x14(a0),d7
 cmp.w 0x18(a0),d7
 lea down_table(pc),a0
 bge.s ordinary
 lea up_table(pc),a0
 cmpi.w #5,d6
 blo.s ordinary
 move.w 0xffff40b8,d5
 cmpi.w #127,d5
 bhi.s ordinary
 cmpi.w #10,d5
 blo.s ordinary
 lea 0xffff418e,a4
 move.w (a4)+,2(sp)
 lea 4(sp),a5
 moveq #1,d2
 moveq #-4,d0
 subq.w #1,d5
scan:
 tst.w (a4)+
 beq.s again
 move.w d0,(a5)+
 addq.w #1,d2
 moveq #0,d0
again:
 subq.w #4,d0
 dbra d5,scan
 move.w d0,(a5)
 move.w d2,(sp)
 lea run_table(pc),a0
ordinary:
 jmp 0xe8f4
no_pairs:
 rts
finish:
 lea 264(sp),sp
 movea.l (sp)+,a0
 tst.b 0xffff2705
 jmp 0xe95e
"""


def grouped(tag):
    name = 'run_'+tag
    pair = len(tag)==2
    dup = tag in ('high','low')
    # Negative offsets enter the unrolled writes exactly N rows from the
    # tail. No code generated at runtime. A0 holds the launch address for
    # separated columns; otherwise A2 is free. Re-read masks only on a
    # new source row, never for a repeated transparent pair.
    launch = 'a0' if pair else 'a2'
    prefix = f"""
{name}:
{dispatch(name,tag)} move.w 4(sp),d5
 subq.w #1,d5
 lea 8(sp),a4
 adda.w 6(sp),a1
"""
    if pair:
        prefix += " adda.w 6(sp),a2\n move.l a0,-(sp)\n"
    lookup = DUP + 256*(tag=='low') if dup else 0xeb4a
    prefix += f" lea {name}_next(pc),{launch}\n lea {lookup:#x},a5\n"
    writes = ''.join(f' move.b d0,{-4*n}(a3)\n' for n in range(128,0,-1))
    tail = f"{name}_next:\n dbra d5,{name}_row\n"
    if pair:
        tail += " movea.l (sp)+,a0\n"
    tail += " rts\n"
    body = f"{name}_row:\n move.w (a4)+,d7\n suba.w d7,a3\n"
    body += sample(tag, True)
    body += f" beq.s {name}_next\n"
    if not dup:
        body += f" move.b (a5,d0.w),d4\n bne.s {name}_mixed\n"
    body += f" jmp ({launch},d7.w)\n"
    if not dup:
        body += f"""{name}_mixed:
 and.b d4,(a3,d7.w)
 or.b d0,(a3,d7.w)
 addq.w #4,d7
 bne.s {name}_mixed
 bra.s {name}_next
"""
    return writes + tail + prefix + body


def edge(tag):
    """One visible pixel in the first or last destination byte."""
    left = tag.startswith('left')  # left edge writes low half only
    hi = tag.endswith('hi')
    select = (' lsr.b #4,d0' if hi else ' and.w d3,d0') if left else (
        ' and.w d3,d0' if hi else ' lsl.b #4,d0')
    return f"""
{tag}:
 move.b #{0xf0 if left else 15},d4
{tag}_next:
 adda.w (a4)+,a1
 move.b (a1),d0
{select}
 beq.s {tag}_zero
 and.b d4,(a3)
 or.b d0,(a3)
{tag}_zero:
 addq.l #4,a3
 dbra d5,{tag}_next
 rts
"""

# D5 = starting sample (including clipping), D7 = fixed-point step.
# Match the native DBRA bounds, including the last stored entry.
# X stores absolute source columns; Y stores the first index, then deltas.
maps = """
map_x:
 neg.w d0
 lsl.w #3,d0
 lea x_end-8(pc),a1
 jmp (a1,d0.w)
 .rept 193
 swap d5
 move.w d5,(a6)+
 swap d5
 add.l d7,d5
 .endr
x_end:
 rts
map_y:
 add.l d3,d5
 move.w 10(a4),d0
 neg.w d0
 add.w d0,d0
 move.w d0,d3
 lsl.w #2,d0
 add.w d3,d0
 lea y_end-10(pc),a1
 jmp (a1,d0.w)
 .rept 129
 swap d5
 move.w d5,(a6)+
 clr.w d5
 swap d5
 add.l d7,d5
 .endr
y_end:
 rts
"""

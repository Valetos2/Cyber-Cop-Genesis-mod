"""40t08. Patch the credits only, using the previous two local cartridges."""
import argparse
import json
from pathlib import Path

from build import assemble, checksum, l, ptr, sha, w, word

FILES = (
    ('Cyber-Cop_v40_test06.bin',
     '9a5aba36f4720b5237643f837f2411b7887b4daebeb7426356c8788e3e389fc2',
     'Cyber-Cop_v40_test08.bin'),
    ('Cyber-Cop_40t07_32X_07.32x',
     'fa9ce2f1a270ce3750e5f21ed973d6414b87d5d775fc27df813bea8b649039cc',
     'Cyber-Cop_40t08_32X_08.32x'),
)
# v34 symbols credits26 / credits26_text, both 40t01 maps credits40 / native40.
HOOK, TEXT = 0xf8d18, 0xf9fb0
CREDITS, NATIVE = 0x3ef160, 0x3ef228
ROW_HOOK, ROW03 = 0xbe0, 0x3ef664  # 40t03 entry in both symbol maps
FONT = 0x30716
START, LIMIT = 0x3ee28c, 0x3ee400
ASSIST = TEXT + 31 * 40
# The native writer subtracts $60. Reuse tile 38 (comma in the scroll
# font) for this roll, without changing the general character encoding.
DASH = 0x60 + 38
LABEL = b'with openai gpt-6'

CODE = f"""
.text
.globl entry
entry:
    movem.l d0-d7/a0-a6,-(sp)
    tst.w 0xffff08a0
    beq.s english
    | Last row of tile 0 through row 6 of tile 37, only during RU credits.
    lea {hex(FONT + 32 - 4)},a0
    move.w #{37 * 32},d0
    moveq #32,d1
    jsr 0x2580
    lea dash,a0
    bra.s install
english:
    lea dash+4,a0
install:
    moveq #32,d0
    move.w #{38 * 32},d1
    jsr 0x2580
    movem.l (sp)+,d0-d7/a0-a6
    jmp {hex(CREDITS)}

row08:
    | The scroll keeps its text base on the stack. Leave both stories
    | and EN credits on the original 40t03 path.
    cmpi.l #{hex(TEXT)},(sp)
    bne.s original
    tst.w 0xffff08a0
    beq.s original
    | The last scanline of the recycled tile row is still visible at y=0.
    | Delay the write by one row, keeping source and destination together.
    | Use an existing blank line at startup and omit one blank at the tail.
    tst.w d0
    beq.s blank
    subq.w #1,d0
    suba.w #40,a5
    bra.s original
blank:
    lea {hex(TEXT + 2*40)},a5
original:
    jmp {hex(ROW03)}
dash:
    .long 0,0,0,0,0x00ffff00,0,0,0,0
"""

def build08(src, mars):
    assert sha(src) == FILES[mars][1] and checksum(src) == w(src, 0x18e)
    assert src[HOOK:HOOK+6] == word(0x4ef9) + ptr(CREDITS)
    assert src[ROW_HOOK:ROW_HOOK+6] == word(0x4ef9) + ptr(ROW03)
    assert l(src, CREDITS+8) == TEXT
    assert src[TEXT+80:TEXT+120] == b' '*40
    assert src[TEXT+33*40:TEXT+53*40+1] == b' '*800 + bytes(1)
    assert src[NATIVE+0x40:NATIVE+0x44] == bytes.fromhex('04000060')
    assert all(l(src, FONT+32*i-4) == 0 for i in range(1, 39))
    assert src[ASSIST:ASSIST+40] == (b' '*18 + b'and gpt 6 astra').ljust(40)
    assert b',' not in src[TEXT:TEXT+40*33] and len(LABEL) <= 21
    code, symbols = assemble(CODE, START, {})
    assert START+len(code) <= LIMIT
    assert src[START:START+len(code)] == word(0x511e) * (len(code)//2)
    r = bytearray(src)
    r[START:START+len(code)] = code
    r[HOOK+2:HOOK+6] = ptr(symbols['entry'])
    r[ROW_HOOK+2:ROW_HOOK+6] = ptr(symbols['row08'])
    r[ASSIST:ASSIST+40] = (b' '*18 + LABEL.replace(b'-', bytes([DASH]))).ljust(40)
    assert r[0x1f98ce:0x1f98d3] == (b'40t07' if mars else b'40t06')
    r[0x1f98ce:0x1f98d3] = b'40t08'
    for pos in (0x120, 0x150):
        r[pos:pos+48] = (b'Cyber-Cop 40t08' + (b' 32X 08' if mars else b'')).ljust(48)
    r[0x18e:0x190] = word(checksum(r))
    assert len(r) == 0x400000 and r[0x200000:0x220000] == src[0x200000:0x220000]
    return bytes(r), dict(base=sha(src), sha256=sha(r), checksum='%04X' % w(r, 0x18e),
        code_size=len(code), symbols=dict(credits08=symbols['entry'], dash08=symbols['dash'],
        credits26=HOOK, credits40=CREDITS, credits26_text=TEXT, assist08=ASSIST,
        row08=symbols['row08'], row03=ROW03))

if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    arg = argparse.ArgumentParser()
    arg.add_argument('workspace', type=Path)
    arg.add_argument('out', type=Path)
    a = arg.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for i, (before, _, name) in enumerate(FILES):
        dest = a.out / name
        data, info = build08((a.workspace / before).read_bytes(), i)
        for file, buf in [(dest, data), (dest.with_suffix('.json'), json.dumps(info, indent=2).encode())]:
            if file.exists():
                if file.read_bytes() != buf:
                    raise FileExistsError(file)
            else:
                file.write_bytes(buf)
        print(name, info['checksum'], info['sha256'], info['code_size'])

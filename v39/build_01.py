"""39t01. Carry capacity and optional debug readout on the standard v38 ROM."""
import argparse
from pathlib import Path
import hashlib
import struct
import subprocess
import tempfile

BASE = 'a3ee7e1bc7e8c56ab7f31a357e67fc09cecba59ebf5cb67e9b69301db1393016'
# First free address reported by renderlab/build_32.py. See TEST_39T01.md.
START=0x3dda6e
HOOK=0x2d8456
ASM="""
| Only reached after the existing DEBUG HUD. Its MOVEM saved all registers.
| No extra RAM fields or gameplay writes. Redo the same BCD load on demand.
.equ digit,0x2d8482
.equ number,0x2d847e
 jsr 0x6baa
 move.b 0xffff2a18,d7
 ori.b #0x10,ccr
 abcd d7,d7
 move.b 0xffff2a1a,d6
 abcd d6,d7
 ext.w d7
 lsl.w #4,d7
 lea 0xffff9114,a1
 moveq #12,d0
 jsr digit
 move.w d5,d4
 bsr print3
 lea 512(a1),a1
 moveq #13,d0
 jsr digit
 move.w d7,d4
 bsr print3
 lea 512(a1),a1
 cmp.w d7,d5
 bhs.s heavy
 moveq #6,d0
 jsr digit
 move.w d7,d4
 move.w d5,d6
 andi.b #0xef,ccr
 sbcd d6,d4
 ror.w #8,d4
 ror.w #8,d6
 sbcd d6,d4
 ror.w #8,d4
 moveq #1,d6
 andi.b #0xef,ccr
 sbcd d6,d4
 ror.w #8,d4
 moveq #0,d6
 sbcd d6,d4
 ror.w #8,d4
 bra.s delta
heavy:
 moveq #24,d0
 jsr digit
 move.w d5,d4
 move.w d7,d6
 andi.b #0xef,ccr
 sbcd d6,d4
 ror.w #8,d4
 ror.w #8,d6
 sbcd d6,d4
 ror.w #8,d4
 moveq #1,d6
 andi.b #0xef,ccr
 abcd d6,d4
 ror.w #8,d4
 moveq #0,d6
 abcd d6,d4
 ror.w #8,d4
delta:
 bsr print3
 lea 512(a1),a1
 move.w 0xffff2740,d1
 cmpi.w #52,d1
 bhs.s done
 lea 0xffff2f50,a2
 moveq #0,d2
 move.b (a2,d1.w),d2
 bmi.s done
 moveq #9,d0
 btst #6,d2
 beq.s item
 moveq #2,d0
item:
 jsr digit
 jsr 0x9fee
 move.w d3,d4
 bsr print2
done:
 movem.l (sp)+,d0-d7/a0-a6
 rts
print3:
 move.w d4,d0
 lsr.w #8,d0
 andi.w #15,d0
 jsr number
print2:
 move.w d4,d0
 lsr.w #4,d0
 andi.w #15,d0
 jsr number
 move.w d4,d0
 andi.w #15,d0
 jmp number
"""
def asm():
    with tempfile.TemporaryDirectory() as d:
        def tool(n,*args,s=None):
            subprocess.run(['m68k-linux-gnu-'+n,*args],input=s,text=True,cwd=d,check=True)
        tool('as','-m68000','--register-prefix-optional','-o','hud.o','-',s=ASM)
        tool('ld','-Ttext',hex(START),'-e',hex(START),'hud.o','-o','hud')
        tool('objcopy','-O','binary','-j','.text','hud','hud.raw')
        return (Path(d)/'hud.raw').read_bytes()

def build(src):
    if hashlib.sha256(src).hexdigest() != BASE:
        raise ValueError('Expected standard Cyber-Cop v38')
    code = asm()
    data = bytearray(src)

    def replace(p, old, new):
        if len(new) != len(old) or data[p:p+len(old)] != old:
            raise ValueError(f'Unexpected input at {p:#x}')
        data[p:p+len(new)] = new

    # ORI #$10,CCR supplies X=1 to the first ABCD, adding ten to
    # the threshold after the decimal shift. The HUD uses the same rule.
    replace(0x2cbe, bytes.fromhex('023cffef'), bytes.fromhex('003c0010'))
    replace(HOOK, bytes.fromhex('4cdf7fff4e75'), struct.pack('>HI',0x4ef9,START))
    replace(START, bytes.fromhex('511d')*(len(code)//2), code)
    replace(0x1f98ce, b'  v38', b'39t01')
    for p in (0x120,0x150):
        replace(p,b'Cyber-Cop_v38'.ljust(48),b'Cyber-Cop_39t01'.ljust(48))
    total = sum(v for v, in struct.iter_unpack('>H',data[512:])) & 65535
    struct.pack_into('>H',data,398,total)
    return bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    result = build(args.source.read_bytes())
    with args.output.open('xb') as f:
        f.write(result)
    print(result[398:400].hex().upper(),hashlib.sha256(result).hexdigest())

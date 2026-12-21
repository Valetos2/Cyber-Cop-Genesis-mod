"""38t15 / 68000. Private input: verified 38t14 (ordinary campaigns)."""
from pathlib import Path
import hashlib
import struct
import sys
from build_14 import Patch
from build_10 import END, fill, longs, put
from visibility import lists
from live_14 import blockers

BASE='0d9702a8119c744490ee129b5e1254a8457264871734c86f9fbec700b84e2a5e'
START=0x2f50fe


class Update(Patch):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t15'

    def slider(self):
        # $119 is temporarily remapped for painting; $22C is the original ID.
        # The old overlay guard skipped 4..9 only; ID 15 is on that page too.
        self.asm("""
overlay15:
 cmpi.w #15,d0
 beq.s skip
 cmpi.w #4,d0
 blt.s regular
 jmp 0x183ad8
regular: jmp 0x183ae0
skip: jmp 0x183b00
""")
        self.link(0x183ad0,'overlay15')
        # Don't change cheat 15 into the lamps row when unplugging a mouse.
        self.asm("""
removed15:
 cmpi.b #15,0xffff0119
 beq.s stay
 cmpi.b #10,0xffff0119
 bcs.s stay
 jmp 0x1f29de
stay: jmp 0x1f2a24
""")
        self.link(0x1f29d2,'removed15')

    def sentinel(self):
        # The 120th 44-byte record is legal. The optional empty marker
        # *after* it is not: 6BC8 is the next dynamic-object pointer.
        self.asm("""
end_record:
 cmpa.l #0xffff6bc8,a1
 beq.s 1f
 clr.w 2(a1)
1: rts
""")
        for p in (0xb87e,0xcefa,0xcf6a):
            assert self.r[p:p+8]==bytes.fromhex('337c000000024e75')
            self.link(p,'end_record')

def build(source,out,white=False):
    a=Update(Path(source).read_bytes())
    a.slider()
    a.sentinel()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==Path(source).read_bytes()[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(out).write_bytes(a.r)


if __name__=='__main__':build(sys.argv[1],sys.argv[2],'--white' in sys.argv[3:])

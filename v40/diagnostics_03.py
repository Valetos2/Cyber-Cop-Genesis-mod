"""Private, throwaway copies only. Never copy either test cartridge into a release."""
from pathlib import Path
from build import assemble,word,ptr,checksum
from build_03 import FILES
from probe_03 import run
from verify import PLAY, MENU, rows
import json

def audio_cart(data):
    base=0x3eff00
    code,_=assemble("""
    .text
    .globl entry
entry:
    cmpi.w #0x6a12,0xfffffa20
    bne.s done
    clr.w 0xfffffa20
    move.w #43,0xffff7d1c
    clr.w 0xffff7d1e
    jsr 0x150d8
done:
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""",base,{})
    a=bytearray(data)
    assert a[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert a[base:base+len(code)]==word(0x511e)*(len(code)//2)
    a[0x2106:0x210c]=word(0x4ef9)+ptr(base)
    a[base:base+len(code)]=code
    a[398:400]=word(checksum(a))
    return bytes(a)

def menu_cart(data):
    # Simulate both "valid save" return codes. No save is read or written.
    a=bytearray(data)
    for p in (0x1f0452,0x1f046e):
        assert a[p:p+6]==word(0x4eb9)+ptr(0xf7830)
        a[p:p+6]=word(0x7001)+word(0x4e71)*2
    a[398:400]=word(checksum(a))
    return bytes(a)

def diagnostics(root):
    cart=root/'menu-test.bin'
    cart.write_bytes(menu_cart((root/FILES[0][2]).read_bytes()))
    run(root,cart,'both',MENU+'ram menu;'+9*'7 32;27;'+'snap cheats;7 1;90;snap list;ram list;')
    cart=root/'pwm-test.32x'
    cart.write_bytes(audio_cart((root/FILES[1][2]).read_bytes()))
    script=PLAY+'set 2710 ff00;set 7d2c 1;180;ram idle;set fa20 6a12;180;ram once;set fa20 6a12;180;ram twice;'
    for region in ('US','Europe'):
        run(root,cart,'pwm'+region,script,region)

if __name__=='__main__':
    import sys
    diagnostics(Path(sys.argv[1]))

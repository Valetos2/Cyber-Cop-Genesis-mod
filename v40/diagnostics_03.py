"""Private diagnostic copies only. Never package these cartridges."""
from pathlib import Path
from build import assemble,word,ptr,checksum
from build_03 import FILES
from probe_03 import run
from verify import PLAY, MENU

def audio_cart(data):
    base=0x3effc0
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

def all_effects(root):
    # Use the normal COMM sender on an isolated diagnostic image. Skip
    # music and unrelated automatic effects while checking the decoder.
    base=0x3effc0
    code,_=assemble("""
    .text
    .globl entry
entry:
    move.w 0xfffffa20,d0
    beq.s done
    clr.w 0xfffffa20
    jsr 0x3eea2c
done:
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
""",base,{})
    a=bytearray((root/FILES[1][2]).read_bytes())
    assert a[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert a[base:base+len(code)]==word(0x511e)*(len(code)//2)
    a[0x2106:0x210c]=word(0x4ef9)+ptr(base)
    a[base:base+len(code)]=code
    a[398:400]=word(checksum(a))
    cart=root/'bank-test.32x'
    cart.write_bytes(a)
    for region in ('US','Europe'):
        script=PLAY+'set 2710 ffff;set 7d2c 1;160;'
        for i in [*range(36,52),53,54,55,56]:
            script+='set fa20 %x;%d;'%(i,245 if i==45 else 120)
        run(root,cart,'all'+region,script,region)

if __name__=='__main__':
    import sys
    diagnostics(Path(sys.argv[1]))
    all_effects(Path(sys.argv[1]))

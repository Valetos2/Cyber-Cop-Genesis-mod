"""40t06. Local kerning for the two mouse labels and a full-rate 32X FX bank."""
from pathlib import Path
import argparse,json
from build import sha,checksum,l,w,ptr,word,assemble
from assets import enc,ABC
from build_05 import FILES as PREVIOUS
import sound_06

FILES=((PREVIOUS[0][2],'b43613efc6ab47a11032f6fd8c564985fe3fbd415e8638c44789793db1f73929',
        'Cyber-Cop_v40_test06.bin'),
       (PREVIOUS[1][2],'1bf22d4e51191395a71354acb676b4a5854206e8e18ffbee1a3bb616c80be5d6',
        'Cyber-Cop_40t06_32X_06.32x'))
SPARE=0x2445fa
FONT=0x4784c
EXTRA=FONT+48*32
MOUSE=SPARE+216
OPTIONS="""
.text
.globl entry
entry:
    tst.w 0xffff08a0
    beq.s 1f
    | Two temporary tiles immediately above the title font. The shop
    | and small portrait upload their own data when entering those screens.
    movem.l d0-d7/a0-a6,-(sp)
    lea 0x47e4c,a0
    moveq #64,d0
    move.w #0xbe00,d1
    jsr 0x2580
    movem.l (sp)+,d0-d7/a0-a6
1:  lea 0x1d6134,a5
    rts
"""

def mouse(r):
    # Freed 40t01 sleep table. The current one starts at $2468aa.
    assert l(r,0x3ef3b6)==0x2468aa and ptr(SPARE) not in r
    r[SPARE:SPARE+72]=r[EXTRA:EXTRA+72]
    for j in range(3):
        p=0x2451e4+12*j
        assert l(r,p)==EXTRA+j*24 and w(r,p-4)==23
        r[p:p+4]=ptr(SPARE+j*24)
    for k,c in enumerate('ШЬ'):
        src=FONT+32*ABC.index(c)
        dst=EXTRA+32*k
        for y in range(0,32,4):
            row=l(r,src+y)
            assert not row&15
            r[dst+y:dst+y+4]=ptr(row>>4)
    assert r[0x480f7:0x480fc]==enc('МЫШЬ ')
    r[0x480f9:0x480fb]=bytes((176,177))
    assert r[0x246960:0x24696a]==ptr(0x2d81cd)+word(4)+bytes(1+ABC.index(c) for c in 'МЫШЬ')
    r[0x246968:0x24696a]=bytes((49,50))
    code,s=assemble(OPTIONS,MOUSE,{})
    assert MOUSE+len(code)<=0x244740 and r[0x185f4e:0x185f54]==word(0x4bf9)+ptr(0x1d6134)
    r[MOUSE:MOUSE+len(code)]=code
    r[0x185f4e:0x185f54]=word(0x4eb9)+ptr(s['entry'])
    return dict(mouse06=s['entry'],tiles=EXTRA,menu=SPARE)

def build06(src,mars,folder=None):
    assert sha(src)==FILES[mars][1]
    r=bytearray(src)
    symbols=mouse(r)
    audio=sound_06.install(r,folder) if mars else None
    assert r[0x1f98ce:0x1f98d3]==b'40t05'
    r[0x1f98ce:0x1f98d3]=b'40t06'
    for p in (0x120,0x150):
        r[p:p+48]=(b'Cyber-Cop 40t06'+(b' 32X 06' if mars else b'')).ljust(48)
    assert len(r)==0x400000 and r[0x200000:0x220000]==src[0x200000:0x220000]
    r[398:400]=word(checksum(r))
    return bytes(r),dict(checksum='%04X'%w(r,398),sha256=sha(r),base=sha(src),symbols=symbols,audio=audio)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    arg=argparse.ArgumentParser()
    arg.add_argument('workspace',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--effects',type=Path)
    a=arg.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for i,(before,_,name) in enumerate(FILES):
        dest=a.out/name
        data,info=build06((a.workspace/before).read_bytes(),i,
                          a.effects or a.workspace/'private/mars_game05/recapture')
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2))
        print(name,info['sha256'],info['checksum'])

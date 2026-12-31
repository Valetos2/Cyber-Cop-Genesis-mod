"""40t05 pause/front labels, card spacing, 32X audition and original step."""
from pathlib import Path
import argparse,json,struct
from build import sha,checksum,l,w,ptr,word,assemble
from assets import enc,ABC
from build_03 import strip,tiles,labels,FILES as ANCESTORS
from build_04 import FILES as PREVIOUS
from fx45_03 import entry,alternate
from sound_03 import compile_player

FILES=((PREVIOUS[0][2],'cc99a6e307d46944b12666b3d34d8e36627b63f8cb8f3309eba02123444b8054',
        'Cyber-Cop_v40_test05.bin'),
       (PREVIOUS[1][2],'212d23ef04db5e60e4656b195ae0c422f1d7f9952e8c4f33504d64c1f6d87f94',
        'Cyber-Cop_40t05_32X_05.32x'))
# 40t03 symbols carried over into 04. The first 16 bytes of indicator03
# belong to center04. End before password03. Values are 512 bytes apart.
START=0x3ef970
PAUSE=0x3ef994
END=0x3ef9bc
MODES=0x24712e
BRIDGE=0x3eea44
CURSOR=0x3eff92
ARROW="""
.text
.globl entry
entry:
    | Only the gamepad pointer. The first page has signed offsets through
    | $0140. The cheat page already has a separate, one-column inset.
    tst.w 0xffff08a0
    beq.s 1f
    cmpi.w #0x140,d0
    bgt.s 1f
    addi.w #512,d0
1:  jmp 0xf71ea
"""
FRONT={0xf9e14:'ЭНЕРГИЯ',0x1aaab6:'ПСИОНИКА',0xf9e32:'БАТАРЕЯ',0xf9e50:'ЖИЗНИ'}
COMMON="""
.text
.globl entry
entry:
    moveq #2,d7
    move.w #0x2000,d6
    tst.w 0xffff08a0
    beq.s 1f
    | Both callers leave the mode in D1 and three times it in D0.
    | The existing OFF address still selects four Cyrillic glyphs.
    tst.w d1
    beq.s 1f
    lea modes,a5
    add.w d1,d0
    adda.w d0,a5
    moveq #3,d7
1:  rts
.org 36
pause05:
    tst.w 0xffff08a0
    beq.s 1f
    | Move x=192 to x=208. The former x=200 BOTH was an exception.
    | Keep all labels at x=72. The cheat page uses a separate x=208.
    cmpa.l #0xffffa954,a1
    blo.s 1f
    cmpa.l #0xffffaab4,a1
    bhi.s 1f
    adda.w #1024,a1
1:  jmp 0x3ef3ac
"""
AUDITION="""
.text
.globl entry
entry:
    | Only the effects half of the 07..23 dispatch arrives here.
    | D0 is the old FM queue index (effect ID plus one).
    subq.w #1,d0
    st.b 0xffff0804
    jmp 0x3eea2c
"""

def retina(r):
    # Reconstruct the localized DMA image and map each byte back to its
    # position in the owner's existing sparse tile overlay. English is shared.
    data=bytearray(r[0x4d068:0x51428])
    src={}
    a=0x4bfc0
    while w(r,a)!=65535:
        p,size=w(r,a),2*(1+w(r,a+2))
        data[p:p+size]=r[a+4:a+4+size]
        src.update((p+i,a+4+i) for i in range(size))
        a+=4+size
    assert a==0x4c7e0
    changed=[]
    for bank,rows in ((0x9d,range(4,8)),(0xb4,range(1))):
        p=(bank-40)*32
        raw=data[p:p+224]
        pixels=strip(raw)
        for y in rows:
            row=pixels[y]
            # x=143..156 (СЕТ) moves left. Ч starts at 158 and stays put.
            assert row[6]==row[21]==9
            row[6:21]=row[7:21]+[9]
        for j,(old,new) in enumerate(zip(raw,tiles(pixels),strict=True)):
            if new==old:continue
            k=src[p+j]
            assert r[k]==old
            r[k]=new
            changed.append(k)
    assert changed
    return len(changed)

def sleep_table(table):
    b=bytearray()
    for addr,text in table.items():
        b+=ptr(addr)+word(len(text))+bytes(ABC.index(c)+1 if c in ABC else 34 if c=='.' else 0 for c in text)
        if len(b)%2:b+=bytes(1)
    return bytes(b)+ptr(0)

def audio05(r,base,patch):
    assert sha(base)==ANCESTORS[1][1]
    bank=bytes(r[0x3f7100:])
    step,n,d=entry(base[0x3f7100:],18,False)
    old,k,div=entry(bank,18,True)
    assert (k,div)==(n,d)==(539,3)
    p=0x3f7100+(w(bank,18*4)&~7)
    patch(p,old,step)
    new=r[0x3f7100:]
    assert entry(new,18,True)==(step,n,d)
    assert sum(a!=b for a,b in zip(bank,new))==sum(a!=b for a,b in zip(old,step))
    # Keep the existing music dispatcher and entries 24 and 25. 52 is
    # not a menu entry. Validate the entire effects table before redirecting.
    assert [(w(r,p),w(r,p+2)) for p in range(0xf9d0e,0xf9d52,4)]==[(j,1) for j in (*range(36,52),53)]
    assert r[0x3eea2c:0x3eea44].hex()=='3f01323900a1512206410100120033c100a15122321f4e75'
    block,s=assemble(AUDITION,BRIDGE,{})
    assert BRIDGE+len(block)<=0x3eea60
    patch(BRIDGE,bytes(len(block)),block)
    patch(0xf63b0,bytes.fromhex('33c0ffff7d46'),word(0x4ef9)+ptr(s['entry']))
    # The stock menu stop callback must also cancel long one-shots.
    # In gameplay the existing senders still guard 56 with the loop flag.
    oldcode=alternate()
    stop='if(id==56 && v.idx==55){v.left=0;v.idx=56;}'
    assert oldcode.count(stop)==1
    addr,code=compile_player(oldcode.replace(stop,'if(id==56){v.left=v.repeat=0;v.idx=56;}'))
    assert len(code)<=0x3f0
    r[0x3f2304:0x3f2308]=ptr(addr)
    r[0x3f6d10:0x3f7100]=code.ljust(0x3f0,b'\0')
    return dict(player=len(code),step=p,step_codes=n,step_sha=sha(step),bridge=BRIDGE,entry=addr,
                bank_bytes=l(r,0x3dc)-0x5100)

def build05(src,mars,base=None):
    assert sha(src)==FILES[mars][1]
    r=bytearray(src)
    def patch(p,expected,new):
        assert len(new)==len(expected) and r[p:p+len(new)]==expected,(hex(p),len(expected),len(new))
        r[p:p+len(new)]=new

    # Main cheats have independent 24-character records.
    left=set(FRONT)
    for p in range(0x244fc0,0x2455c0,12):
        a=l(src,p)
        if a in FRONT:
            assert w(src,p+4)==23
            patch(l(src,p+8),enc(('БЕСК. '+FRONT[a]).ljust(24)),enc(('БЕСКОН. '+FRONT[a]).ljust(24)))
            left.remove(a)
    assert not left
    table=labels()[1]
    raw=sleep_table(table)
    start=l(src,0x3ef3b6)
    assert start==0x2468aa and start+len(raw)==0x2469fe
    # No mapping for BAR, so it uses the stock English tiles like the 3 grids.
    assert table.pop(0x2d8158)=='ПОЛ'
    for addr in [0x2d81d3,0x2d81e3,0x2d81f0,0x2d8201,0x2d820f]:
        assert '. ' in table[addr]
        table[addr]=table[addr].replace('. ','.')
    patch(start,raw,sleep_table(table).ljust(len(raw),b'\0'))
    assert l(src,0x2d80ae)==PAUSE and src[START:PAUSE]==word(0x4e71)*18
    code,s=assemble(f'.equ modes,{MODES}\n'+COMMON,START,{})
    assert len(code)<=END-START and s['pause05']==PAUSE
    assert src[PAUSE:END].hex()=='4a79ffff08a0671ab3fcffff8be4660692fc0200600cb3fcffffa9e46604d2fc02004ef9003ef3ac'
    r[START:END]=code+word(0x4e71)*((END-START-len(code))//2)
    modes=b''.join(src[p:p+3]+b' ' for p in range(0xf8178,0xf8187,3))
    assert modes==b'off 2x2 4x4 4x8 bar ' and MODES+len(modes)<=0x24714a
    assert src[MODES:MODES+len(modes)]==bytes(len(modes))
    r[MODES:MODES+len(modes)]=modes
    for p in (0x185f34,0xf66d8):
        patch(p,bytes.fromhex('7e023c3c2000'),word(0x4eb9)+ptr(s['entry']))
    cursor,cm=assemble(ARROW,CURSOR,{})
    assert CURSOR+len(cursor)<=0x3effc0
    assert [w(src,0x2d8284+2*i) for i in range(16)]==[
        0xffa0,0xffd0,0,0x30,0x1c0,0x200,0x240,0x280,0x2c0,0x300,0x140,0x60,0x90,0xc0,0x100,0x340]
    patch(CURSOR,word(0x511e)*(len(cursor)//2),cursor)
    patch(0x2d827c,bytes.fromhex('4ef9000f71ea'),word(0x4ef9)+ptr(cm['entry']))
    count=retina(r)
    audio=audio05(r,base,patch) if mars else None
    patch(0x1f98ce,b'40t04',b'40t05')
    for p in (0x120,0x150):
        r[p:p+48]=(b'Cyber-Cop 40t05'+(b' 32X 05' if mars else b'')).ljust(48)
    assert len(r)==0x400000 and r[0x200000:0x220000]==src[0x200000:0x220000]
    r[398:400]=word(checksum(r))
    return bytes(r),dict(checksum='%04X'%w(r,398),sha256=sha(r),base=sha(src),
           symbols=dict(dither05=s['entry'],pause05=s['pause05'],cursor05=cm['entry'],modes=MODES),
           retina_bytes=count,audio=audio)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    arg=argparse.ArgumentParser()
    arg.add_argument('workspace',type=Path)
    arg.add_argument('out',type=Path)
    a=arg.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for i,(before,_,name) in enumerate(FILES):
        dest=a.out/name
        data,info=build05((a.workspace/before).read_bytes(),i,
                          (a.workspace/ANCESTORS[1][0]).read_bytes() if i else None)
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2))
        print(name,info)

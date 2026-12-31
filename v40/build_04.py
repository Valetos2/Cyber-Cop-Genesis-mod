"""40t04 uses the owner's exact 40t03 pair and the 32X 40t02 effect 45."""
from pathlib import Path
import argparse,json
from build import assemble,checksum,sha,word,ptr,l,w
from build_03 import FILES as OLD
from fx45_03 import CART,make

FILES=((OLD[0][2],'b5312c1697c64ce975d28aeae816865785cb6efe033489b0e7ddf22751b36d41',
        'Cyber-Cop_v40_test04.bin'),
       (OLD[1][2],CART,'Cyber-Cop_40t04_32X_04.32x'))
# Symbols indicator03..sleep03draw, panelindex and hudnames in both 03 maps.
SLOT,END,INDEX,NAMES=0x3ef960,0x3ef994,0x2455c4,0x246c1a
CENTER="""
.text
.globl entry
entry:
    | D3 = 45 - (name length - 1). The shared AND below rounds down.
    | In Russian anchor character floor(length/2) at x=176. English
    | keeps its original coordinates. Counts are appended afterwards.
    tst.w 0xffff08a0
    beq.s 1f
    subq.w #1,d3
1:  jmp 0xf9460
"""

def build04(src,mars,old=None):
    assert sha(src)==FILES[mars][1]
    audio=None
    if mars:
        r,audio=make(old,src)
    else:
        r=bytearray(src)
    def patch(p,expected,new):
        assert len(new)==len(expected) and r[p:p+len(new)]==expected,hex(p)
        r[p:p+len(new)]=new

    # Restore direct L pointers for both half-tile displays. Leave the
    # alternate F entry at $9a66 and the separate zero button untouched.
    assert l(src,0x3bc082)==0x9a66 and src.count(ptr(SLOT))==1
    assert l(src,0x3ef7a8)==INDEX and l(src,0x3ef932)==NAMES
    patch(0x9a5e,word(0x4ef9)+ptr(SLOT)+word(0x4e71),bytes.fromhex('d442d44226712000'))
    for i,n in ((0xce,18),(0xd4,19)):
        patch(INDEX+i,bytes([n]),bytes(1))
    # Reuse the now unreferenced indicator03 space for HUD rounding.
    code,labels=assemble(CENTER,SLOT,{})
    assert len(code)<=END-SLOT and l(src,END-4)==0x9a66
    r[SLOT:END]=code+word(0x4e71)*((END-SLOT-len(code))//2)
    assert src[0x1f1bb2:0x1f1bb8].hex()=='363c002d9647'
    assert src[0xf9460:0xf9468].hex()=='0243fffe0643e900'
    patch(0x1f1bb8,word(0x4ef9)+ptr(0xf9460),word(0x4ef9)+ptr(labels['entry']))
    patch(0x1f98ce,b'40t03',b'40t04')
    for p in (0x120,0x150):
        r[p:p+48]=(b'Cyber-Cop 40t04'+(b' 32X 04' if mars else b'')).ljust(48)
    assert len(r)==0x400000 and r[0x200000:0x220000]==src[0x200000:0x220000]
    assert r[NAMES:NAMES+420]==src[NAMES:NAMES+420]
    assert r[0x103f3:0x1060f]==src[0x103f3:0x1060f]
    r[398:400]=word(checksum(r))
    return bytes(r),dict(checksum='%04X'%w(r,398),sha256=sha(r),base=sha(src),
                         symbols=dict(center04=labels['entry'],hudnames=NAMES,panelindex=INDEX),
                         audio_intermediate=audio)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for i,(before,_,name) in enumerate(FILES):
        dest=args.out/name
        data,info=build04((args.workspace/before).read_bytes(),i,
                          (args.workspace/OLD[1][0]).read_bytes() if i else None)
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2))
        print(name,info['checksum'],info['sha256'])

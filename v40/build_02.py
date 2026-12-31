"""Build the 40t02 pair from the owner's 40t01 files, no changes to 40t01."""
from pathlib import Path
import argparse, json
from build import assemble, checksum, ptr, sha, word, w
from assets import enc
from runtime_02 import CODE,fm_release

BASE=0x3ef500
FILES=(
    ('Cyber-Cop_v40_test01.bin','a82e8f4a8f4de0563bd1ce7702c314380d600910a87c8ca661a4fd743ca05bd9','Cyber-Cop_v40_test02.bin'),
    ('Cyber-Cop_40t01_32X_01.32x','798b3bb567b5288696453cfb55f0899bc5eff3c29362a6fdf642e72efea3f5bb','Cyber-Cop_40t02_32X_02.32x'))

def build02(src,mars):
    assert sha(src)==FILES[mars][1]
    result=bytearray(src)
    block,labels=assemble('.equ mars,%d\n'%mars+CODE,BASE,{
        'dedication.bin':enc('ПАМЯТИ'),'name.bin':enc('КЕВИНА БАЛМЕРА')})
    end=BASE+len(block)
    assert end<=0x3f0000 and src[BASE:end]==word(0x511e)*(len(block)//2)
    result[BASE:end]=block
    def patch(p,expected,new):
        prev=bytes.fromhex(expected)
        assert prev==result[p:p+len(prev)] and len(prev)==len(new),hex(p)
        result[p:p+len(new)]=new
    def link(p,expected,label,call=False):
        size=len(bytes.fromhex(expected))
        patch(p,expected,word(0x4eb9 if call else 0x4ef9)+ptr(labels[label])+word(0x4e71)*((size-6)//2))
    link(0x3f0180 if mars else 0x380,'50f9ffff270c','entry',True)
    patch(0x3eee66,'42b9ffff08a0',bytes.fromhex('4279ffff08a2'))
    link(0x1f1a72,'4eb9003eee8a','select02',True)
    link(0x1f1a9a,'4bf900257ede','memorial02')
    patch(0x1f3bd0,'4eb9003ef14a',bytes.fromhex('4eb90000148e'))
    # Fourth tile, high nibble of column 2 and second ink column retained.
    # Only the duplicate shadow pixels in column 3 go back to background.
    q=0x244d0a+3*24
    assert w(src,q)==0xd64 and w(src,q+2)==9
    for y,c in enumerate([2,3,6,4,4]):
        p=q+5+4*y
        assert src[p]==c*17
        if c!=6:result[p]&=0xf0
    link(0xe67c,'c1492f0924494eba00d2','head02')
    patch(0x3bd412,'4bf90000ce9e',word(0x4bf9)+ptr(labels['door02']))
    for p in (0x1f2440,0x3bd168):
        link(p,'308350f9ffff2700','panel02',True)
    link(0x150d8,'4a39ffff2711','sound02')
    link(0x155b2,'4ef9003eea60' if mars else '4a79ffff7d2a','pcm02')
    patch(0x1f98ce,b'40t01'.hex(),b'40t02')
    for p in (0x120,0x150):
        title=b'Cyber-Cop 40t02'+(b' 32X 02' if mars else b'')
        result[p:p+48]=title.ljust(48)
    link(0x1537a,'6100035e2c79ffff7d2051ee0001','release02')
    patch(0x1f829d,'cd4b0c',bytes.fromhex('cd 40 1f'))
    code=fm_release()
    result[0x1f9340:0x1f9340+len(code)]=code
    assert result[0x200000:0x220000]==src[0x200000:0x220000]
    assert result[0x3f0200:]==src[0x3f0200:] and len(result)==0x400000
    result[398:400]=word(checksum(result))
    return bytes(result),dict(sha256=sha(result),checksum=result[398:400].hex().upper(),
                              code_bytes=len(block),symbols=labels)

def main():
    if not __debug__:raise SystemExit('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for i,(before,_,name) in enumerate(FILES):
        dest=args.out/name
        data,info=build02((args.workspace/before).read_bytes(),i)
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
        print(name,info['checksum'],info['sha256'],info['code_bytes'])
if __name__=='__main__':main()

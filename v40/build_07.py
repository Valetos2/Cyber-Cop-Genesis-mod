"""Build the 32X-only 40t07 from the two previous local 32X images."""
import argparse,json,struct
from pathlib import Path
from build import sha,checksum,l,w,word,ptr
from build_06 import FILES as BASE
from sound_03 import sources,encode
import sound_06 as old
import sound_07 as fx

SHA06='26981bb30f547d6ff837a43616a5d87a91d850f71331af6417e750e034396c51'
NAME='Cyber-Cop_40t07_32X_07.32x'
SEG=old.LOADER+52
FIRST=(*old.LOW,48,53,54,55)

def read_bank(cart):
    ram=bytearray(0x40000)
    ram[:0xe000]=cart[0x3f2000:]
    parts=[]
    p=SEG
    while l(cart,p):
        src,dest,size=struct.unpack_from('>III',cart,p)
        src-=0x22000000
        dest-=0x26000000
        assert 0<src<src+4*size<=len(cart) and 0<dest<dest+4*size<0x3e000
        ram[dest:dest+4*size]=cart[src:src+4*size]
        parts.append((src,dest,4*size))
        p+=12
    return ram,parts

def clip06(ram,i):
    a,n,hold=struct.unpack_from('>IHH',ram,old.A+8*(i-36))
    p=a-0x6000000
    size=3935 if i==45 else (3*n+7)//8
    return bytes(ram[p:p+size]),n,hold+1

def banks(ram,cart,previous,waves):
    a,b=bytearray(160),bytearray()
    clips={}
    for i in old.IDS:
        raw,n,d=clip06(ram,i)
        codec='runs45' if i==45 else 'adpcm'
        if i==55:
            raw,n,d=old.previous(previous,i)
            assert (len(raw),n,d)==(80,212,2)
        elif i in fx.PACKED:
            codec='rans_adpcm'
            raw=fx.entropy(raw,n)
        elif i==47:
            assert d==1
            signal=old.render(cart,waves,i,n)
            assert encode(signal)==raw
            codec='pcm8_tpdf'
            raw=fx.pack_eye(fx.pcm8(signal))
        start,buf=(fx.A,a) if i in FIRST else (fx.B,b)
        address=0x06000000+start+len(buf)
        struct.pack_into('>IHH',a,(i-36)*8,address,n,d-1)
        buf+=raw
        buf+=bytes(-len(buf)%4)
        clips[i]=dict(address=address,samples=n,periods=n*d,rate=21600//d,
                      codec=codec,length=len(raw),sha256=sha(raw))
    assert fx.A+len(a)<=old.RING and fx.B+len(b)<=0x3e000
    return bytes(a),bytes(b),clips

def build07(cart,previous,waves):
    assert sha(cart)==SHA06 and sha(previous)==BASE[1][1]
    result=bytearray(cart)
    ram,parts=read_bank(cart)
    assert len(parts)==9 and parts[0][0]+parts[0][2]==parts[1][0]
    assert sha(ram[old.A:0xefa4]+ram[old.B:0x3de4c])=='38daeb6904ac426dddc11b39e18299e687b844332e47b3cbc7f04cfb36cddfd2'
    a,b,info=banks(ram,cart,previous,waves)
    # Reuse the eight 40t06 graphics tails. Their first two spans were
    # contiguous in the cart, split only by the change of SDRAM region.
    slots=[(p,p+n) for p,d,n in parts]
    slots[:2]=[(slots[0][0],slots[1][1])]
    for p,q in slots:result[p:q]=bytes(q-p)
    updated=old.distribute(result,slots,[(0xe000,a[0xe000-fx.A:]),(fx.B,b)])
    table=b''.join(struct.pack('>III',p+0x22000000,d+0x26000000,n//4) for p,d,n in updated)
    assert len(updated)<=len(parts)
    result[SEG:SEG+12*len(parts)]=table.ljust(12*len(parts),b'\0')
    addr,code=fx.player()
    result[0x3f2304:0x3f2308]=ptr(addr)
    assert len(code)<=fx.START-0x3f6d10
    result[0x3f6d10:fx.START]=code.ljust(fx.START-0x3f6d10,b'\0')
    result[fx.START:]=a[:0xe000-fx.A]
    check,_=read_bank(result)
    assert a==check[fx.A:fx.A+len(a)] and b==check[fx.B:fx.B+len(b)]
    assert result[0x1f98ce:0x1f98d3]==b'40t06'
    result[0x1f98ce:0x1f98d3]=b'40t07'
    for p in (0x120,0x150):
        result[p:p+48]=(b'Cyber-Cop 40t07 32X 07').ljust(48)
    assert len(result)==0x400000 and result[0x200000:0x220000]==cart[0x200000:0x220000]
    result[398:400]=word(checksum(result))
    return bytes(result),dict(sha256=sha(result),checksum='%04X'%w(result,398),base=sha(cart),
           player=len(code),entry=addr,sizes=[len(a),len(b)],audio_sha=sha(a+b),
           extra_space=sum(q-p for p,q in slots)-sum(n for _,_,n in updated),clips=info,parts=updated)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    arg=argparse.ArgumentParser()
    arg.add_argument('workspace',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--effects',type=Path)
    a=arg.parse_args()
    waves=sources(a.effects or a.workspace/'private/mars_game05/recapture')
    a.out.mkdir(parents=True,exist_ok=True)
    path=a.out/NAME
    data,info=build07((a.workspace/BASE[1][2]).read_bytes(),(a.workspace/BASE[1][0]).read_bytes(),waves)
    if path.exists() and path.read_bytes()!=data:raise FileExistsError(path)
    path.write_bytes(data)
    path.with_suffix('.json').write_text(json.dumps(info,indent=2))
    print(NAME,info['sha256'],info['checksum'],info['sizes'],info['extra_space'])

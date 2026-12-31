"""Optional 32X 03 build retaining the exact 40t02 PWM samples for effect 45."""
from pathlib import Path
import struct,sys,json,itertools
from build import sha,checksum,ptr,word
from build_03 import FILES
from sound_03 import compile_player,player_source

CART='44475c1f2ec5577ccdf221437ff69bf8c68606830bd8591cb29194165594e692'
NAME='Cyber-Cop_40t03_32X_03_FX45.32x'
KEEP=8192

def decode(raw,count):
    # Reproduce the signed PWM displacement after the driver's right shift.
    level=acc=bits=offset=0
    step=128
    result=[]
    for _ in range(count):
        if bits<3:
            acc|=raw[offset]<<bits
            offset+=1
            bits+=8
        mag=acc&3
        delta=step*(2*mag+1)>>2
        level+=-delta if acc&4 else delta
        step=max(8,min(12000,step*(13,15,19,28)[mag]>>4))
        acc>>=3
        bits-=3
        result.append(level>>6)
    return result

def entry(bank,j,new):
    offset,n=struct.unpack_from('>HH',bank,j*4)
    div=1+(offset&7) if new else 3
    if new:offset&=~7
    return bank[offset:offset+(n*3+7)//8],n,div

def pack45(raw,n):
    assert n==23423 and KEEP%8==0
    wave=decode(raw,n)
    out=bytearray(raw[:KEEP*3//8])
    prev=wave[KEEP-1]
    # The tail changes by at most one PWM unit per source sample.
    # Encode a signed two-bit step and a six-bit run length minus one.
    for value,run in itertools.groupby(wave[KEEP:]):
        left=len(list(run))
        while left:
            delta=value-prev
            assert -1<=delta<=1
            count=min(left,64)
            out.append((delta&3)*64+count-1)
            prev=value
            left-=count
    test=decode(out,KEEP)
    for code in out[KEEP*3//8:]:
        delta=(code-256 if code>=128 else code)>>6
        test.extend([test[-1]+delta]*((code&63)+1))
    assert test==wave
    return out,sha(struct.pack('>'+str(n)+'h',*wave))

def alternate():
    src=player_source()
    assert src.count('    if(v.nbits<3){')==1
    return src.replace('    if(v.nbits<3){', '''    if(v.idx==45 && v.left<=15231){
        int code=(signed char)*v.ptr++;
        int n=(code&63)+1;
        v.mono+=code>>6;
        v.left-=n;
        v.repeat=3*n-1;
        IO(0x38)=v.mono;
        return 1;
    }
    if(v.nbits<3){''')

def make(base,cart):
    assert sha(base)==FILES[1][1] and sha(cart)==CART
    r=bytearray(cart)
    bank=bytearray(80)
    for j in range(20):
        if j==16:continue
        if j==9:
            raw,n,d=entry(base[0x3f7100:],j,False)
            raw,digest=pack45(raw,n)
            length=len(raw)
        else:
            raw,n,d=entry(cart[0x3f7100:],j,True)
        bank+=bytes(-len(bank)%8)
        struct.pack_into('>HH',bank,4*j,len(bank)+d-1,n)
        bank+=raw
    bank+=bytes(-len(bank)%4)
    assert len(bank)<=0x8f00
    for j in range(20):
        if j not in (9,16):assert entry(bank,j,True)==entry(cart[0x3f7100:],j,True)
    address,code=compile_player(alternate())
    assert len(code)<=0x3f0
    r[0x3f2304:0x3f2308]=ptr(address)
    r[0x3f6d10:0x3f7100]=code.ljust(0x3f0,b'\0')
    r[0x3f7100:]=bank+word(0x511f)*((0x8f00-len(bank))//2)
    r[0x3dc:0x3e0]=ptr(0x5100+len(bank))
    for p in (0x120,0x150):r[p:p+48]=b'Cyber-Cop 40t03 32X 03 FX45'.ljust(48)
    assert len(r)==0x400000
    r[398:400]=word(checksum(r))
    return r,dict(checksum=r[398:400].hex().upper(),sha256=sha(r),bank=len(bank),player=len(code),
                  id45=length,pcm45=digest,samples=23423,periods=70269,other_unchanged=18)
if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    here=Path(sys.argv[1])
    out=Path(sys.argv[2])
    out.mkdir(parents=True,exist_ok=True)
    data,info=make((here/FILES[1][0]).read_bytes(),(here/FILES[1][2]).read_bytes())
    dest=out/NAME
    if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
    dest.write_bytes(data)
    dest.with_suffix('.json').write_text(json.dumps(info,indent=2))
    print(info)

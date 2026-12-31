"""Lossless packing of ADPCM symbols and dithered direct PWM for 40t07."""
import numpy as np
from build import ptr
from sound_03 import compile_player
import sound_06 as old

# Same number of samples and identical ADPCM codes as 40t06.
PACKED=(48,51,53)
A=0x5300
B=old.B
START=0x3f2000+A

def pcm8(signal):
    # One PWM step = 64 input units. Add non-subtractive TPDF at the
    # destination LSB before rounding, without adding noise on playback.
    r=np.random.Generator(np.random.PCG64(47))
    n=len(signal)
    q=np.rint(signal/64+r.random(n)-r.random(n))
    assert min(q)>=-128 and max(q)<=127
    return q.astype('i1')

def pack_eye(q):
    # Nibbles, low first. Small deltas take one, medium deltas two,
    # an escape plus a signed absolute value takes three.
    stream=[]
    prev=0
    for v in q.tolist():
        d=v-prev
        if -5<=d<=5:
            stream.append(d+5)
        elif -37<=d<=37:
            k=d+37 if d<0 else d+26
            stream.extend((11+(k>>4),k&15))
        else:
            stream.extend((15,v&15,(v>>4)&15))
        prev=v
    if len(stream)%2:stream.append(0)
    return bytes(a+(b<<4) for a,b in zip(stream[::2],stream[1::2]))

def entropy(raw,n):
    # Predict the sign of ADPCM steps from its predecessor. Use a
    # separate 8-symbol model for each previous magnitude/sign change.
    z=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')[:n*3].reshape(n,3)@[1,2,4]
    symbols=z^(np.r_[0,z[:-1]]&4)
    ctx=np.r_[0,symbols[:-1]]
    counts=np.bincount(ctx*8+symbols,minlength=64).reshape(8,8)
    # First give every symbol one slot. Allocate further slots by
    # marginal reduction of code length, quantized to 256 total.
    frequencies=np.ones((8,8),dtype=int)
    for _ in range(248):
        choice=(counts*np.log1p(1/frequencies)).argmax(axis=1)
        frequencies[np.arange(8),choice]+=1
    starts=np.cumsum(frequencies,axis=1)-frequencies
    # Byte rANS. The decoder only needs shifts, table reads and multiply.
    state=1<<23
    tail=bytearray()
    for c,s in zip(ctx[::-1],symbols[::-1]):
        width=int(frequencies[c,s])
        while state>=width<<23:
            tail.append(state&255)
            state>>=8
        state=(state//width<<8)+state%width+int(starts[c,s])
    return starts.astype('u1').tobytes()+ptr(state)+tail[::-1]

EYE="""
static inline int nibble(void){
    if(!v.nbits){
        v.bits=*v.ptr++;
        v.nbits=8;
    }
    int k=v.bits&15;
    v.bits>>=4;
    v.nbits-=4;
    return k;
}
"""
EYE_DECODE="""
    if(v.idx==47){
        int a=nibble();
        if(a==15){
            int lo=nibble();
            v.level=(signed char)(lo+(nibble()<<4));
        }else if(a<11)v.level+=a-5;
        else{
            int d=(a-11)*16+nibble();
            v.level+=d-(d<32?37:26);
        }
        v.mono=v.mid+v.level;
        v.left--;
        IO(0x38)=v.mono;
        return 1;
    }
"""

SYMBOL="""
/* One clip, one 64-byte model. nbits carries the context and sign.
   0 means uninitialized. Incoming clip pointers are 4-byte aligned. */
static __attribute__((noinline)) unsigned symbol(void){
    if(!v.nbits){
        v.model=v.ptr;
        v.bits=*(const unsigned *)(v.ptr+64);
        v.ptr+=68;
    }
    const u8 *base=v.model+((v.nbits&7)<<3);
    unsigned low=v.bits&255;
    unsigned s=0;
    while(s<7 && base[s+1]<=low)++s;
    unsigned start=base[s];
    unsigned width=(s==7?256:base[s+1])-start;
    unsigned next=(v.bits>>8)*width+low-start;
    if(next<(1u<<23))next=(next<<8)+*v.ptr++;
    v.bits=next;
    unsigned code=s^((v.nbits>>1)&4);
    v.nbits=16|s|((code&4)<<1);
    return code;
}
"""

def player():
    src=old.player_source()
    # The original linker reserves no BSS. Keep the model pointer in
    # the initialized voice state, already resident for the whole clip.
    for before,after in [
        ('0x06005100',f'0x{0x06000000+A:08x}'),
        ('const u8 *ptr;\n} Channel;', 'const u8 *ptr,*model;\n} Channel;'),
        ('int sound_step(void){',EYE+SYMBOL+'\nint sound_step(void){'),
        ('    if(v.nbits<3){',EYE_DECODE+'''    unsigned code;
    if(v.idx==48 || v.idx==51 || v.idx==53)code=symbol();
    else{
    if(v.nbits<3){'''),
        ('    unsigned code=v.bits&7;', '    code=v.bits&7;'),
        ('    int a=code&3;', '    }\n    int a=code&3;')]:
        assert src.count(before)==1
        src=src.replace(before,after)
    return compile_player(src,0x06000000+A)

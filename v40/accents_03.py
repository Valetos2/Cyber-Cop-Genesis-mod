"""Preserve original palettes. Reassign only the selected ending cells."""
from assets import ENDINGS,overlay,FONT,tile_color
from packing import unpack_stream
from build import l,w,word

# Key by native graphics block. The capture screen stays single-coloured.
HIGHLIGHTS={
    0x40520:((4,'МУЧИТЕЛЬНЫЕ'),(4,'ЖИЗНИ')),
    0x451e2:((0,'ПОЗДРАВЛЯЕМ!'),(4,'ЦЕЛЫХ ДВА')),
    0x242228:((0,'ПОТРЯСАЮЩЕ!'),),
}
FIRST=451
def localized(src,start,size):
    sources={l(src,p):l(src,p+4) for p in range(0x244e78,0x244eb8,8)}
    p=sources[start]
    original=unpack_stream(src[p:p+size+512])
    assert len(original)==size
    buf=bytearray(original)
    ptr=next(l(src,q+6) for q in range(0x244efe,0x244efe+80,10)
             if l(src,q)==start+size and w(src,q+4)==size//2)
    q=ptr
    while w(src,q)!=65535:
        k,v=w(src,q),(w(src,q+2)+1)*2
        buf[k:k+v]=src[q+4:q+4+v]
        q+=4+v
    assert overlay(original,buf)==src[ptr:q+2]
    return original,buf,ptr,q+2

def accents(src,dst):
    plain={}
    for i,c in enumerate(FONT):
        off=0x4784c+i*32
        plain.setdefault(tile_color(src[off:off+32],7,5,0),c)
    marks=sorted(set(''.join(part for parts in HIGHLIGHTS.values() for _,part in parts))-{' '})
    indices={c:FIRST+i for i,c in enumerate(marks)}
    assert len(indices)==25
    for base,row in ENDINGS:
        if base not in HIGHLIGHTS:continue
        n=w(src,base)
        _,art,_,_=localized(src,base+2,n)
        orig,mp,p,end=localized(src,base+2+n,4096)
        used={w(mp,i)&2047 for i in range(0,len(mp),2)}
        assert not set(indices.values())&used and max(indices.values())<40+n//32
        def letter(t):
            if t in indices.values():return marks[t-FIRST]
            return plain[bytes(art[(t-40)*32:(t-39)*32])] if t else ' '
        for dy,part in HIGHLIGHTS[base]:
            q=(row+dy)*128
            line=''.join(letter(w(mp,q+2*x)) for x in range(40))
            assert line.count(part)==1,(line,part)
            x=line.index(part)
            for j,c in enumerate(part,x):
                if c!=' ':
                    pos=q+2*j
                    mp[pos:pos+2]=word(indices[c])
        change=overlay(orig,mp)
        assert len(change)<=end-p,(base,len(change),end-p)
        dst[p:p+len(change)]=change
    return b''.join(tile_color(src[0x4784c+32*FONT.index(c):0x4786c+32*FONT.index(c)],8,5,0)
                    for c in marks)

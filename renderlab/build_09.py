"""Private LAB09. Pack existing LAB08 chair spans; no decode buffer in RAM."""
from collections import Counter
import hashlib
import struct
import sys
from pathlib import Path
import build_08 as g

def parse(r):
    sizes=[]
    for key in range(1920):
        w=r[0x1af000+key]
        if not w:continue
        p=struct.unpack_from('>I',r,g.TABLE+key*4)[0]
        h=key>>5
        par=(key>>1)&1
        columns=[]
        for _ in range((w+1+par)//2):
            rr=[]
            while r[p]!=255:
                dz=r[p];n=r[p+1]&127
                rr.append((dz,r[p+1],bytes(r[p+2:p+2+n])))
                p+=n+2
            p+=1
            columns.append(rr)
        sizes.append((key,w,h,columns))
    assert len(sizes)==1088
    return sizes

def pieces(strings,capacity):
    # Repeated pairs of byte strings. Do not retain intermediate rules
    # once they have no remaining uses.
    freqs=Counter(strings)
    seq=[[bytes([b]) for b in s] for s in freqs]
    for _ in range(32):
        pairs=Counter()
        for parts,count in zip(seq,freqs.values()):
            for p in zip(parts,parts[1:]):
                pairs[p]+=count
        chosen={p for p,n in pairs.most_common(512) if n>=3}
        if not chosen:break
        for parts in seq:
            out=[]
            for b in parts:
                if out and (out[-1],b) in chosen:
                    out[-1]+=b
                else:out.append(b)
            parts[:]=out
    cnt=Counter()
    for parts,n in zip(seq,freqs.values()):
        for s in parts: cnt[s]+=n
    dic=[]
    for p,n in sorted(cnt.items(),key=lambda i:(i[1]*(len(i[0])-2)/(len(i[0])+1),len(i[0])),reverse=True):
        if (len(p)-2)*n<=len(p)+1 or capacity<len(p)+1:continue
        dic.append(p)
        capacity-=len(p)+1
    return dic


def opaque(chunk):
    return all((q&15) and (q>>4) for q in chunk)


def encode(strings,cap):
    dic=bytearray()
    index={}
    for word in pieces(strings,cap):
        index[word]=struct.pack('>H',0xc000+len(dic))
        dic.append((len(word) if opaque(word) else -len(word))&255)
        dic+=word
    # Minimize bytes at each suffix. A literal can cover an entire run,
    # even when some shorter subsequences could have used the dictionary.
    table={}
    for seq in set(strings):
        n=len(seq)
        dp=[b'']*(n+1)
        for i in reversed(range(n)):
            winner=None
            lit=True
            for j in range(i+1,n+1):
                q=seq[j-1]
                lit=lit and q&15 and q>>4
                chunk=seq[i:j]
                key=index.get(chunk)
                if key is not None:
                    opt=key+dp[j]
                else:
                    if winner and j-i+1+len(dp[j])>=len(winner):continue
                    opt=bytes([j-i+(0 if lit else 64)])+chunk+dp[j]
                if winner is None or len(opt)<len(winner):winner=opt
            dp[i]=winner
        table[seq]=dp[0]
    return dic,table


def pack(sizes,dic,table):
    out=[]
    for key,w,h,cols in sizes:
        stream=bytearray()
        for col in cols:
            for skip,_,seq in col:
                assert 0<=skip<=60 and 1<=len(seq)<=60
                if skip:stream.append(128+skip)
                stream+=table[seq]
            stream.append(0)
        out.append(bytes(stream))
    print('streams',sum(map(len,out)), 'dic', len(dic), 'total',sum(map(len,out))+len(dic)+9600)
    return out

def fastcode(hmax):
    # Keep LAB08 lookup/dispatch and fallback. Streams are byte-aligned.
    # $00 end pair, $01-3c opaque, $41-7c masked, $81-bc skip;
    # $c000-ffff dictionary offsets relative to the upper bound.
    entry=g.rom_code(hmax).split('more:')[0].replace(' moveq #0,d1\n moveq #0,d3\ncolumn:', ' lea solid_end(pc),a4\ncolumn:')
    return entry+f"""
next:
 moveq #0,d3
 move.b (a0)+,d3
 beq.s done
 bmi.s other
 movea.l a0,a6
 btst #6,d3
 bne.s literal_mask
 adda.w d3,a0
solid:
 neg.w d3
 lsl.w #2,d3
 jmp (a4,d3.w)
literal_mask:
 subi.w #64,d3
 adda.w d3,a0
 neg.w d3
 bra.s masked
other:
 btst #6,d3
 bne.s ref
 subi.w #128,d3
 lsl.w #2,d3
 adda.w d3,a2
 bra.s next
ref:
 lsl.w #8,d3
 move.b (a0)+,d3
 lea {g.HIGH+16384},a6
 adda.w d3,a6
 move.b (a6)+,d3
 ext.w d3
 bpl.s solid
masked:
 lsl.w #2,d3
 move.w d3,d4
 add.w d3,d3
 add.w d4,d3
 addi.w #(mixed_end-solid_end),d3
 jmp (a4,d3.w)
done:
"""+g.tail+"""
 .rept 60
 move.b (a6)+,(a2)
 addq.l #4,a2
 .endr
solid_end:
 bra.w next
 .rept 60
 move.b (a6)+,d0
 move.b (a5,d0.w),d4
 and.b d4,(a2)
 or.b d0,(a2)
 addq.l #4,a2
 .endr
mixed_end:
 bra.w next
"""

def build(path,mode,out):
    r=bytearray(Path(path).read_bytes())
    assert hashlib.sha256(r).hexdigest()=='bb13928e4c45e2ec0bead7f827a4b192b72529daef6882c28dca0533eef462fb'
    assert mode in ('rom','both')
    old=bytearray(r)
    hmax=g.bake(old,32)
    sizes=parse(old)
    strings=[s for _,_,_,cols in sizes for col in cols for _,_,s in col]
    dic,tab=encode(strings,16384)
    streams=pack(sizes,dic,tab)
    r[0x1af000:0x1af780]=old[0x1af000:0x1af780]
    r[g.HIGH:g.HIGH+len(dic)]=dic
    p=g.HIGH+len(dic)
    r[g.TABLE:g.TABLE+7680]=bytes(7680)
    for (key,w,h,cols),stream in zip(sizes,streams):
        assert p+len(stream)<=g.END
        struct.pack_into('>I',r,g.TABLE+4*key,p)
        r[p:p+len(stream)]=stream
        p+=len(stream)
    print('first free',hex(p),'remaining',g.END-p)
    version=r.index(b'lab07')
    r[version:version+5]=b'lab09' if mode=='both' else b'l09ro'
    raw,sym=g.assemble(g.BASE,fastcode(hmax))
    # Keep LAB08 counters in time_08 usable.
    assert sym['column']==0x1ad0bc
    assert sym['mixed_end']-sym['solid_end']==60*12+4
    print('code',len(raw),'column',hex(sym['column']))
    assert len(raw)<4096 and set(r[g.BASE:g.BASE+len(raw)])=={255}
    r[g.BASE:g.BASE+len(raw)]=raw
    g.jump(r,0xe81c,g.BASE)
    r[0xe822:0xe824]=b'\x4e\x71'
    if mode=='both':g.visual(r)
    struct.pack_into('>H',r,398,sum(v for v, in struct.iter_unpack('>H',r[512:])) & 65535)
    print(out,hashlib.sha256(r).hexdigest())
    Path(out).write_bytes(r)

if __name__=='__main__':build(*sys.argv[1:])

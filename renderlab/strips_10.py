"""LAB10 Max: optional two-strip scratch decoder, no permanent work RAM."""
from build_09 import pieces
from build_lab import assemble, jump


def encode(items):
    keys = sorted(set(items))
    dictionary = bytearray()
    index = {}
    for word in pieces(keys,32768):
        index[word] = (32768+len(dictionary)).to_bytes(2,'big')
        dictionary.append(len(word))
        dictionary.extend(word)
    lengths = sorted(set(map(len,index)))
    result = {}
    for s in keys:
        n=len(s)
        dp=[None]*n+[b'\0']
        # The best literal ends just before a reference, or at the very end.
        end=n
        for i in reversed(range(n)):
            winner = bytes([end-i])+s[i:end]+dp[end]
            for m in lengths:
                if i+m>n:break
                code=index.get(s[i:i+m])
                if code and 2+len(dp[i+m]) < len(winner):
                    winner=code+dp[i+m]
            if len(winner)+i <= len(dp[end])+end:end=i
            dp[i]=winner
        result[s]=dp[0]
    return dictionary,result


def install(lay,base,size):
    # Each edge accounts for the jsr $e842 return, hook JSR and saved A3.
    # In the middle add 268 bytes for LAB04 (260 + 2 saved registers).
    # The cache is private to one draw: two 120-byte strips plus two tags.
    asm=f"""
start:
 lea -248(sp),sp
 clr.l (sp)
 clr.l 124(sp)
 jsr 0xe842
 lea 248(sp),sp
 rts
edge:
 move.l a3,-(sp)
 lea 12(sp),a5
 cmpa.l 124(a5),a1
 bne.s 1f
 lea 124(a5),a5
1:
 bsr.w load
 movea.l (sp)+,a3
 rts
pair:
 move.l a3,-(sp)
 lea 280(sp),a5
 cmpa.l 124(a5),a1
 beq.s second
 bsr.s load
 lea 124(a5),a5
 bra.s right
second:
 lea 128(a5),a1
right:
 /* Reuse the left strip for matching source halves. */
 cmpa.l -4(a1),a2
 beq.s shared
 exg a1,a2
 bsr.s load
 exg a1,a2
 bra.s both
shared:
 movea.l a1,a2
both:
 movea.l (sp)+,a3
 rts
load:
 cmpa.l (a5),a1
 beq.s hit
 move.l a0,-(sp)
 move.l a1,(a5)
 lea 4(a5),a3
next:
 moveq #0,d3
 move.b (a1)+,d3
 beq.s end
 bmi.s ref
 neg.w d3
 add.w d3,d3
 lea lit_end(pc),a4
 jmp (a4,d3.w)
end:
 movea.l (sp)+,a0
hit:
 lea 4(a5),a1
 rts
ref:
 lsl.w #8,d3
 move.b (a1)+,d3
 lea {base+32768},a4
 adda.w d3,a4
 moveq #0,d3
 move.b (a4)+,d3
 neg.w d3
 add.w d3,d3
 lea copy_end(pc),a0
 jmp (a0,d3.w)
 .rept 120
 move.b (a1)+,(a3)+
 .endr
lit_end:
 bra.w next
 .rept 120
 move.b (a4)+,(a3)+
 .endr
copy_end:
 bra.w next
"""
    raw,_=assemble(0x100000,asm)
    addr=lay.add(raw)
    binary,sym=assemble(addr,asm)
    assert raw==binary
    r=lay.r
    jump(r,0xe83a,sym['start'])
    # Restore the same column accesses with a call just before the Y loop.
    for a,b,entry in ((0xe892,0xe89e,'edge'),(0xe96c,0xe97a,'edge'),(0xe90a,0xe91e,'pair')):
        body=r[a:b]+b'\x4e\xf9'+sym[entry].to_bytes(4,'big')
        target=lay.add(body)
        jump(r,a,target,True)
        r[a+6:b]=b'\x4e\x71'*((b-a-6)//2)
    print("strip dictionary",hex(base),size,"bytes, decoder",hex(addr))

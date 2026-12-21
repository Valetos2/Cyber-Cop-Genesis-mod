"""38t14. Rejoin 38t13 and the verified LAB10 Max, using private inputs."""
import hashlib
from pathlib import Path
import struct
import sys
import arena, labels, pitch, live_14
from build_lab import assemble, jump, BASE_HASH, F, V, W
from build_10 import fill, END, put, longs

MAX_HASH='579569468642bb62c71e26a920a08247ca231b9a80ff40e40aaf6c55a7e50b59'
START=0x2d6d36


class Patch:
    def __init__(self,src,lab):
        assert hashlib.sha256(src).hexdigest()==BASE_HASH
        assert hashlib.sha256(lab).hexdigest()==MAX_HASH
        assert lab[START:END]==fill(START,END)
        self.src,self.r=src,bytearray(lab)
        self.pc=START
        self.symbols={}

    def add(self,data):
        a=self.pc
        self.pc+=len(data)+(len(data)&1)
        assert self.pc<=END
        self.r[a:a+len(data)]=data
        return a

    def asm(self,s):
        raw,syms=assemble(self.pc,s+'\n')
        p=self.add(raw)
        self.symbols.update({k:v for k,v in syms.items() if p<=v<self.pc})
        return syms

    def link(self,p,key,call=False):
        jump(self.r,p,self.symbols[key],call)

    def back(self,p,n=6):
        self.r[p:p+n]=self.src[p:p+n]

    def word(self,p,val):
        struct.pack_into('>H',self.r,p,val)

    def game(self):
        r=self.r
        r[0x1f98ce:0x1f98d3]=b'38t14'
        lab=self.add(arena.layout())
        self.back(0x18045a,4000)
        for k in (0,1,4):self.back(F[f'menu36_title_{k}'],24)
        for p in (F['start_original36'],F['start_mission36'],0x1f08d4,
                  F['main36_text']+18,F['lab_start36b']):self.back(p)
        self.back(0x2158,4)
        self.back(0x185348,16)
        self.back(0x185368,8)
        self.word(0x185a8a,5)
        self.asm(f"""
.equ test,0xffff026c
.equ mode,0xffff0f00
.equ reach,0xffff0f0c
.equ pref,0xffff0f12
.equ debug,0xffff0f18
reveal3:
 jsr 0xffbe
 lea third(pc),a5
 move.w #0xe70e,d3
 moveq #15,d7
 move.w #0x2000,d6
 jsr 0xffbe
 jmp 0x1f1974
third: .ascii "load test map 03"
accept3:
 cmpi.w #5,d1
 beq.s test3
 cmpi.w #4,d1
 beq.s mission
 jmp 0x1f19c4
mission:
 jmp 0x1f19b4
test3:
 move.w #0x102,test
 jmp 0x1f19c4
map3:
 cmpi.w #0x102,test
 bne.s regular
 lea {lab},a0
 jmp 0x1855e2
regular:
 jmp 0x1f18f4
spawn3:
 move.w #0xe80,0xffff441a
 cmpi.w #0x102,test
 bne.s 1f
 move.w #0x2080,0xffff441a
1:
 jmp 0x185350
spawncam:
 move.w 0xffff441a,0xffff2622
 jmp 0x185370
session:
 jsr 0x18436c
 clr.l 0xffff0f02
 clr.l 0xffff0f08
 move.w #3,mode
 tst.b 0xffff0f10
 beq.s 1f
 move.w #2,mode
1:
 move.w pref,reach
 bne.s 2f
 move.w #0x1400,reach
2:
 move.w #-1,0xffff0f1c
 move.w #-1,0xffff23b0
 cmpi.w #0x102,test
 bne.s 3f
 st debug
3:
 jmp 0x1852b6
ambient:
 cmpi.w #0x102,test
 beq.s 1f
 jsr 0x3392
1:
 jmp 0x3330
keys:
 cmpi.w #0x102,test
 beq.s labkeys
 btst #2,d0
 bne.w xkey
 jmp 0xf01f0
xkey:
 jmp 0xf0212
labkeys:
 jmp 0x1a10ae
chord:
 cmpi.w #0x102,test
 bne.s 1f
 jmp 0x1a104c
1:
 move.w 0xffff014a,d2
 jmp 0xf92dc
reset_angle:
 cmpi.w #0x102,test
 beq.s 1f
 clr.w 0xffff01a8
 jmp 0x18494a
1:
 jmp 0x184958
""")
        for p,name in [(0x1f196e,'reveal3'),(0x1f19ac,'accept3'),(0x1855dc,'map3'),
                       (0x185348,'spawn3'),(0x185368,'spawncam'),(0x1852b0,'session'),
                       (0xf01e8,'keys'),(0xf92d6,'chord'),(0x184944,'reset_angle')]:
            self.link(p,name)
        assert self.src[0x2158:0x2160].hex()=='4eba12384eba11d2'
        self.link(0x2158,'ambient',True)
        r[0x215e:0x2160]=bytes.fromhex('4e71')

    def hud(self):
        r=self.r
        def emit(pc,asm):
            binary,syms=assemble(self.pc,asm)
            self.add(binary)
            self.symbols['sleep14']=syms['sleep']
            return binary,syms
        labels.install(bytearray(self.src),V,W,F,emit,jump,debug=True)
        self.link(W['sleep_draw_native'],'sleep14')
        # Add ID 15 at the bottom of the hidden page. Keep all existing IDs,
        # including 10 (sensitivity) and 14 (mouse), unchanged.
        for p in (0x1f1f24,0x1f1f34,0x1f1f44):
            a=longs(r,p,1)[0]
            n=r[a]
            put(r,p,self.add(bytes([n+1])+r[a+1:a+n+1]+bytes([15])))
        self.word(0x1f1f72,8)
        self.word(0x183bda,24)
        self.word(0x183be2,104)
        self.asm("""
.equ debug,0xffff0f18
.equ sel,0xffff0119
.equ tick,0xffff0f02
.equ frames,0xffff0f04
arrow14:
 moveq #0,d0
 move.b 0xffff022c,d0
 cmpi.w #16,d0
 bhs.s 1f
 add.w d0,d0
 lea offsets(pc),a0
 move.w (a0,d0.w),d0
 jmp 0xf71ea
1: rts
offsets:
 .word -96,-48,0,48,448,512,576,640,704,768,320,96,144,192,256,832
save_cursor:
 move.b d0,0xffff022c
 cmpi.w #15,d0
 bne.s 1f
 move.b #4,sel
 jmp 0x183986
1: jmp 0x183976
pad14:
 cmpi.w #15,d0
 bne.s 1f
 andi.w #0x7c,d4
 beq.s 2f
 not.b debug
 jmp 0xf712c
1: jmp 0x1ab12a
2: jmp 0xf713c
mouse_page:
 moveq #0,d0
 move.b sel,d0
 cmpi.w #15,d0
 beq.s cheat
 jmp 0x183bc2
cheat:
 jmp 0x183bd2
cheat_row:
 lsr.w #4,d1
 addq.w #4,d1
 cmpi.w #10,d1
 bne.s 1f
 moveq #15,d1
1: jmp 0x183c42
mouse_toggle:
 cmpi.w #15,d1
 bne.s 1f
 not.b debug
 jmp 0x183dfc
1:
 cmpi.w #14,d1
 beq.s 2f
 jmp 0x183c66
2: jmp 0x183cfe
leave_page:
 cmpi.b #15,sel
 beq.s 1f
 moveq #0,d0
 move.b sel,d0
 jmp 0x183dcc
1: jmp 0x183ddc
stats:
 jsr 0xcf72
 addq.w #1,frames
 tst.b debug
 bne.s enabled
 move.w 0xffff2798,tick
 rts
enabled:
 movem.l d0-d7/a0-a6,-(sp)
 move.w 0xffff2798,d4
 move.w d4,d3
 sub.w tick,d4
 move.w d3,tick
 move.w 0xffff0f00,d2
 lea 0xffff8934,a1
 moveq #16,d0
 bsr digit
 move.w d2,d0
 andi.w #1,d0
 bsr number
 moveq #22,d0
 bsr digit
 move.w d2,d0
 lsr.w #1,d0
 andi.w #1,d0
 bsr number
 lea 0xffff9334,a1
 moveq #18,d0
 bsr digit
 moveq #0,d0
 move.b 0xffff0f0c,d0
 bsr two
 cmpi.w #0x102,0xffff026c
 bne.s count
 moveq #4,d0
 bsr digit
 .irp addr,0xffff3a18,0xffff38d8
 moveq #0,d0
 cmpi.b #0x84,\\addr
 beq.s 1f
 moveq #1,d0
1: bsr number
 .endr
count:
 moveq #0,d5
 moveq #0,d6
 lea 0xffff4fd8,a2
 movea.l 0xffff4fd4,a3
 bra.s check
scan:
 movea.l (a2)+,a4
 move.w 2(a4),d0
 beq.s check
 cmpi.w #1,d0
 bne.s other
 addq.w #1,d6
 bra.s check
other:
 addq.w #1,d5
check:
 cmpa.l a3,a2
 blo.s scan
 lea 0xffffa134,a1
 moveq #15,d0
 bsr.s digit
 move.w d5,d0
 bsr.s three
 moveq #23,d0
 bsr.s digit
 move.w d6,d0
 bsr.s three
 lea 0xffffb334,a1
 moveq #20,d0
 bsr.s digit
 move.w d4,d0
 cmpi.w #99,d0
 bls.s 2f
 moveq #99,d0
2:
 bsr.s two
 movem.l (sp)+,d0-d7/a0-a6
 rts
three:
 moveq #0,d1
 move.w d0,d1
 divu.w #100,d1
 move.w d1,d0
 bsr.s number
 swap d1
 move.w d1,d0
two:
 andi.l #65535,d0
 divu.w #10,d0
 move.l d0,d1
 bsr.s number
 swap d1
 move.w d1,d0
number:
 addi.w #27,d0
digit:
 lsl.w #5,d0
 lea 0x30716,a0
 adda.w d0,a0
 .rept 8
 move.l (a0)+,(a1)+
 .endr
 lea 480(a1),a1
 rts
""".replace('0x1ab12a',hex(longs(r,0x1f1f94,1)[0])))
        for a,k in [(0x183b0a,'arrow14'),(0x183970,'save_cursor'),(0x1f1f92,'pad14'),
                    (0x183bba,'mouse_page'),(0x183bf6,'cheat_row'),(0x183c5e,'mouse_toggle'),(0x183dc4,'leave_page')]:
            self.link(a,k)
        self.link(0x2140,'stats',True)

    def optics(self):
        r=self.r
        # The previous world's second DMA still owns $2d40 and $2704
        # while the next visibility list is being built.
        self.asm("""
capture:
 move.w 0xffff01a8,0xffff0f1a
 move.w 0xffff01c0,0xffff0f1e
 move.w 0xffff2624,0xffff0f38
 jmp 0x1aa200
after_wait:
 jsr 0x4ae8
 jmp 0xdf6a
background:
 move.w 0xffff0f1a,d0
 btst #0,0xffff0f01
 beq.s 1f
 addi.w #512,d0
1:
 cmp.w 0xffff0f1c,d0
 beq.s 2f
 move.w d0,0xffff0f1c
 move.w #-1,0xffff23b0
2:
 jmp 0x184402
""")
        self.link(0x3b7c,'capture')
        assert r[0x211c:0x2120].hex()=='4eba29ca'
        r[0x211c:0x2120]=bytes.fromhex('4e714e71')
        self.link(0x2136,'after_wait',True)
        self.link(0x4ae8,'background')
        for src,target,addresses in (
                (0x2624,0xf38,(0x18440c,0x4bee)),
                (0x1a8,0xf1a,(0x183078,0x18307e,0x183094,0x1830b0,0x1830c2,
                               0x1830d4,0x1aa338,0x1ac0da)),
                (0x1c0,0xf1e,(0x1830e4,0x1830f2,0x183108,0x183116))):
            for a in addresses:
                assert longs(r,a,1)[0]==0xffff0000+src
                put(r,a,0xffff0000+target)
        s=pitch.code()
        for reg,centre in [('d2',96)]:
            old=f' divs.w d0,{reg}\n addi.w #{centre}'
            assert s.count(old)==1
            s=s.replace(old,f""" move.l d4,-(sp)
 move.l d0,d4
 lsr.l #1,d4
 tst.l {reg}
 bpl.s 1f
 neg.l d4
1: add.l d4,{reg}
 move.l (sp)+,d4
{old}""")
        self.asm("""
.equ mode,0xffff0f00
.equ slope,0xffff0f1a
.equ tmp,0xffff0f40
.equ quad,0xffff2458
"""+s)
        self.link(0xe4d0,'tilt')
        self.link(0xf7954,'band')
        # Round the stripe fractions before projective rotation. PAN and
        # zero pitch continue through the 38t13 code byte for byte.
        self.asm("""
stripe14:
 btst #0,0xffff0f01
 beq.s 1f
 tst.w 0xffff0f1a
 bne.s 2f
1:
 move.w 2(a1),d0
 ext.l d0
 jmp 0xf0358
2:
""" + ''.join(f"""
 move.w {k+2}(a1),d0
 ext.l d0
 move.w {k+10}(a1),d1
 ext.l d1
 sub.l d1,d0
 move.l d0,d2
 add.l d2,d2
 add.l d0,d2
 addq.l #4,d2
 asr.l #3,d2
 add.l d1,d2
 move.l d0,d3
 lsl.l #2,d0
 add.l d3,d0
 addq.l #8,d0
 asr.l #4,d0
 add.l d1,d0
 move.w d2,{k+2}(a1)
 move.w d0,{k+10}(a1)
""" for k in (0,4))+" jmp 0xf03a6")
        self.link(0xf0352,'stripe14')

    def visual(self):
        r=self.r
        table={}
        pointers=[]
        for base in (0x10b8c,0x22850c):
            for src in longs(r,base,16):
                colors=struct.unpack_from('>8H',r,src)
                row=[]
                for shade in r[0xe4aa:0xe4d0]:
                    k=shade-1
                    while k>=2 and colors[k]==colors[shade]:
                        k-=1
                    row.append(2*(k-1))
                if bytes(row) not in table:
                    table[bytes(row)]=self.add(bytes(row))
                pointers.append(table[bytes(row)])
        shades=self.add(struct.pack('>32I',*pointers))
        # Resolve against the live floor, even if a save bypassed palette setup.
        body=f"""
shade14:
 move.w 0xffff2606,d3
 andi.w #15,d3
 tst.w 0xffff0800
 beq.s 1f
 addi.w #16,d3
1: lsl.w #2,d3
 lea {shades},a4
 movea.l (a4,d3.w),a4
 move.b (a4,d0.w),d0
 jmp 0x1ac138
tone:
 moveq #0,d5
 btst #0,0xffff0f01
 beq.s 1f
 move.w 0xffff0f1a,d5
1:
"""
        # 25/50/75% mixes of two existing colours on a repeating 2x2 grid.
        # Row parity is absolute, not relative to the moving depth boundary.
        for h,ds,tones in [(512,range(12,30,2),range(4,13)),
                           (0,range(28,10,-2),[16]+list(range(20,28)))]:
            for depth,tone in zip(ds,tones,strict=True):
                k,w=divmod(tone,4)
                row0=(17*k+int(w>0))*0x01010101
                row1=(17*k+16*int(w>=2)+int(w==3))*0x01010101
                if w==3:row0=(17*(k+1))*0x01010101;row1=(17*k+16)*0x01010101
                body+=f"""
 move.w #{h},d1
 move.w #{depth*256},d2
 jsr 0x4bea
 tst.w d5
 beq.s 2f
 /* D3 = unrotated plane height / depth, D5 = p. */
 move.w d3,d0
 muls.w d5,d0
 neg.l d0
 addi.l #65536,d0
 lsr.l #2,d0
 add.w d5,d3
 muls.w #16384,d3
 divs.w d0,d3
 moveq #54,d1
 sub.w d3,d1
2:
 cmpi.w #128,d1
 ble.s 1f
 move.w #128,d1
1:
 move.l #{row0},d4
 move.l #{row1},d2
 bsr.w blend
"""
        self.asm(body+"""
 move.w #128,d1
 move.l #0x77777777,d4
 move.l d4,d2
blend:
 btst #0,d6
 beq.s 1f
 exg d4,d2
1:
 cmp.w d1,d6
 bge.s 2f
 move.l d4,(a0)+
 exg d4,d2
 addq.w #1,d6
 bra.s 1b
2: rts
""")
        self.link(0x1ac130,'shade14')
        self.link(0x184436,'tone')

    def pair_dma(self):
        # Game mode uses one horizontal scroll pair at D800 (reg 11=0).
        # DA00..DBFF is after it, before the SAT at DC00. No HUD slot.
        # 12 columns per half, 128 rows, plus 16 background patterns.
        r=self.r
        assert r[0x4ed2:0x4eda].hex()=='721730c251c9fffc'
        self.asm("""
repeat14:
 moveq #11,d1
1: move.w d2,(a0)+
 dbra d1,1b
 addi.w #0x1d0,d2
 moveq #11,d1
2: move.w d2,(a0)+
 dbra d1,2b
 subi.w #0x1d0,d2
 jmp 0x4eda
left14:
 jsr 0x249c
 tst.b 0xffff2704
 beq.s 1f
 move.w #256,0xffff0016
 move.l #0xffff2d40,0xffff0018
 move.w #0xa000,0xffff001c
 jsr 0x249c
1: jmp 0x4d9c
""")
        self.link(0x4ed2,'repeat14')
        self.link(0x4d60,'left14')
        self.word(0x4d48,0xc00)
        self.word(0x4d76,0xc00)
        put(r,0x4d7e,0xffffa134)
        self.word(0x4d88,0xba00)
        self.word(0x4e16,0xda00)

def build(stock,lab,out):
    obj=Patch(Path(stock).read_bytes(),Path(lab).read_bytes())
    obj.game()
    obj.hud()
    live_14.install(obj)
    obj.optics()
    obj.visual()
    obj.pair_dma()
    r=obj.r
    assert r[0x200000:0x220000]==obj.src[0x200000:0x220000]
    assert r[obj.pc:END]==fill(obj.pc,END)
    assert r[END:]==obj.src[END:]
    obj.word(398,sum(t for t, in struct.iter_unpack('>H',r[512:]))&65535)
    print('free',hex(obj.pc),END-obj.pc,'checksum',r[398:400].hex())
    print('labels',[(k,hex(v)) for k,v in obj.symbols.items() if k in ('stats','session','copy','near14','far14','project','background','tone','overlay','game_vis','shade14','digits','eye')])
    print(out,hashlib.sha256(r).hexdigest())
    Path(out).write_bytes(r)

if __name__=='__main__':build(*sys.argv[1:])

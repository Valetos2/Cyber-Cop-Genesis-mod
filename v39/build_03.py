"""39t03. Build the D artwork from private standard 39t02 and pre-shading v37."""
from pathlib import Path
import argparse
import hashlib
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'renderlab'))
from robot_blue import Patch as Preview, ROBOT, SIGNATURE, table, paint
from build_19 import AREAS, catalog
from build_10 import compact, END, fill


class Patch(Preview):
    def repack(self):
        # The same 30 poses serve all three robot maps. Keep a single set of
        # columns, including in special vision, where the normal CRAM switches.
        # The 38t27 sprite pool ends at the capsule margin LUT, not at CHORDS.
        limit=struct.unpack_from('>I',self.src,0x3bf4fa+54*4)[0]
        assert limit==0x3d4f8e
        areas=(*AREAS,(0x3a8e88,0x3b9b98),(0x3c25a0,limit))
        columns=[]
        for i,(_,ptrs) in enumerate(self.cat):
            n=len(self.raw[i][0])+1
            assert len(ptrs)==len(self.raw[i])
            assert all(any(a<=p and p+n<=b for a,b in areas) for p in ptrs)
            col=[self.src[p:p+n] for p in ptrs]
            assert all(c[-1]==0 for c in col)
            columns.append(paint(i,self.raw[i],col,'steps') if i in ROBOT else col)
        free=[list(x) for x in areas]
        for a,b in areas:
            self.r[a:b]=bytes(b-a)
        loc={}
        for chunk,lookup in compact([s for row in columns for s in row]):
            if chunk is None:
                for s,(parent,shift) in lookup.items():
                    loc[s]=loc[parent]+shift
                continue
            for slot in free:
                if slot[0]+len(chunk)<=slot[1]:
                    where=slot[0]
                    self.r[where:where+len(chunk)]=chunk
                    slot[0]+=len(chunk)
                    break
            else:
                where=self.add(chunk)
            loc.update((s,where+shift) for s,shift in lookup.items())
        for (addr,_),row in zip(self.cat,columns):
            struct.pack_into(f'>{len(row)}I',self.r,addr,*(loc[s] for s in row))
        self.src=bytes(self.r)
        self.cat=catalog(self.src)
        for (_,ptrs),row in zip(self.cat,columns):
            for p,s in zip(ptrs,row):
                assert self.src[p:p+len(s)]==s

    def alternative(self,style,translation,shared):
        # Never translate the blue indices on the robot itself.
        shared.update((i,self.cat[i][0]) for i in ROBOT)
        return super().alternative(style,translation,shared)

    def chairs(self):
        # Restore the original hit test. Only redirect a confirmed cache hit.
        self.r[0x1ad010:0x1ad018]=self.src[0x1ad010:0x1ad018]
        assert self.src[0x1ad0b0:0x1ad0b6]==bytes.fromhex('4bf90000eb4a')
        # A5 indexed displacements are signed bytes. Overlap the last byte
        # of the translation with the first mask so both fit (-128 and 127).
        # The mask uses the source byte. Neither translation changes coverage.
        mask=self.src[0xeb4a:0xec4a]
        def make(lut):
            assert lut[255]==mask[0]
            assert all(mask[i]==mask[lut[i]] for i in range(256))
            return self.add(lut+mask[1:])+128
        cold=make(table(4,6))
        warm=make(table(2,4))
        dictionary=struct.unpack_from('>I',self.src,0x1ad0fa)[0]
        assert dictionary==0xdd5d2
        # Decode the same LAB09 column stream. Only the two output loops
        # differ, 8 bytes per solid pair and 16 bytes per masked pair.
        self.asm(f"""
chairCache:
 cmpi.l #{SIGNATURE},0xffff2856
 beq.s chairBlue
 lea 0xeb4a,a5
 jmp 0x1ad0b6
chairBlue:
 lea {cold},a5
 cmpi.w #0x660,0xffff2860
 bne.s 1f
 lea {warm},a5
1:
 moveq #0,d0
 lea opaqueEnd(pc),a4
chairColumn:
 movea.l a3,a2
 adda.w (a1)+,a2
chairNext:
 moveq #0,d3
 move.b (a0)+,d3
 beq.s done
 bmi.s other
 movea.l a0,a6
 btst #6,d3
 bne.s literalMask
 adda.w d3,a0
solid:
 neg.w d3
 lsl.w #3,d3
 jmp (a4,d3.w)
literalMask:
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
 bra.s chairNext
ref:
 lsl.w #8,d3
 move.b (a0)+,d3
 lea {dictionary},a6
 adda.w d3,a6
 move.b (a6)+,d3
 ext.w d3
 bpl.s solid
masked:
 lsl.w #4,d3
 addi.w #(mixedEnd-opaqueEnd),d3
 jmp (a4,d3.w)
done:
 dbra d7,chairColumn
 movea.l (sp)+,a0
 rts
 .rept 60
 move.b (a6)+,d0
 move.b -128(a5,d0.w),(a2)
 addq.l #4,a2
 .endr
opaqueEnd:
 bra.w chairNext
 .rept 60
 move.b (a6)+,d0
 move.b 127(a5,d0.w),d4
 and.b d4,(a2)
 move.b -128(a5,d0.w),d0
 or.b d0,(a2)
 addq.l #4,a2
 .endr
mixedEnd:
 bra.w chairNext
""")
        assert self.symbols['mixedEnd']-self.symbols['opaqueEnd']==60*16+4
        self.link(0x1ad0b0,'chairCache')

    def install(self):
        original=self.src
        self.repack()
        super().install('steps',True)
        self.chairs()
        self.r[0x1f98ce:0x1f98d3]=b'39t03'
        for p in (0x120,0x150):
            self.r[p:p+48]=b'Cyber-Cop_39t03'.ljust(48)
        assert self.r[0x200000:0x220000]==original[0x200000:0x220000]
        assert self.r[self.pc:END]==fill(self.pc,END)
        self.word(398,sum(k for k, in struct.iter_unpack('>H',self.r[512:])) & 65535)
        return bytes(self.r)


def build(data,v37):
    return Patch(data,v37).install()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('v37',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    patch=Patch(args.source.read_bytes(),args.v37.read_bytes())
    data=patch.install()
    with args.output.open('xb') as f:
        f.write(data)
    print(data[398:400].hex().upper(),hashlib.sha256(data).hexdigest(),
          hex(patch.pc),END-patch.pc,'bytes free')

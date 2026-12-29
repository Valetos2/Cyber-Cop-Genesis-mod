"""Extract only T04 reference geometry and non-wall runs from a private G save.
No rendered wall pixels are included in the SH-2 input. Supply your own files.
"""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
import sys,argparse
from itertools import groupby

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'v39'))
from test_04 import Renderer,BASE,word,pose
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0,UC_M68K_REG_D7
MD='8adc9d9dd8036d7fb01456edd7a5fb31d95cf416dee071e7d5d7b3162b580f4c'
SAVE='ee087179aeec21bbafe787eafc0c12ad4371159f8bc19ed0a5f757e98e4625d1'
REFERENCE='8982200268d4ec1652ce643e32e194f7cb7424fd224168029b3a29215c5ad3f0'
def digest(v):
    return sha256(v).hexdigest()

def planar(data):
    return bytes(c for y in range(128) for x in range(24)
                   for b in data[x*512+4*y:x*512+4*y+4] for c in (b>>4,b&15))

def geometry(cart,d):
    """Observe command order at the draw dispatcher. Keep world coordinates only."""
    md=Renderer(cart)
    ops=[]
    def hook(u,pc,size,user):
        addr=u.reg_read(UC_M68K_REG_A0)&0xffff
        def screen():
            return planar(u.mem_read(BASE+0x8934,12288))
        if pc==0x3dcd40:
            ops.append(('sprite',bytes(24576),screen()))
        elif pc==0xcf9c:
            proc=int.from_bytes(u.mem_read(BASE+addr+4,4),'big')
            if proc!=0xe3b4:ops.append(('start',screen()))
        elif pc==0xcf9e:
            if ops and ops[-1][0]=='start':
                _,before=ops.pop()
                after=screen()
                if after!=before:ops.append(('sprite',before,after))
        else:
            assert pc==0x1ac092
            row=u.mem_read(BASE+addr,44)
            x,z=row[40],row[41]
            screen_x=word(u.mem_read(BASE+0x2458,2),0)
            depth=u.reg_read(UC_M68K_REG_D7)&65535
            j,=[k for k in range(4) if word(row,8+8*k)==screen_x and word(row,14+8*k)==depth]
            corners=[(x+(k in (1,2)),z+(k in (2,3))) for k in (j,(j+1)%4)]
            ops.append(('wall',*corners))
    for k in (0x3dcd40,0xcf9c,0xcf9e,0x1ac092):
        md.cpu.hook_add(UC_HOOK_CODE,hook,begin=k,end=k)
    a=md.frame(d)
    image=planar(a[0x8934:0xb934])
    assert digest(image)==REFERENCE
    walls=[];runs=[]
    for op,start,end in ops:
        if op=='wall':
            walls.append((*start,*end))
            continue
        assert op=='sprite'
        for y in range(128):
            i=y*192
            x=0
            for value,group in groupby(range(i,i+192),lambda k:end[k] if end[k]!=start[k] else -1):
                n=len(list(group))
                if value>=0:runs.append((len(walls),x,y,n,value))
                x+=n
    assert len(walls)==46 and len(runs)<256
    return walls,runs,image

def array(name,typ,rows):
    return 'static const '+typ+' '+name+'[] = {\n'+''.join(
        '  {'+','.join(map(str,row))+'},\n' for row in rows)+'};\n'

def flat(name,typ,seq):
    return 'static const '+typ+' '+name+'[] = {\n'+''.join(
        '  '+','.join(map(str,seq[j:j+16]))+',\n' for j in range(0,len(seq),16))+'};\n'

def scene(cart,save,out):
    assert __debug__ and digest(cart)==MD and digest(save)==SAVE
    data=save[9336:9336+65536]
    d=pose(data,7398,10006,246,pitch=-1)
    walls,runs,image=geometry(cart,d)
    assert d[0x107] and word(d,0x2624)==231
    trigonometry=[unpack_from('>h',cart,0x11508+i)[0] for i in range(0,1280,2)]
    tones=list(cart[0xe4aa:0xe4d0])
    inverse=[word(cart,0x1e2400+i*2) for i in range(320)]
    palette=[]
    for k in range(16):
        data=word(d,0x284c+2*k)
        palette.append(0x8000|sum(round(((data>>j)&14)*31/14)<<s for j,s in [(0,0),(4,5),(8,10)]))
    grid=[int(d[0x305a+(49-z)*80+x]==129) for z in range(50) for x in range(80)]
    text=array('sample','Edge',walls)+array('sprites','Run',runs)
    text+=flat('sine','s16',trigonometry)+flat('shades','u8',tones)
    text+=flat('inverse','u16',inverse)+flat('palette','u16',palette)+flat('cells','u8',grid)
    out.mkdir(exist_ok=True,parents=True)
    (out/'scene.h').write_text(text,encoding='ascii')
    (out/'ref.idx').write_bytes(image)
    print('G original',digest(image),'world edges',len(walls),'non-wall spans',len(runs),'grid walls',sum(grid))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('md',type=Path)
    parser.add_argument('gs2',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    scene(args.md.read_bytes(),args.gs2.read_bytes(),args.out)

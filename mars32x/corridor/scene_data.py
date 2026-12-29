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

def angular(cart):
    # Existing R32 offset lists used by all maps, also parsed in visibility_16.py.
    # Convert to a direction mask per grid displacement. No projection data here.
    offsets=[0]*(71*71)
    for sector in range(64):
        for base,k,step in [(0x2edd9e,((sector+4)&63)//8,4),(0x2edd9e,72+sector,4),
                            (0x30bb66,sector,6),(0x30bb66,sector+64,6)]:
            p=unpack_from('>I',cart,base+4*k)[0]
            while word(cart,p)!=32767:
                off=unpack_from('>h',cart,p)[0]
                dx=(off+40)%80-40
                dz=(dx-off)//80
                assert -35<=dx<=35 and -35<=dz<=35
                offsets[(dz+35)*71+dx+35]|=1<<sector
                p+=step
    masks=dict.fromkeys(offsets)
    index={v:i for i,v in enumerate(masks)}
    return [index[v] for v in offsets],flat('sectors','u32',[
        n for mask in masks for n in (mask&0xffffffff,mask>>32)])

def blocked(grid,x,z,dx,dz):
    # The two conservative live slices from renderlab/live_14.py, evaluated
    # once because this cartridge has no movable masonry or changing maps.
    along=abs(dx)>abs(dz)
    c,d=(dx,dz) if along else (dz,dx)
    n=abs(c)
    cuts=[]
    for k in range(1,n-1):
        m=k if c>0 else -k
        l,h=sorted(((2*k-1)*d,(2*k+1)*d))
        cuts.append([m+80*t if along else t+80*m
                     for t in range(l//(2*n),1-(-h//(2*n)))])
    for cut in sorted(cuts,key=len)[:2]:
        if all(grid[x+80*z+t] for t in cut):return True
    return False

def occluders(grid,x,z):
    # First continuous transverse wall in each cardinal direction (v11).
    for i,(dx,dz) in enumerate(((1,0),(-1,0),(0,1),(0,-1))):
        u,v=x+dx,z+dz
        while 0<=u<80 and 0<=v<50 and not grid[v*80+u]:
            u+=dx
            v+=dz
        if not (0<=u<80 and 0<=v<50):
            yield (0,0,0)
            continue
        along,across=(u,v) if dx else (v,u)
        row=lambda t:grid[80*t+u] if dx else grid[v*80+t]
        lo=hi=across
        while lo and row(lo-1):lo-=1
        while hi<(49 if dx else 79) and row(hi+1):hi+=1
        yield ((along+(i&1))*256,lo*256+64,hi*256+192)

def pvs(cart,blocks,grid,maskids):
    # Reuse the conservative 38t17 static masonry masks for the nine groups
    # of four camera cells covering the G walk. Moving doors are not barriers.
    base=unpack_from('>I',cart,0x3a682e+5*4)[0]
    assert base==0x32527a
    masks=[];pool=[];start=[];walls=[]
    for group in range(6,15):
        p=base+2*word(cart,base+2*(40+group))
        raw=bytearray()
        while len(raw)<125:
            cmd=cart[p];p+=1
            n=(cmd&127)+1
            if cmd&128:raw.extend(cart[p:p+n]);p+=n
            else:raw.extend(bytes(n))
        assert len(raw)==125
        masks.append(raw)
    for z in range(38,41):
        for x in range(27,58):
            raw=masks[(x>>2)-6]
            walls.extend(occluders(grid,x,z))
            start.append(len(pool))
            for i,(u,v,_,_) in enumerate(blocks):
                bit=(49-v)//2*40+u//2
                if not raw[bit//8]&(1<<(bit%8)):continue
                dx=u-x;dz=v-z
                if max(abs(dx),abs(dz))>35:continue
                if blocked(grid,x,z,dx,dz):continue
                entry=maskids[(dz+35)*71+dx+35]
                if not entry:continue
                pool.append(i<<16|entry)
    assert len(pool)<65535
    # Each camera cell sees at most 128 different sector masks. Pack
    # a nine-bit masonry number and seven-bit local mask in one word.
    used=sorted(set(e>>16 for e in pool))
    remap={v:k for k,v in enumerate(used)}
    assert len(used)<=512
    packed=[];keys=[];key_base=[]
    for a,b in zip(start,start[1:]+[len(pool)]):
        key_base.append(len(keys))
        local={}
        for e in pool[a:b]:
            mask=e&65535
            packed.append(remap[e>>16]<<7|local.setdefault(mask,len(local)))
        assert len(local)<=128
        keys.extend(local)
    assert len(keys)<65536
    return (flat('zone','u16',start+[len(pool)])+flat('potential','u16',packed)
            +flat('mask_base','u16',key_base)+flat('mask_id','u16',keys)
            +array('nearby','Block',[blocks[k] for k in used])
            +array('barriers','Barrier',walls))

def furniture(cart,d):
    # Frozen G, immediately after the same update as the 39t04 target.
    a=Renderer(cart).frame(d)
    art=bytearray()
    cache={}
    props=[]
    doors=[]
    def add(x,y,z,frame,w,h,foot):
        if frame not in cache:
            cache[frame]=len(art)
            table=unpack_from('>I',cart,0x34adc+4*frame)[0]
            columns=unpack_from('>'+str(w//2)+'I',cart,table)
            for row in range(h+1):
                for ptr in columns:
                    b=cart[ptr+row]
                    art.extend((b>>4,b&15))
        props.append((x,y,z,cache[frame],w,h,foot,0))
    for k in range(0x4468,0x4f7e,86):
        if word(a,k+2)!=0x8114:continue
        x,y,z=unpack_from('>3H',a,k+8)
        if 25<=x//256<=60 and 35<=z//256<=45:
            add(x,y,z,word(a,k+32),32,16,1)
    for z in range(35,46):
        for x in range(25,61):
            kind=d[0x305a+(49-z)*80+x]
            if kind in (132,196):doors.append(((x<<8)|z)|(32768 if kind==196 else 0))
            if kind==0x90:add(x*256+128,484,z*256+128,30,32,14,0)
            if kind==0x49:add(x*256+128,468,z*256+128,8,32,22,0)
    return flat('door_cells','u16',doors)+array('props','Prop',props)+flat('art','u8',art)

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
    # Partition by Z. Only static adjacency is known at build time.
    rows=[]; rowbase=[]
    for z in range(50):
        rowbase.append(len(rows))
        for x in range(80):
            if not grid[z*80+x]:continue
            bits=0
            for j,(xx,zz) in enumerate(((x,z-1),(x+1,z),(x,z+1),(x-1,z))):
                if 0<=xx<80 and 0<=zz<50 and not grid[zz*80+xx]:bits|=1<<j
            if bits:rows.append((x,z,bits,0))
    text+=array('blocks','Block',rows)+flat('rowbase','u16',rowbase+[len(rows)])
    ids,angles=angular(cart)
    text+=angles+pvs(cart,rows,grid,ids)
    text+=flat('recip','u32',[0,0]+[(1<<32)//k for k in range(2,9728)])
    text+=flat('lights','u16',[(x<<8)|z for z in range(50) for x in range(80)
                        if d[0x305a+(49-z)*80+x]==130])
    near=[0]*(33*33)
    for k in range(8):
        p=unpack_from('>I',cart,0x2edd9e+4*k)[0]
        while word(cart,p)!=32767:
            off=unpack_from('>h',cart,p)[0]
            dx=(off+40)%80-40
            dz=(dx-off)//80
            assert -16<=dx<=16 and -16<=dz<=16
            near[(dz+16)*33+dx+16]|=1<<k
            p+=4
    text+=flat('near_mask','u8',near)
    text+=flat('chord','u16',[word(cart,0x3d5210+2*i) for i in range(8193)])
    disk=[]
    for k in range(9):
        ptr=unpack_from('>I',cart,0x299344+4*k)[0]
        disk.extend([word(cart,ptr+2*j) for j in range(k+2)]+[0]*(8-k))
    text+=flat('disk','u16',disk)
    text+=furniture(cart,d)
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

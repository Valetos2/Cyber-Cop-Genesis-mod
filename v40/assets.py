"""Private bilingual text, bitmap overlays and original compressed banks."""
import csv, re, struct
from build import w,l,ptr,word,readcsv
from runtime import RUNTIME
from packing import compress
from strings import menu,SLEEP
ABC='АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
FONT=ABC+'.,!0123456789RX'
ENDINGS=[(0x4a024,20),(0x40520,19),(0x451e2,19),(0x242228,20)]
TILES=0x4d068
CARD=0x51428
PSI=0x3dacbe
OVER=0x3dafde
AGENTS=(0x5856a,0x52428,0x6bd90,0x726f2,0x5ea6c,0x653ae)

def enc(text):
    return bytes(128+FONT.index(ch) if ch in FONT else ord(ch.lower()) for ch in text)

def read_text(directory):
    draft=(directory/'translation2003/Story_and_Items_RU.md').read_text(encoding='utf-8')
    fence=chr(96)*3
    story,*endings=re.findall(r'(?ms)^'+fence+r'text\n(.*?)\n'+fence+r'$',draft)
    items=re.findall(r'(?m)^\| \$([0-9A-F]{2}) \| [^|]+? \| [^|]+? \| \*\*([^|]+?)\*\* \|',draft)
    assert len(items)==45 and all(i==int(n,16) and len(name)<=11 for i,(n,name) in enumerate(items))
    lines=story.splitlines()
    assert len(lines)==56 and max(map(len,lines))<=40 and len(endings)==4
    assert all(c==' ' or c in FONT for c in ''.join(lines))
    # $bbe reads the first byte every eighth pixel. The NUL must begin its own
    # row. Leave more empty rows than the height of the visible screen.
    scroll=b''.join(enc(s.center(40)) for s in ['']+lines+['']*34)+bytes(2)
    assert len(scroll)==3642 and 0 not in scroll[:-2]
    return scroll,[t.splitlines() for t in endings],[t for n,t in items]

def tile_color(pattern,ink,shadow,bg):
    shades={0:bg,13:shadow,15:ink}
    return bytes((shades[v>>4]<<4)|shades[v&15] for v in pattern)

def ending(dst,base,y,lines,font):
    mp=base+2+w(dst,base)
    used={w(dst,p)&2047 for p in range(mp,mp+128*y,2)}
    free=iter(sorted(set(range(40,40+w(dst,base)//32))-used))
    tiles={' ':0}
    assert max(map(len,lines))<=40 and y+len(lines)<=26
    dst[mp+128*y:mp+4096]=bytes(4096-128*y)
    for iy,line in enumerate(lines,y):
        for x,c in enumerate(line.center(40)):
            if c not in tiles:
                t=tiles[c]=next(free)
                off=base+2+(t-40)*32
                dst[off:off+32]=tile_color(font[c],8 if base==0x4a024 else 7,5,0)
            struct.pack_into('>H',dst,mp+128*iy+2*x,tiles[c])

def card(dst,folder):
    def pattern(base,t):
        return base+2+(t-40)*32
    caps=(folder/'captions.4bpp').read_bytes()
    for title,y,x,width,indices,offsets in readcsv(folder/'captions.csv'):
        y,x=int(y),int(x)
        for k,(tid,raw) in enumerate(zip(indices.split(),offsets.split(),strict=True)):
            t=int(tid,16)
            if not title.startswith('—'):
                addr=(OVER if y==8 else CARD+128*y)+2*(x+k)
                struct.pack_into('>H',dst,addr,t)
            if raw!='blank':
                p=PSI+(t-0x560)*32 if t>=0x560 else pattern(TILES-2,t)
                dst[p:p+32]=caps[int(raw,16):int(raw,16)+32]
    letters=(folder/'lettering.4bpp').read_bytes()
    for kind,pos,addr,idx,raw in readcsv(folder/'lettering.csv'):
        base=TILES-2 if kind=='retina' else AGENTS[int(kind[-1])]
        t=int(idx,16)
        struct.pack_into('>H',dst,int(addr,16),t)
        if raw!='blank':
            p=pattern(base,t)
            dst[p:p+32]=letters[int(raw,16):int(raw,16)+32]
    measures=(folder/'measures.4bpp').read_bytes()
    assert len(measures)==576
    table=bytearray()
    for j,(agent,y,x,digits,offsets) in enumerate(readcsv(folder/'measures.csv')):
        assert int(agent)==j//2 and int(y)==20+j%2 and int(x)==11
        table+=word(0x61)
        for value in offsets.split():
            table+=word(0x580+int(value,16)//32)
    assert len(table)==84
    names=bytearray()
    for i,a in enumerate(AGENTS):
        start=a+2+w(dst,a)
        assert l(dst,0xf84c+i*4)==a and l(dst,0xf864+i*4)==start
        names+=dst[start+0x844:start+0x964]
    return measures,table,names

def apply_archive(dst,prefix):
    raw=prefix.with_suffix('.4bpp').read_bytes()
    with prefix.with_suffix('.csv').open(encoding='utf-8-sig',newline='') as f:
        for _,address,offset,size,_ in list(csv.reader(f,delimiter=';'))[1:]:
            p,i,n=int(address[1:],16),int(offset),int(size)
            assert n==32
            dst[p:p+n]=raw[i:i+n]

def overlay(before,after):
    # Positive byte offset, word count minus one, replacement words. Short
    # runs share a record if the gap would cost as much as the next header.
    assert len(before)==len(after)<32768 and len(before)%2==0
    runs=[]
    for p in range(0,len(before),2):
        if before[p:p+2]!=after[p:p+2]:
            if not runs or runs[-1][1]+4<p:runs.append([p,p+2])
            else:runs[-1][1]=p+2
    buf=bytearray()
    test=bytearray(before)
    for p,end in runs:
        test[p:end]=after[p:end]
        buf+=word(p)+word((end-p)//2-1)+after[p:end]
    assert test==after
    return bytes(buf)+word(65535)

class Space:
    def __init__(self,src,r):
        self.src,self.r=src,r
        self.free=[]
        self.packed={}
        self.blocks={}
    def reclaim(self,base,also_map):
        n=w(self.src,base)
        p=base+2
        end=p+n
        ranges=[(p,end)]
        if also_map:ranges.append((end,end+4096))
        cursor=p
        for start,stop in ranges:
            data=compress(self.src[start:stop])
            self.r[cursor:cursor+len(data)]=data
            self.packed[start]=cursor
            cursor+=len(data)
        assert cursor<ranges[-1][1]
        self.free.append((cursor,ranges[-1][1]))
    def add(self,key,data):
        n=len(data)+(len(data)&1)
        slots=[(b-a,a,b) for a,b in self.free if b-a>=n]
        if not slots:raise ValueError((key,n,self.free))
        _,p,b=min(slots)
        self.free.remove((p,b))
        if p+n<b:self.free.append((p+n,b))
        assert not p%2 and key not in self.blocks
        self.r[p:p+len(data)]=data
        self.blocks[key]=(p,len(data))
        return p

def prepare(src,r,private,font,files):
    draft,ends,items=read_text(private)
    font['!']=bytes.fromhex('00000000 000ff000 000ff000 000ff000 000ff000 000ff000 00000000 000ff000')
    regular=b''.join(font[ch] for ch in FONT)
    assert len(regular)==1536
    namefont=b''.join(tile_color(font[ch][4:]+bytes(4),7,4,2)[:28]+bytes(4) for ch in ABC+'.')
    alt=bytearray(src)
    for (a,y),lines in zip(ENDINGS,ends,strict=True):ending(alt,a,y,lines,font)
    archive=private/'rus2003/archive_2003'
    for f in ['profile','hud']+['name_'+str(i+1) for i in range(6)]:
        apply_archive(alt,archive/f)
    heights,maps,names=card(alt,private/'card2003')
    labels=private/'hud2003'
    art=(labels/'HUD_RU_32.4bpp').read_bytes()
    with (labels/'labels.csv').open(encoding='utf-8-sig',newline='') as stream:
        for row in list(csv.reader(stream,delimiter=';'))[1:]:
            q,i=int(row[-2][1:],16),int(row[-1])
            alt[q:q+32]=art[i:i+32]
    scan=(private/'rus2003_v2/scanman/Screen3_RU.4bpp').read_bytes()
    assert len(scan)==9600
    space=Space(src,r)
    for base,y in ENDINGS:space.reclaim(base,True)
    # The two campaigns use separate, identical copies of the final hologram.
    assert src[0x7ddf4:0x80374]==src[0x24cedc:0x24f45c]
    packed=b''.join(ptr(k)+ptr(v) for k,v in space.packed.items())+ptr(0)
    blocks=dict(scanbank=scan,story_data=draft,ru_font=regular,hudfont=namefont,
                measures=heights,measuremap=maps,namemaps=names,packed40=packed)
    changes={}
    for a,has_map in [(a,True) for a,y in ENDINGS]+[(TILES-2,True),(0x35f7c,False)]+[(a,False) for a in AGENTS]:
        p=a+2
        changes[p]=w(src,a)
        if has_map:changes[p+w(src,a)]=4096
    changes.update({PSI:0x320,OVER:256,0x1f98d4:111*32})
    records=[]
    for start,length in changes.items():
        end=start+length
        delta=overlay(src[start:end],alt[start:end])
        if len(delta)>2:
            key='patch_'+hex(start)
            blocks[key]=delta
            records.append((end,length//2,key))
    blocks['pausefont']=b''.join(font[ch][4:]+bytes(4) for ch in 'ПАУЗЧИТЫ')
    sleep=bytearray()
    for addr,text in SLEEP.items():
        assert src[addr-1]==255 or addr==0x2d8148
        assert len(text)<= (16 if addr>=0x2d81d3 else 14)
        sleep+=ptr(addr)+word(len(text))+bytes(ABC.index(c)+1 if c!=' ' else 0 for c in text)
        if len(sleep)%2:sleep+=bytes(1)
    blocks['sleeplabels']=sleep+ptr(0)
    strings=menu(src)
    body=bytearray()
    stringspec=[]
    for addr,(size,text,dx) in strings.items():
        assert len(text)<=size,(hex(addr),size,text)
        stringspec.append((addr,size,dx,len(body)))
        body+=enc(text.ljust(size))
    blocks['menu_data']=body
    blocks['itemnames']=b''.join(bytes(ord(ch) if ch in ' 12345' else 128+FONT.index(ch) for ch in name.center(11))+bytes([src[0x103fe+12*j]]) for j,name in enumerate(items))
    assert len(blocks['itemnames'])==540
    for i,name in enumerate(items[:35]):
        label=name+(' 127' if i<=4 else ' 3' if i in (0x12,0x14) else '')
        assert len(label)<=14 and len(label.replace(' ',''))<=12,label
    for name,value in sorted(blocks.items(),key=lambda x:-len(x[1])):
        space.add(name,value)
    overlays=b''.join(ptr(end)+word(count)+ptr(space.blocks[key][0]) for end,count,key in records)+ptr(0)
    space.add('overlays40',overlays)
    entries=bytearray()
    for j in range(45):
        entries+=ptr(0x103f3+j*12)+word(10)+word(0)+ptr(space.blocks['itemnames'][0]+j*12)
    for addr,size,dx,off in stringspec:
        entries+=ptr(addr)+word(size-1)+word(dx&65535)+ptr(space.blocks['menu_data'][0]+off)
    space.add('dictionary',entries+ptr(0))
    files['native.bin']=src[0x3f0800:0x3f0856] if src[0xffbe:0xffc0]==word(0x4ef9) else src[0xffbe:0x10014]
    assert files['native.bin'][:6].hex()=='101d024000ff'
    defs={k:v[0] for k,v in space.blocks.items() if not k.startswith('patch_')}
    defs.update(fontbytes=len(regular),story_end=defs['story_data']+len(draft)-2)
    asm=''.join(f'.equ {name}, {pos}\n' for name,pos in defs.items())+RUNTIME
    return asm,dict(blocks=space.blocks,free=space.free,maps=len(records),packed=space.packed)

def install(patch,hook,mars):
    hook(0x2580,'4ef9000346d8','dma40')
    hook(0x2594,'33c2ffff0016','dma_ready40')
    hook(0xbae,'487900016712','story40')
    hook(0x1f3bd0,'4eb90000148e','dim40',True)
    hook(0xf8d18,'4879000f9fb0','credits40')
    hook(0xffbe,'4ef9003f0800' if mars else '101d024000ff','text40')
    hook(0xf942a,'4bf9000103f3','item40')
    hook(0x3bfbc2,'4eb9003db798','gap40',True)
    patch(0x3bfbb2,'4feffff4',bytes.fromhex('4feffff0'))
    patch(0x3bfbfc,'4fef000c',bytes.fromhex('4fef0010'))
    for addr in [0x3bfbf6,0x3bfc02]:hook(addr,'4eb9000f948a','center40',True)
    hook(0xf949a,'7000101d0c000020','hudglyph40')
    hook(0xf60a,'4ef9003db0e0','card40')
    hook(0xfa48,'204a41e80844','name40',True)
    hook(0x3db10e,'43f90000faf4','measure40')
    hook(0x89dc,'43f9ffff8934','scan40')
    hook(0x2d80ac,'700010186b22','sleep40')
    hook(0x702e,'4bf90000706a','sleep_title40',True)
    hook(0x3bd132,'363ce8a27e06','page_title40')
    hook(0x70b4,'23f9ffff20e0ffff26b8','wake40')

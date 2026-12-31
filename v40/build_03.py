"""Layer 40t03 on the exact bilingual 40t02 pair and the owner's panel export."""
from pathlib import Path
import argparse,csv,json
from build import assemble,checksum,ptr,sha,word,w,l
from assets import ABC,FONT,enc
from strings import SLEEP
from runtime_03 import CODE

FILES=(
 ('Cyber-Cop_v40_test02.bin','81689e6f8b9dafd2d5d0a1cfddabd312b68d954f8768de98f309a4b329b24f73','Cyber-Cop_v40_test03.bin'),
 ('Cyber-Cop_40t02_32X_02.32x','91543b7c79de372bfa36cdb39f73ac70611560cbd32517f72ee16c92fdcfe3db','Cyber-Cop_40t03_32X_03.32x'))
BASE=0x3ef662

def pixels(raw):
    return [v for x in raw for v in (x>>4,x&15)]
def packed(seq):
    assert len(seq)%2==0
    return bytes(x*16+y for x,y in zip(seq[::2],seq[1::2]))
def strip(raw):
    p=pixels(raw)
    return [sum((p[i+8*y:i+8*y+8] for i in range(0,len(p),64)),[]) for y in range(8)]
def tiles(rows):
    return b''.join(packed(row[i:i+8]) for i in range(0,len(rows[0]),8) for row in rows)

def shop(src):
    # Reconstruct the owner's 40t02 lettering in its original tile order.
    bank=bytearray(src[0x4d068:0x51428])
    p=0x4bfc0
    while w(src,p)!=65535:
        a=w(src,p)
        n=2*(w(src,p+2)+1)
        bank[a:a+n]=src[p+4:p+4+n]
        p+=4+n
    def get(t):
        return strip(bank[(t-40)*32:(t-37)*32])
    place,funds,take=get(0x70),get(0x8e),strip(bank[(0xab-40)*32:(0xaf-40)*32])
    for y in range(2,7):
        r=place[y]
        assert r[23]==11
        place[y]=r[:22]+r[21:23]
        r=funds[y]
        # Expand both middle columns and use one spare pixel on each side.
        assert r[0]==r[-1]==11
        funds[y]=r[1:4]+r[3:20]+r[19:23]
    for y in range(3,8):
        r=take[y]
        # The BUY button begins at column 6 in this group of tiles.
        take[y]=r[:6]+[15]+r[6:25]+r[26:]
    return tiles(place)+tiles(funds)+tiles(take)

def atlas(src):
    # The QR modules and the URL are never rewritten. The two rows of
    # heading tiles use a new set of patterns after the English QR image.
    title='ИНТЕРАКТИВНЫЙ АТЛАС ПО ИГРЕ'
    parts=[]
    for letter in title:
        if letter==' ':
            parts.append(([],4))
            continue
        off=0x4784c+ABC.index(letter)*32
        dots=[(i%8,i//8) for i,col in enumerate(pixels(src[off:off+32])) if col]
        a=min(x for x,y in dots)
        parts.append(([(x-a,y) for x,y in dots],max(x for x,y in dots)-a+1))
    width=sum(n+1 for _,n in parts)-1
    assert width<=320
    grid=[[0]*320 for _ in range(16)]
    x=(320-width)//2
    for dots,n in parts:
        for i,j in dots:grid[2+j][x+i]=1
        x+=n+1
    pats={}
    table=bytearray(256)
    for y in range(2):
        for x in range(40):
            t=tiles([r[8*x:8*x+8] for r in grid[8*y:8*y+8]])
            if any(t):
                k=128*y+2*x
                table[k:k+2]=word(pats.setdefault(t,0x190+len(pats)))
    return b''.join(pats),table

def terminal(src):
    result=bytearray(src[0x7ebe:0x7ebe+134])
    for i,line in [(1,' --ВАШ ДОСТУП--'),(4,' ВЫКЛЮЧИТЬ ТРЕВОГУ'),(5,' ВКЛЮЧИТЬ ТРЕВОГУ'),(6,' ПОЛУЧИТЬ ДОСТУП')]:
        assert len(line)<=18
        data=bytes(96+ABC.index(c) if c in ABC else ord(c) for c in line.ljust(18))
        assert max(data)<128
        result[i*19:i*19+18]=data
    return bytes(result)

def panels(src,folder):
    raw=(folder/'panels.4bpp').read_bytes()
    assert sha(raw)=='b1a91549ebb096dc54728b2355bc14bcceee6a835eb5f5e882005ada9c86bca8'
    table=bytearray(256)
    with (folder/'panels.csv').open(encoding='utf-8-sig',newline='') as f:
        for i,(ident,address,off,size,_) in enumerate(list(csv.reader(f,delimiter=';'))[1:]):
            t=int(ident,16)
            base=0x183f2+128*t
            assert int(address[1:],16)==base and int(off)==i*128 and int(size)==128
            for b in (0x196000,0x29a392,0x2a2392):
                assert src[base:base+128]==src[b+128*t:b+128*(t+1)]
            table[t]=i+1
    assert sum(bool(t) for t in table)==19 and len(raw)==19*128
    return table,raw

def frames(src):
    # Sparse pressed bevels in Genesis sprite column order. The translated
    # rightmost ink is at 19. Share the next button's left bevel, column 20.
    buf=bytearray(src[0x24716a:0x24766a])
    assert len(buf)==1280
    def pos(x,y):
        return 768+(x//8)*64+y*4+(x%8)//2
    for y in range(11):
        a,b=pos(19,y),pos(20,y)
        assert not buf[b]
        buf[b]=((buf[a]&15) if y in (0,10) else 9)<<4
        if 0<y<10:buf[a]&=0xf0
    return bytes(buf)

def labels():
    menu={0x1d6000:'СТАНДАРТНЫЙ АГЕНТ',0x1d6018:'СОЗДАТЬ СВОЕГО АГЕНТА',
          0x145b:'ВЕРНУТЬ  СТЕРЕТЬ  ПОДТВЕРДИТЬ',
          0x299b44:'СВЕТИЛЬНИКИ',0x1d613e:'ЧУВСТВИТЕЛЬНОСТЬ',
          0x1d6080:'САУНД ТЕСТ',0xf9d9e:'САУНД ТЕСТ',0x1aaab6:'БЕСК. ПСИОНИКА'}
    for i,line in enumerate(('НАЧАТЬ ОСНОВНУЮ ИГРУ','НАЧАТЬ АДДОН С АМИГИ','ПРОДОЛЖИТЬ ИГРУ','ПРОДОЛЖИТЬ АДДОН')):
        menu[0x228168+24*i]=line
    cheats=['БЕСК. ЭНЕРГИЯ','БЕСК. БАТАРЕЯ','БЕСК. ЖИЗНИ','АВТОМАТИЧ. СОН']
    menu.update(zip((0xf9e14,0xf9e32,0xf9e50,0xf9e6e),cheats))
    sleep=dict(SLEEP)
    sleep.update(zip((0x2d81d3,0x2d81f0,0x2d8201,0x2d820f),cheats))
    sleep.update({0x2d8195:'ПОЛОСЫ НА СТЕНАХ',0x2d81a1:'СВЕТИЛЬНИКИ',0x2d81e3:'БЕСК. ПСИОНИКА'})
    return menu,sleep

def build03(src,mars,folder):
    assert sha(src)==FILES[mars][1]
    result=bytearray(src)
    data,limit=0x2455c4,0x24714a
    defs={}
    def add(name,raw):
        nonlocal data
        assert data+len(raw)<=limit,(name,len(raw),limit-data)
        defs[name]=data
        result[data:data+len(raw)]=raw
        data+=(len(raw)+1)&~1
        return defs[name]
    def patch(p,expected,new):
        prev=bytes.fromhex(expected)
        assert prev==result[p:p+len(prev)] and len(prev)==len(new),(hex(p),result[p:p+len(prev)].hex())
        result[p:p+len(new)]=new

    index,raw=panels(src,folder)
    add('panelindex',index)
    add('paneltiles',raw)
    add('terminal',terminal(src))
    add('shopart',shop(src))
    qtiles,qmap=atlas(src)
    add('qrtiles',qtiles)
    add('qrmap',qmap)
    defs['qrsize']=len(qtiles)
    menu,sleep=labels()
    table=bytearray()
    for addr,text in sleep.items():
        table+=ptr(addr)+word(len(text))+bytes(ABC.index(c)+1 if c in ABC else 34 if c=='.' else 0 for c in text)
        if len(table)%2:table+=bytes(1)
    result[0x3ef3b6:0x3ef3ba]=ptr(add('sleep03',table+ptr(0)))

    # Shop text, HUD text and gameplay flags have independent lengths.
    names={10:'ОСЛЕПИТЕЛЬ',17:'МУЛЬТИВИЗОР',39:'БИОНИЧ. РУКИ',40:'БИОНИЧ. НОГИ'}
    names.update({25+j:'ГОЛОГРАММА '+str(j+1) for j in range(3)})
    hud=bytearray()
    for j in range(45):
        slot=0x49bc8+12*j
        s=names.get(j)
        if not s:
            s=''.join(FONT[c-128] if c>=128 else chr(c) for c in src[slot:slot+11]).strip()
        assert len(s)<=12,s
        p=0x244fc0+12*j
        assert l(src,p)==0x103f3+12*j and l(src,p+8)==slot
        # Digits in the regular Russian bank start at row 1, just like
        # letters. Use those tiles in the shop, not the higher Latin ones.
        # Replace all 12 cells, even after switching to a shorter name.
        # The old records interleave text and flags. Do not extend in place.
        label=enc(s if len(s)==12 else s.center(11)+' ')
        assert len(label)==12 and all(i==32 or 128<=i<176 for i in label)
        dest=add('name'+str(j),label)
        assert dest==defs['name0']+12*j
        result[p+4:p+12]=word(11)+word(0)+ptr(dest)
        if j<35:
            # The HUD's own digits have the same baseline as its letters.
            label=bytes(ord(c) if c in ' 12345' else 128+FONT.index(c) for c in s)
            hud+=label.ljust(12,b' ')
            assert len(s.replace(' ',''))+(3 if j<5 else 1 if j in (18,20) else 0)<=12
    add('hudnames',hud)
    for p in range(0x244fc0+45*12,0x244fc0+1536,12):
        addr=l(src,p)
        if addr in (0x1d602c,0x255ffe):
            # Leave native pointers and original text active.
            result[p:p+4]=ptr(0xffffffff)
        if addr not in menu:continue
        n=w(src,p+4)+1
        s=menu.pop(addr)
        raw=enc(s.ljust(n))
        dest=l(src,p+8)
        if len(raw)>n:
            dest=add('label'+hex(addr),raw)
            result[p+4:p+12]=word(len(raw)-1)+word(0xfffc if addr==0x145b else 0)+ptr(dest)
        else:result[dest:dest+n]=raw
    assert not menu,menu
    from accents_03 import accents,FIRST
    accent=accents(src,result)
    defs['whitecount']=len(accent)//4
    defs['whitefirst']=FIRST
    add('bright03',accent)
    asm=''.join(f'.equ {name},{value}\n' for name,value in defs.items())+CODE
    code,symbols=assemble(asm,BASE,{'frames.bin':frames(src)})
    end=BASE+len(code)
    assert end<=0x3f0000 and src[BASE:end]==word(0x511e)*(len(code)//2)
    result[BASE:end]=code
    def link(p,expected,label,call=False):
        size=len(bytes.fromhex(expected))
        patch(p,expected,word(0x4eb9 if call else 0x4ef9)+ptr(symbols[label])+word(0x4e71)*((size-6)//2))
    link(0xbe0,'c0fc008004400080','entry')
    link(0x3ef116,'33c2ffff0016','ready03')
    link(0x1f3ad2,'4eb900002580','qr03',True)
    link(0x3904,'2679ffff2282d6c1','panel03')
    link(0x7dfe,'45f9ffff27a6','access03',True)
    # The suffix F enters this procedure via $3bc080 at $9a66.
    assert l(src,0x3bc082)==0x9a66
    link(0x9a5e,'d442d44226712000','indicator03')
    link(0x2d80ac,'4ef9003ef3ac','sleep03draw')
    link(0x1f133a,'23fc0024716affff0018','bevel03',True)
    link(0x7e14,'47f900030716','access_font',True)
    link(0x7e3a,'040000300600001b6006','access_digit')
    link(0xcea,'4eb90000f7b2','password03',True)
    link(0xf614,'33fc0003ffff2a38','first03',True)
    link(0x1f114e,'4eb9001f116c4ef90000f6aa','card03')
    link(0xffa2,'3039ffff4412','item03')
    link(0xf942a,'4ef9003ef27e','hud03')
    link(0xf9336,'3e3c000e383ce91e','clear03')
    # Preserve the native name-only centre already computed in D3.
    for p in [0x3bfbf6,0x3bfc02]:
        patch(p,'4eb9003ef2ac',word(0x4eb9)+ptr(0xf948a))
    # Both directions toggle a binary choice. Front-end mouse edges
    # use the same path as the pad. Keep ordered (3+) lists unchanged.
    # The mouse on/off row (bit 8) deliberately keeps its original
    # device handling, including the sleep menu's recovery click.
    patch(0x3c24ea,'000002dc',ptr(0x2ff))
    link(0xf67e0,'3839ffff000632004641c841','cheats03')
    patch(0x3bc2ce,'0804000356c00240000113c0ffff0f10',
          bytes.fromhex('0a390001ffff0f104ef900185cfc4e71'))
    assert src[0x1ab178:0x1ab180].hex()=='0a790001ffff0f00'
    patch(0x3bc326,'0804000257c0',word(0x4ef9)+ptr(0x1ab178))
    audio=None
    if mars:
        from sound_03 import install
        audio=install(result,folder.parents[1]/'mars_game05/recapture')
    patch(0x1f98ce,b'40t02'.hex(),b'40t03')
    for p in (0x120,0x150):
        result[p:p+48]=(b'Cyber-Cop 40t03'+(b' 32X 03' if mars else b'')).ljust(48)
    assert len(result)==0x400000 and result[0x200000:0x220000]==src[0x200000:0x220000]
    assert result[0x103f3:0x1060f]==src[0x103f3:0x1060f]
    assert result[0x1f8000:0x1f9400]==src[0x1f8000:0x1f9400]
    result[398:400]=word(checksum(result))
    return bytes(result),dict(sha256=sha(result),checksum=result[398:400].hex().upper(),
                              audio=audio,code_bytes=len(code),data_end=data,remaining=limit-data,symbols=symbols)

def main():
    if not __debug__:raise SystemExit('Assertions must be enabled')
    p=argparse.ArgumentParser()
    p.add_argument('workspace',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for i,(before,_,name) in enumerate(FILES):
        dest=args.out/name
        data,info=build03((args.workspace/before).read_bytes(),i,args.workspace/'private/rus2003/archive_2003')
        if dest.exists() and dest.read_bytes()!=data:raise FileExistsError(dest)
        dest.write_bytes(data)
        dest.with_suffix('.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
        print(name,info['checksum'],info['sha256'],info['code_bytes'],info['remaining'])
if __name__=='__main__':main()

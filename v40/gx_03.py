"""Genesis Plus GX libretro. See TEST_40T03. Only controller input and RAM probes."""
from pathlib import Path
import ctypes as c
import json,struct,zlib,sys
import numpy as np
from build import HERE,sha

def video(ptr,w,h,stride):
    global pixels
    if ptr and w==320 and h==224:
        pixels=np.frombuffer(c.string_at(ptr,h*stride),np.uint16).reshape(h,-1)[:,:320]
def capture(name):
    p=pixels.astype('uint32')
    rgb=np.stack([(p>>n&m)*255//m for n,m in [(11,31),(5,63),(0,31)]],axis=2).astype('uint8')
    data=b''.join(b'\0'+row.tobytes() for row in rgb)
    def chunk(tag,body):
        return struct.pack('>I',len(body))+tag+body+struct.pack('>I',zlib.crc32(tag+body))
    header=struct.pack('>IIBBBBB',320,224,8,2,0,0,0)
    (out/(name+'.png')).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b''))

if not __debug__:raise SystemExit('Assertions required')
out=Path(sys.argv[3])
out.mkdir(exist_ok=True,parents=True)
setup=(HERE.parent/'renderlab/bench.py').read_text(encoding='utf-8').split('def cycle():')[0]
exec(setup.replace('from probe import Replay, verify','').replace('lambda *a: None','video'))
core.retro_set_controller_port_device(1,2)
core.retro_serialize_size.restype=L
for fn in [core.retro_serialize,core.retro_unserialize]:
    fn.argtypes=[V,L]
    fn.restype=B
def save():
    s=c.create_string_buffer(core.retro_serialize_size())
    assert core.retro_serialize(s,len(s))
    return s
def load(s):
    global pad
    pad=()
    mouse[:]=[0]*16
    assert core.retro_unserialize(s,len(s))
def byte(a):return c.c_ubyte.from_address(base+(a^1))
def wr(a,value):H.from_address(base+a).value=value
def pos(x,y):
    wr(0x1a4,x)
    wr(0x1a6,y)
    wr(0x1a0,1)
    frames(14)
def state():
    b=lambda addr:byte(addr).value
    return (b(0x2710),b(0x2711),word(0x10a),0 if b(0x107) else b(0x120)+1,
            int(bool(b(0x108)))+2*int(bool(b(0xf16))),b(0x856),
            word(0xf00)&1 if sleep else b(0xf10),
            word(0xf0c if sleep else 0xf12)>>8,word(0x200),word(0x1a2))
def tap(k):
    if k<4:
        mouse[k]=1
        frames(6)
        mouse[k]=0
        frames(35)
    else:press(k,30)
def check(i,key,expect):
    before=state()
    tap(key)
    expected=list(before)
    expected[i]=expect
    assert state()==tuple(expected),(sleep,i,key,before,expect,state())
    stats['switches']+=1

frames(40)
frames(10,3,7)
frames(810)
press(3,125)
capture('menu')
start=save()
stats=dict(sha=sha(rom),switches=0,ordered=0,cheats=0,frames=[])
for sleep in (False,True):
    load(start)
    if sleep:
        press(0,105)
        press(0,230)
        press(3,80)
        assert word(0x26ba)==0x7070
        capture('sleep')
    else:
        for i in range(3):press(5,25)
        press(0,110)
        capture('settings')
    for i,y in enumerate((22,34,None,46,58,70,82,94,106,124)):
        if sleep:
            if y is None:continue
            pos(180,y)
            byte(0x119).value=(0,1,2,2,3,11,12,13,14,10)[i]
        else:assert word(0x4416)==i
        orig=save()
        if i in (0,1,5,6,8):
            for key in (2,3,6,7):
                load(orig)
                first=state()[i]
                mask=1 if i in (6,8) else 255
                # Front mouse setting is pad-only. In sleep click again to
                # recover without reaching for the pad, even when disabled.
                if i==8 and not sleep and key<4:mask=0
                check(i,key,first^mask)
                check(i,key,first)
        else:
            lo,hi,inc={2:(0,25,1),3:(0,4,1),4:(0,3,1),7:(16,32,4),9:(0,8,1)}[i]
            for k,sign,end in ((2,1,hi),(3,-1,lo),(2,1,hi)):
                for _ in range(abs(end-state()[i])//inc+1):
                    check(i,k,max(lo,min(hi,state()[i]+sign*inc)))
                    stats['ordered']+=1
        load(orig)
        if not sleep:press(5,25)
load(start)
for i in range(7):press(5,27)
press(0,105)
capture('cheats')
for i,addr in enumerate((0x104,0xf14,0x105,0x106,0x12c)):
    for key in (2,3,6,7):
        a=byte(addr).value
        tap(key)
        assert byte(addr).value==255-a and word(0x4416)==i
        stats['cheats']+=1
    press(5,26)
load(start)
press(0,100)
press(5,35)
frames(210,0,6)
frames(80)
assert word(0x802)==1 and word(0x2a38)==3
capture('first')
for name,x,code,wait in [('pass',175,2,110),('accept',137,1,155),('buy',159,4,45),
                          ('up',138,3,45),('down',179,5,45)]:
    pos(x,94)
    capture(name+'_before')
    mouse[2]=1
    found=False
    for tick in range(12):
        frames(1)
        if word(0x828)==code and not found:
            found=True
            stats['frames'].append((name,tick+1))
        if tick==3:capture(name)
    assert found,name
    mouse[2]=0
    frames(wait)
    assert not word(0x828),name
    capture(name+'_free')
    if name=='pass':assert word(0x2a38)==4
    if name=='accept':assert word(0x802)==2
load(start)
press(0,105)
press(0,230)
frames(40)
play=save()
stats['panels']={}
for name,addr,x,y in [('bomb',0x184ab0,159,111),('gate',0x7726,130,111),
                      ('lock',0x944c,159,111),('scan',0x8732,150,115)]:
    load(play)
    wr(0x26bc,224)
    wr(0x26b8,addr>>16)
    wr(0x26ba,addr&65535)
    frames(80)
    wr(0x26ea,255)
    frames(55)
    pos(x,y)
    capture(name+'ready')
    region=np.s_[y-7:y+9,x-15:x+16]
    prev=pixels[region].copy()
    mouse[2]=1
    frames(12)
    capture(name+'held')
    changed=int(np.count_nonzero(prev!=pixels[region]))
    assert changed>20,name
    stats['panels'][name]=changed
    mouse[2]=0
    frames(40)
    capture(name+'free')
    # A rejected empty door code fades the whole panel.
    if name!='lock':assert np.array_equal(prev,pixels[region])
core.retro_unload_game()
core.retro_deinit()
(out/'gx.json').write_text(json.dumps(stats,indent=2))
print('PASS',stats)

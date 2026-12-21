"""Press between two motion batches, including saturated edges and interrupted updates."""
from test_16 import machine,word,run,read
from random import Random
import sys
a,b=map(machine,sys.argv[1:3])
rng=Random(1702)

def move(u,dx,dy):
    word(u,0x184,dx,4)
    word(u,0x188,dy,4)

def commit(u):
    run(u,0x30be88)
    run(u,0x18347e,0x1834ae)
    run(u,0x1834ae,0x1834e0)
    word(u,0xf89,0,1)

def same():
    for k in (0x1a4,0x1bc):assert read(a,k,4)==read(b,k,4),(k,i,read(a,k,4),read(b,k,4))

def edge(u,key):
    # Simulate the poll's OR into edge and its current held state.
    u.mem_write(0x18013c,bytes.fromhex(f'007900{key:02x}ffff019033fc00{key:02x}ffff018c4e75'))
    u.ctl_remove_cache(0x18013c,0x180150)
    run(u,0x30bec0)

for i in range(1620):
    x,y=rng.choice(((319,0),(0,223),(128,76),(62,9),(64,135)))
    first=(rng.randrange(-85,86),rng.randrange(-84,85))
    last=tuple(-d for d in first) if i%4==0 else (rng.randrange(-90,91),rng.randrange(-90,91))
    if first==(0,0):first=(1,1)
    total=tuple(k+q for k,q in zip(first,last))
    key=1+i%2
    mode=[0x2106,0x8358,0x7070][(i//9)%3]
    for u in (a,b):
        for k,v in [(0x200,1),(0x1a0,1),(0x1a2,i%9),(0x1a4,x),(0x1a6,y),
                    (0x1bc,i%8),(0x1be,(i//8)%8),(0x274,1),(0x206,0x5348),
                    (0x192,0xff00),(0x29c4,0x461),(0x29ca,0x904),(0x190,0),
                    (0x18c,0),(0xf88,0),(0xe98,0)]:
            word(u,k,v)
        word(u,0x26b8,mode,4)
        word(u,0x2794,0x4d38,4)
        if i%5==1:
            move(u,34,-8)
            run(u,0x30be88)
            run(u,0x18347e,0x1834ae)
        move(u,*first)
    edge(b,key)
    assert read(b,0xe98,1)==b'\xff'
    move(b,*total)
    edge(b,0)
    if i%5==1:
        # Resume at Y (the preceding X write clobbered no address registers).
        for u in (a,b):
            run(u,0x1834ae,0x1834e0)
            word(u,0xf89,0,1)
    commit(a)
    commit(b)
    same()
    assert int.from_bytes(read(b,0x23a),'big')==key and not any(read(b,0x190))
    move(a,*last)
    commit(a)
    run(a,0x183818)
    assert read(a,0x29c8,8)==read(b,0xf80,8),(i,first,last)
    commit(b)
    same()
    assert not any(read(b,0x23a,2)) and not any(read(b,0x184,8))
print('1620 click coordinates + tail previews + final positions across nine sensitivities OK')
for i,(k,v,n) in enumerate(((0x200,0,2),(0x1a0,0,2),(0x274,0,2),(0x206,0,2),
                            (0x2794,0,4),(0x192,0,1),(0x7dca,0xb1,2))):
    word(b,0x26b8,0x8d42,4)
    original=bytes(read(b,k,n))
    word(b,k,v,n)
    move(b,15,16)
    edge(b,1)
    assert not any(read(b,0xe98,1))
    word(b,0x190,0)
    b.mem_write(0xffff0000+k,original)
for key in (4,8):
    edge(b,key)
    assert not any(read(b,0xe98,1))
    word(b,0x190,0)
edge(b,1)
word(b,0x190,0)
edge(b,0)
assert not any(read(b,0xe98,1))
print('device loss, inactive pointer, locked lift, non-gameplay, mode/start bypass OK')

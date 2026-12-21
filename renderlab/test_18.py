"""CPU regression checks: 18.bin [18-visual-reference.bin GS0.ram GS1.ram ...]."""
from pathlib import Path
import struct,sys,random
from test_14 import draw
from probe import Replay

def queue(s):
    end=s.rd(0x4fd4,4)-0xffff0000
    return bytes(s.u.mem_read(0xffff4fd8,end-0x4fd8))

def sorting(rom,ram):
    s=Replay(rom,ram)
    rng=random.Random(18)
    for n in (0,1,7,13,14,15,33,66,100,131,132,144):
        for kind in range(6):
            keys=[rng.randrange(-32768,32768),0,rng.randrange(0,0x2000),rng.randrange(-4,5)]
            values=[[rng.randrange(-32768,32768) for _ in range(n)],
                    [rng.choice(keys) for _ in range(n)],list(range(n)),list(range(n))[::-1],
                    [0]*n,[rng.randrange(0x1800,0x1900) for _ in range(n)]][kind]
            s.u.mem_write(0xffff0000,s.ram)
            s.write(0x4fd4,0xffff4fd8+4*n,4)
            for i,k in enumerate(values):
                s.write(0x6000+2*i,k)
                s.write(0x4fd8+4*i,0xffff6000+2*i,4)
            s.run(0x3eb0)
            expected=sorted(range(n),key=lambda j:-values[j])
            assert queue(s)==b''.join(struct.pack('>I',0xffff6000+2*i) for i in expected),(n,kind)
            assert bytes(s.u.mem_read(0xffff0e00,256))==s.ram[0xe00:0xf00]
    print('72 stable queue cases')

if __name__=='__main__':
    sorting(sys.argv[1],sys.argv[3])

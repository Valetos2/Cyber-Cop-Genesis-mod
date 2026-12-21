"""Compare LAB02 and LAB03 from one private lab RAM snapshot."""
import sys
from random import Random

from arena import XS, ZS, layout, at
from probe import Replay


def compare(before, after, snapshot, count=2400):
    a, b = [Replay(rom, snapshot) for rom in (before, after)]
    ram = bytearray(a.ram)
    grid = layout()
    free = [(x,z) for z in ZS for x in XS if not grid[at(x,z)]
            and 6 < x < 42 and 8 < z < 36]
    rng = Random(303)
    polygons = 0
    for i in range(count):
        x,z = rng.choice(free)
        x = x*256 + rng.randint(8,248)
        z = z*256 + rng.randint(8,248)
        yaw = rng.randrange(512)*2
        y = (220,260,300,256,180,350,400)[i%7]
        ram[0x2624:0x2626] = y.to_bytes(2,'big')
        ram[0x120] = (i // 3) % 4
        ram[0x107] = 255 if i % 5 == 0 else 0  # dithering disabled
        ram[0x108] = 255 if (i // 7) & 1 else 0  # stripe disabled
        a.ram = b.ram = bytes(ram)
        pitch = (-100,-80,-40,-1,0,1,40,80,100,rng.randint(-100,100))[i%10]
        args = (rng.choice([1,3]),x,z,yaw,pitch,rng.randrange(4),0,rng.choice([16,20,24]))
        old, new = (q.scene(*args) for q in (a,b))
        assert old == new, (i,args,y,ram[0x120],ram[0x107],ram[0x108],
                            [(j,u,v) for j,(u,v) in enumerate(zip(old,new)) if u!=v][:8])
        assert a.calls == b.calls
        polygons += b.calls['0x1a3000']
    print(f'{count} complete framebuffers match ({polygons} polygon calls)')


if __name__ == '__main__':
    compare(*sys.argv[1:4])

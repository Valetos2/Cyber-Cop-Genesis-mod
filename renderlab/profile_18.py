"""Private CPU replay. Run once per cart: profile_18.py CART GX GS0.ram GS1.ram 17.bin.
Use the *same* 38t17 walking inputs for other carts (last argument, even when timing v37).
No VRAM/DMA, input loop, HUD, waits or emulator overhead included.
"""
import sys
import csv
from pathlib import Path
from probe import Replay
import profile_15 as gx
import contextlib,io,hashlib

def walk(cart,capture,n=150):
    s=Replay(cart,capture)
    s.u.mem_write(0xffff0000,s.ram)
    for i in range(n+1):
        s.write(4,0xfe)
        s.write(6,0xfe)
        yield bytes(s.u.mem_read(0xffff0000,65536))
        for pc in (0x3b46,0xac1e,0x3b7c,0xb428):
            s.run(pc)

def report(scene,i,ram,reach):
    # A running game loads this word on level entry; a 17 GST still
    # carries 17's palette in both RAM copies. Only migrate normal colour.
    if gx.rom[0x1f98ce:0x1f98d3]==b'38t18':
        current=bytearray(ram)
        for a in (0x284e,0x296e):
            if current[a:a+2]==b'\x00\x0e':current[a:a+2]=b'\x02\x22'
        ram=bytes(current)
    gx.r.ram=ram
    with contextlib.redirect_stdout(io.StringIO()):
        arr=gx.measure(reach=reach)
    def word(a):return int.from_bytes(ram[a:a+2],'big')
    kinds=gx.count()[0]
    return (scene,i,reach,word(0x2622),word(0x2626),gx.tick.value//7,
            kinds[1],sum(kinds.values())-kinds[1],gx.v[6],gx.v[7],
            hashlib.sha256(arr[0x8934:0xb934]).hexdigest())

if __name__=='__main__':
    out=csv.writer(sys.stdout)
    out.writerow('save step range x z clocks walls other sprites edges world'.split())
    for i,ram in enumerate(walk(sys.argv[5],sys.argv[3])):
        for reach in (16,24):
            out.writerow(report(0,i,ram,reach))
    for reach in (16,20,24,28,32):
        out.writerow(report(1,0,Path(sys.argv[4]).read_bytes(),reach))

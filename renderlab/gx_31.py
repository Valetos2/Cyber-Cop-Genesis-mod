"""gx_31.py 38t31.bin gx.so 1 [output_directory]. Pad test after staged access."""
from pathlib import Path
import sys
exec(Path(__file__).with_name('gx_29.py').read_text().split('if camp==0:')[0])
press(0,200)
assert view()==0x2106
def cursor():
    return word(0x202a)*65536+word(0x202c),word(0x29ce)-128,word(0x29c8)-128

# Enter lift panel and supply the pass, then select 3F.
wr(0x200,0)
wr(0x26bc,224)
wr(0x26b8,0x8c78,4)
frames(78)
wr(0x26eb,255,1)
frames(70)
assert view()==0x8d42
wr(0x202a,0x5876,4)
frames(20)
assert cursor()==(0x5876,96,64)
if len(sys.argv)>4:
    Path(sys.argv[4],'lift.ram').write_bytes(bytes(byte(i) for i in range(65536)))
frames(9,0)
assert word(0x7dca)==0xb1 and word(0x218e)==4
frames(6)
expected=(0x56a8,216,160)
seq=set()
for k in (7,6,4,5,0,3,7,6,0,4,5):
    for j in range(16):
        frames(1,*((k,) if j<10 else ()))
        assert cursor()==expected and view()==0x8d42 and word(0x218e)==4,(k,j,cursor())
        seq.add(word(0x2190))
assert seq=={0,2,4}
frames(230)
assert view()==0x2106 and word(0x2606)==2 and not byte(0x2715)
print('5F -> 3F, Mouse Off, accepted, pad fixed on Use for 176 VBlanks, arrival OK')
for i in range(52):wr(0x2f50+i,[18,82,20][i] if i<3 else 255,1)
wr(0x2740,1)
wr(0x21ba,82)
wr(0x2a22,15,1)
wr(0x270a,255,1)
wr(0x202a,0x566c,4)
wr(0x138,255,1)
frames(45)
assert word(0x21ba)==82
frames(360,0)
frames(42)
assert word(0x21ba)==18 and word(0x2740)==0 and [byte(0x2f50+i) for i in range(3)]==[18,18,20]
print('Repair: held B on second Drink, grouped with the first Drink OK')
wr(0x26b8,0x8c78,4)
frames(80)
wr(0x26eb,255,1)
frames(60)
wr(0x202a,0x5876,4)
frames(20)
press(7,20)
assert cursor()!=(0x5876,96,64)
print('Second visit, pad unlocked OK')

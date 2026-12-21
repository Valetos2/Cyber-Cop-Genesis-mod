"""Time the optional HUD at the same positions and angles as time_08.
Usage: python time_14.py ROM GXCORE LAB_RAM [off|on|none]
"""
from pathlib import Path
src=Path(__file__).with_name("time_08.py").read_text()
src=src.replace('def run(start):','''def run(start):
    if start==0xcf72 and sys.argv[4]!="none":
        start=int.from_bytes(rom[0x2142:0x2146],"big")''')
src=src.replace('        for i in range(15):put', '''        wr(0x26c,258,2)
        wr(0xf18,255 if sys.argv[4]=="on" else 0,1)
        for i in range(15):put''')
exec(src)

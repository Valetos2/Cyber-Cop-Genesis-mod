"""Private: profile_21.py ROM gx.so GS1.ram mission5f.ram > timings.csv"""
from pathlib import Path
import csv,sys,struct
from profile_19 import row

if __name__=='__main__':
    out=csv.writer(sys.stdout)
    out.writerow('scene range clocks walls sprite_entries edge_pairs hash'.split())
    mission=bytearray(Path(sys.argv[4]).read_bytes())
    for p,v in ((0x2622,0x680),(0x2626,0x2680),(0x441a,0x680),(0x441e,0x2680),
                (0x260c,256),(0x443a,256)):
        struct.pack_into('>H',mission,p,v)
    for name,buf in [('combat',Path(sys.argv[3]).read_bytes()),('hall',bytes(mission))]:
        for m,pitch in ((2,0 if name=='hall' else -1),(3,24),(3,-36)):
            for reach in (16,20,24,28,32):
                out.writerow(row(name+str(pitch),reach,buf,reach=reach,m=m,pitch=pitch))

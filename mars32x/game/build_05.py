"""Owner build of MD 39t05 and the 32X 05 game."""
import argparse
from pathlib import Path
from struct import pack_into
from build_game import HERE, MD04, build, digest, pair, require
from effects05 import BANK_SHA, with_sound

GEN='Cyber-Cop_v39_test05.bin'
MARS='Cyber-Cop_39t05_32X_05.32x'
BASE=0x3ee400
def common(rom,mars=False):
    a=bytearray(rom)
    code=pair.assemble((HERE/'fix05.s').read_text(encoding='ascii'))
    require(len(code)<=0x600 and a[BASE:BASE+len(code)]==bytes.fromhex('511e')*(len(code)//2),'No room for 05')
    a[BASE:BASE+len(code)]=code
    for at,expected,offset in [(0xb14c,'d7680008d968000c',0x40),(0x3dcd40,'4279ffff23b2',0x300),(0xc972,'78084ebae388',0x180)]:
        expected=bytes.fromhex(expected)
        require(a[at:at+len(expected)]==expected,'Unexpected code at '+hex(at))
        a[at:at+6]=pair.jmp(BASE+offset)
    require(a[0x1f98ce:0x1f98d3]==b'39t04','Version label')
    a[0x1f98ce:0x1f98d3]=b'39t05'
    for k in (0x120,0x150):
        a[k:k+48]=(b'Cyber-Cop 39t05 32X 05' if mars else b'Cyber-Cop_39t05').ljust(48)
    pack_into('>H',a,398,pair.checksum(a))
    return bytes(a)

def make(md,old,port,bank,out):
    require(digest(md)==MD04,'Expected MD 39t04')
    require(digest(bank)==BANK_SHA,'Build the private FX bank with effects05.py')
    target=build(md,old,port,out,True,True)
    result={GEN:common(md),MARS:with_sound(common(target,True),bank)}
    for name,data in result.items():
        require(len(data)==len(md) and data[0x200000:0x220000]==md[0x200000:0x220000],'SRAM')
        print(name,data[398:400].hex().upper(),digest(data))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('md04','md03','port02','bank','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    require(not any((a.out/name).exists() for name in (GEN,MARS)),'Use a new output directory')
    for name,data in make(a.md04.read_bytes(),a.md03.read_bytes(),a.port02.read_bytes(),a.bank.read_bytes(),a.out.resolve()).items():
        with (a.out/name).open('xb') as f:f.write(data)

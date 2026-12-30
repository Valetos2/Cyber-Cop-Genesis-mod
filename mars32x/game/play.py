"""Measure completed game frames including game logic, HUD and DMA."""
from verify import *
import csv
def fixture(rom,floor=5,x=7384,z=9988,yaw=246,radius=32,pitch=-1):
    r=bytearray(rom)
    addr=0x3fba00
    init=f"""
    cmpi.w #{floor},0xffff2606
    beq.w resume
    move.w #{floor},0xffff2606
    jsr 0x4832
resume:
    st 0xffff0106
"""
    for k,v in [(0x441a,x),(0x441e,z),(0x443a,yaw),(0xf0c,radius*256),
        (0xf12,radius*256),(0xf00,2),(0x1a8,pitch),(0x1aa,pitch),(0x1c0,pitch+70)]:
        init+=f"    move.w #{v},0xffff{k:04x}\n"
    init+="""
    clr.b 0xffff0f16
    clr.b 0xffff0108
    clr.b 0xffff0f18
    jsr 0x3b46
    tst.b 0xffff270a
    jmp 0x2110
"""
    code=pair.assemble(init)
    assert r[0x2106:0x2110].hex()=='4eba1a3e4a39ffff270a'
    assert r[addr:addr+len(code)]==bytes.fromhex('511f')*(len(code)//2)
    r[0x2106:0x210c]=pair.jmp(addr)
    r[addr:addr+len(code)]=code
    struct.pack_into('>H',r,398,pair.checksum(r))
    return r
def play(exe,out,rom,script,camp=0,region='US',drc='disabled'):
    out.mkdir(exist_ok=True,parents=True)
    (out/'play.32x').write_bytes(rom)
    (out/'input.txt').write_text(script)
    subprocess.run([exe,'play.32x',region,drc,str(camp),'play','input.txt'],cwd=out,check=True,timeout=140)
    with (out/'play.csv').open() as f:
        rows=[{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    return rows
def stats(rows):
    a=rows[0];b=rows[-1]
    return [b['frames']-a['frames'],b['video']-a['video'],b['floor'],b['x'],b['z'],b['yaw'],b['view']]

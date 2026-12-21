"""Re-render a private Genesis GST pose using the cartridge code. Replay
the resulting VDP transfers over the GST VRAM through GX, no image edits.
Usage: python pose_15.py ROM GST out.png [saved|pan|tilt] [pitch]
"""
from pathlib import Path
import tempfile
import struct
import sys
import numpy as np
from PIL import Image
from probe import Replay
from build_lab import assemble
source,save,out=sys.argv[1:4]
mode=sys.argv[4] if len(sys.argv)>4 else 'current'
b=Path(save).read_bytes()
ram=b[0x2478:0x12478]
vram=bytearray(b[0x12478:0x22478])
assert len(vram)==65536 and len(ram)==65536
regs=b[0xfa:0x112]
cram=np.frombuffer(b[0x112:0x192],'<u2').astype('>u2').tobytes()
vsram=np.frombuffer(b[0x192:0x1e2],'<u2').astype('>u2').tobytes()
assert regs[2:6]==bytes.fromhex('383c076e')
rom=bytearray(Path(source).read_bytes())
if mode!='saved':
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td,'pose.ram')
        tmp.write_bytes(ram)
        s=Replay(source,tmp)
    s.u.mem_write(0xffff0000,ram)
    s.write(0x2240,0)
    s.write(0x23b0,-1)
    if mode in ('pan','tilt'):s.write(0xf00,(s.rd(0xf00)&2)+int(mode=='tilt'))
    if len(sys.argv)>5:
        pitch=int(sys.argv[5])
        s.write(0x1a8,pitch)
        s.write(0x1c0,pitch+70)
    for pc in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):
        s.run(pc)
    bg=bytes(s.u.mem_read(0xffff2d40,512))
    world=bytes(s.u.mem_read(0xffff8934,12288))
    # Keep the actual diagnostic row from the capture (T measured on its host).
    if ram[0xf18]:
        world=bytearray(world)
        for k in range(0,12288,512):
            world[k:k+32]=vram[0xa200+k:0xa220+k]
    print('changes in pixels:',sum(int(a>>4!=d>>4)+int(a&15!=d&15) for a,d in zip(world,vram[0xa200:0xd200])))
    vram[0xa200:0xd200]=world
    vram[0xa000:0xa200]=bg
    vram[0xda00:0xdc00]=bg

# This short-lived boot stub sends only VDP state, using the same display
# mode and palettes as the capture; it is never shipped.
code=' move.w #0x2700,sr\n lea 0xc00000,a6\n'
for i,v in enumerate(regs[:19]):
    if i==1:v=4
    code+=f' move.w #{0x8000+(i<<8)+v},4(a6)\n'
for i,(cmd,at,data) in enumerate([(0x40000000,0x380000,vram),(0xc0000000,0x390000,cram),(0x40000010,0x390080,vsram)]):
    rom[at:at+len(data)]=data
    code+=f"""
 move.l #{cmd},4(a6)
 lea {at},a0
 move.w #{len(data)//2-1},d0
1: move.w (a0)+,(a6)
 dbra d0,1b
"""
code+=' move.w #0x8144,4(a6)\n1: bra.s 1b\n'
raw,_=assemble(0x300000,code)
rom[0x300000:0x300000+len(raw)]=raw
struct.pack_into('>I',rom,4,0x300000)
import ctypes as c
def video(ptr,w,h,stride):
    global frame
    if ptr and w==320 and h==224:
        frame=np.frombuffer(c.string_at(ptr,h*stride),np.uint16).reshape(h,-1)[:,:w].astype(np.uint32)
core=c.CDLL(str(next(Path.home().glob('.local/lib/python*/site-packages/stable_retro/cores/genesis_plus_gx_libretro.so'))))
bench=Path(__file__).with_name('bench.py').read_text()
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp,'scene.bin')
    path.write_bytes(rom)
    sys.argv[1]=str(path)
    exec(bench[bench.index("V,I,B,L,H,P ="):bench.index('def cycle():')].replace('lambda *a: None','video').replace('rom,len(rom)','bytes(rom),len(rom)'))
frames(48)
rgb=np.stack([(frame>>i&31)*255//31 for i in (11,6,0)],axis=-1).astype('uint8')
Image.fromarray(rgb).save(out)
core.retro_unload_game()
core.retro_deinit()

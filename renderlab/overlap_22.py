"""Count nonzero pixels by isolating each GS1 robot. 21.bin 22.bin GS1.ram."""
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A3,UC_M68K_REG_D4,UC_M68K_REG_D5
from probe import Replay
from test_14 import draw
from check_seams import pixels
from build_22 import Update
from pathlib import Path
import sys
import numpy as np
rom=sys.argv[1]
patch=Update(Path(rom).read_bytes());patch.install()
def isolated(cart):
 s=Replay(cart,sys.argv[3])
 images=[];meta=[];buf=[];skip=[];pending=[]
 def cb(u,pc,size,user):
  if pc==0xe81c:
   buf.append(bytes(u.mem_read(0xffff8934,12288)))
   u.mem_write(0xffff8934,bytes(12288))
   meta.append([s.rd(x) for x in (0x40ae,0x40b0,0x40b6,0x40b8)])
   skip.append([])
  elif pc==0xe996 and buf:
   images.append(pixels(bytes(u.mem_read(0xffff8934,12288))))
   u.mem_write(0xffff8934,buf.pop())
  elif pc==patch.symbols['covered_test22']:
   off=u.reg_read(UC_M68K_REG_A3)-0xffff8934
   x0=8*(off//512)+off%4*2
   pending.append(x0)
  elif pc==patch.symbols['draw22']:pending.clear()
  elif pending and pc==patch.symbols['next22']:skip[-1].append(pending.pop())
 for pc in (0xe81c,0xe996,*[patch.symbols[k] for k in ('covered_test22','draw22','next22')]):
  s.u.hook_add(UC_HOOK_CODE,cb,begin=pc,end=pc)
 draw(s,2,0x2c93,0xec6,1008,-1,24)
 return np.asarray(images),meta,skip
a,meta,_=isolated(sys.argv[1])
b,other,skip=isolated(sys.argv[2])
assert other==meta and len(meta)==5
print('slots',meta,'skips',skip)
for k,(x,y) in enumerate(zip(a,b)):
 c=x.copy()
 for i in skip[k]:c[:,i:i+2]=0
 assert np.array_equal(c,y)
 assert not np.any((x!=y)&~np.any(a[k+1:],axis=0))
 print(k,x.astype(bool).sum(),y.astype(bool).sum(),(x!=y).sum(),((x>0)&~np.any(a[k+1:],axis=0)).sum())
assert not np.any((a[:3]!=b[:3]) & (a[4]==0))
assert (a!=b).sum()==695 and sum(map(len,skip))==21

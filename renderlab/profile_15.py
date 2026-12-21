"""GX 1.0.2. python profile_15.py ROM GX-core.so private-64K.ram
CPU replay of the current view, without game ticks, HUD or VDP transfers.
"""
from pathlib import Path
src=Path(__file__).with_name('time_08.py').read_text().split('r.run=run')[0].replace('            step(*clock+1);','''            if(a==0xcf02)v[4]++;
            if(a==0xe4d0)v[5]++;
            if(a==0xe754)v[6]++;
            if(a==0x1ac11c)v[7]++;
            if(a==0xd18c)v[8]++;
            U before=*clock;
            step(*clock+1);
            if (a<0x400000)v[16+(a>>8)]+=*clock-before;''')
exec(src)
from collections import Counter
import struct
def count():
 arr=np.frombuffer(c.string_at(base,65536),'>u2').byteswap().tobytes()
 def rd(a,n=2):return int.from_bytes(arr[a:a+n],'big')
 k=[rd(x,4)&65535 for x in range(0x4fd8,rd(0x4fd4,4)&65535,4)]
 return Counter(rd(x+2) for x in k),Counter(hex(rd(x+4,4)) for x in k),arr
def measure(yaw=None,reach=None,m=None,pitch=None,x=None,z=None,styles=None,verbose=False):
 global v
 v=(I*16400)()
 r.u.mem_write(0xffff0000,r.ram)
 for key,value in ((0x260c,yaw),(0xf00,m),(0xf0c,None if reach==None else reach<<8),(0x1a8,pitch),(0x1c0,None if pitch==None else pitch+70),(0x2622,x),(0x2626,z),(0x2240,0),(0x23b0,-1)):
  if value!=None:r.write(key,value)
 if styles!=None:
  r.write(0xf16,255*(styles&1),1)
  r.write(0x108,255*(styles>>1),1)
 t=[0]
 for entry in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):
  run(entry)
  t.append(tick.value//7)
  if entry==0x3b7c:near=count()[0]
 k,labels,arr=count()
 if verbose:
  print('kinds',k,labels)
  print('time by addr',[(hex(k<<8),t//7) for t,k in sorted([(t,k) for k,t in enumerate(v[16:])],reverse=True)[:11]])
 print(yaw,reach,m,pitch,styles,'calls',v[4:9],'list',sum(k.values()),'walls',k[1],'visibility',t[2]-t[1],'draw',t[-1]-t[-2],'total',t[-1],flush=True)
 return arr
if __name__=="__main__":
 measure(verbose=True)
 for yaw in range(0,1024,128):measure(yaw)
 for reach in (16,20,24,28,32):measure(reach=reach)
 for st in range(1,4):measure(styles=st)

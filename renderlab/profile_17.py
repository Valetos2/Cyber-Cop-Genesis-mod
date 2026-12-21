"""GX cold and warm row timings. Same private inputs as profile_15.py.
python profile_17.py ROM core.so view0.ram [view1.ram ...] """
import sys
from pathlib import Path
import contextlib,io,hashlib
import profile_15 as gx
for f in sys.argv[3:]:
 ram=Path(f).read_bytes()
 for reach in (16,20,24,28,32):
  assert not any(ram[0xe80:0xe84]), 'use a 38t16 pose for both runs'
  gx.r.ram=ram
  with contextlib.redirect_stdout(io.StringIO()):data=gx.measure(reach=reach)
  v1=gx.tick.value//7
  gx.r.ram=ram[:0xe00]+data[0xe00:0xe88]+ram[0xe88:]
  with contextlib.redirect_stdout(io.StringIO()):data2=gx.measure(reach=reach)
  assert data2[0x8934:0xb934]==data[0x8934:0xb934]
  print(f,reach,gx.v[4],data[0xe84],v1,gx.tick.value//7,hashlib.sha256(data[0x8934:0xb934]).hexdigest()[:16])

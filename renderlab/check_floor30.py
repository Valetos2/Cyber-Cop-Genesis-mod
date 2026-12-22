"""check_floor30.py 38t29.bin 38t30.bin. Same private inputs as build_30.py."""
import sys
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'v38'
sys.path.insert(0,str(src))
# Use real floor/subroutine bodies from both supplied builds.
h=(src/'test_storage.py').read_text().split('def original(camp):')[0]
exec(h.replace("ROM = build(OLD)","ROM = Path(sys.argv[2]).read_bytes()"))
code=(src/'test_respawn.py').read_text()
exec(code[code.index('from respawn import WORLD'):code.index('def timing(')].replace(
    'assert actors(v)==actors(new_floor(c,f))',
    'assert actors(v)==expected and actors(resume(c,save(v),f))==expected'))
exec(code[code.index('def crowded('):code.index('def beam_and_reuse')])
for c in (0,1):
    compare(c)
    crowded(c)
    u=new_floor(c,0)
    first=actors(u)
    w(u,row(0),1)
    w(u,VIEW,0x2106,4)
    run(u,0x3302)
    assert rd(u,row(0))==65535
    kill(u,0,False)
    travel(u,1)
    travel(u,0)
    assert len(actors(u))==len(first)-1
    print('Kill after expiry before exit OK',c)
u=new_floor(0,1)
a=kill(u,0)
u.reg_write(UC_M68K_REG_D4,0)
run(u,0x4144)
assert u.reg_read(UC_M68K_REG_A0)==a
travel(u,0)
travel(u,1)
assert len(actors(u))==3
print('Dynamic allocation and dead actor slot reuse OK')

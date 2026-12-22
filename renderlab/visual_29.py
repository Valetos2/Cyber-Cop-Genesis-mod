"""Source-only changes for the next update. No ROM writer or version bump."""
import hashlib
import struct
from build_lab import assemble
from build_10 import END, fill

BASE = 'cae112279e8ceeb98fc49423d9efd0ece2eb0d95dee3e844f80c77f4832c299c'
START = 0x3db77a  # first free byte after feet28, including robot28
REGULAR = 0x3bbfe2
BRANCH = 0x3db6a8
GROUND = 0x3db6c6
DONE = 0x3db76e

def edits(src):
    """Return sparse address/data pairs for testing or the next patch builder."""
    if hashlib.sha256(src).hexdigest() != BASE:
        raise ValueError('Expected unmodified 38t28 without the optional logo')
    assert src[START:END] == fill(START, END)
    # The normal floor readouts share an F. Keep the separately drawn
    # highlighted target, the segments of 6, and the empty cell intact.
    changes = {}
    for x, y, old, new in [(4,8,5,2), (5,8,6,5), (3,11,2,6),
                            (1,12,6,2), (2,12,5,2)]:
        p = REGULAR + 4*y + x//2
        s = 4 if x%2 == 0 else 0
        assert (src[p] >> s) & 15 == old
        changes[p] = changes.get(p, src[p]) ^ ((new ^ old) << s)
    fields = {p: bytes([v]) for p, v in changes.items()}

    # Redirect only the rejected-type branch of feet28. Reuse its
    # depth, support and H/Z^2 tests, without the hologram adjustment.
    assert struct.unpack_from('>Hh', src, BRANCH) == (0x6600, DONE-(BRANCH+2))
    # Purely PC-relative. Assemble at zero to avoid linker padding at START % 4 == 2.
    code, _ = assemble(0, f"""
other29:
 cmpi.w #0x801c,2(a0)
 beq.w other29-{START-GROUND}
 bra.s other29-{START-DONE}
""")
    fields[BRANCH+2] = struct.pack('>h', START-(BRANCH+2))
    fields[START] = code
    return fields

def install(patch):
    """Apply first in a future incremental patch (renderlab.Patch interface)."""
    assert patch.pc == START
    for p, data in edits(patch.src).items():
        if p == START:
            patch.symbols['other29'] = patch.add(data)
        else:
            assert patch.r[p:p+len(data)] == patch.src[p:p+len(data)]
            patch.r[p:p+len(data)] = data


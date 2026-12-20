"""Extend steep locked shots only. Keep the original table for normal fire."""
import struct
from equipment import MOUSE


def install(r, labels):
    p = MOUSE['native_pitchlo'] - 12
    assert r[p:p+12] == bytes.fromhex('0c4000006c000006303c0000')
    assert r[MOUSE['shot_y_free']:MOUSE['shot_y_free']+4] == bytes.fromhex('0c40ff9c')
    # The extended table must meet the top of the stock table continuously.
    assert r[0x11456] == 40
    assert struct.unpack_from('>2H', r, 0x18da00+2*(100-9)) == (42,40)
    struct.pack_into('>HIH', r, p, 0x4ef9, labels['locked_pitch'], 0x4e71)


ASM = f"""
locked_pitch:
    tst.w d0
    bpl.s pitch_stock
    tst.b 0xffff2714
    beq.s pitch_clamp
    cmpi.w #-8,d0
    bge.s pitch_clamp
    jmp {MOUSE['shot_y_free']}
pitch_clamp:
    moveq #0,d0
pitch_stock:
    jmp {MOUSE['native_pitchlo']}
"""

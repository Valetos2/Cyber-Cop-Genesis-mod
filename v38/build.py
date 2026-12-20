"""Apply the storage patch directly to the verified v37 release (private input)."""
from pathlib import Path
import hashlib
import json
import struct
import sys
import respawn
import psi
import robot_shading

ROOT = Path(__file__).resolve().parents[1]
V37 = '678c7b9f619fc4e345876362be1a24da57c1b6887234e90761124b322d78b311'
BASE = 0x1f4000  # between v37 code and the hardware-tested Z80 bootstrap
EXTRA = 0xffff1000  # 16 x (48 new records x 3 bytes)
SIZE = 16 * 144
SIDE = 0x200805
DATA = SIDE + 142  # skip sound and fuse sidecar
TOTAL = SIZE + respawn.EXT + 1  # PSI appended separately; slots in RAM must stay intact
NEW_LEN = 0x3da + TOTAL
assert DATA + 2 * (TOTAL - 1) < 0x202000
S = json.loads((ROOT/'v36/symbols.json').read_text())
V = json.loads((ROOT/'v34/symbols.json').read_text())


def build(rom):
    if hashlib.sha256(rom).hexdigest() != V37:
        raise ValueError('Expected unheadered Cyber-Cop v37')
    r = bytearray(rom)
    # $9328 returns min(count, 1); decoder $11DA expects byte 9 bit 2.
    assert r[0x9248:0x924c] == bytes.fromhex('02400002')
    r[0x9248:0x924c] = bytes.fromhex('e5484e71')  # lsl.w #2,d0; nop
    code = bytearray()
    labels = {}
    refs = []

    def emit(s):
        code.extend(bytes.fromhex(s))

    def label(name):
        assert name not in labels
        labels[name] = BASE + len(code)

    def addr(op, a):
        emit(op)
        code.extend(struct.pack('>I', a))

    def br(op, name):
        emit(op)
        refs.append((len(code), name))
        emit('0000')

    def hook(p, name):
        label(name)
        r[p:p+6] = struct.pack('>HI', 0x4ef9, labels[name])

    def tail(reg, floor):
        # d7.w = 144 * floor, lea EXTRA,An; adda.w d7,An
        addr('3e39', floor)
        emit('cefc0090')
        addr(('41f9','43f9')[reg], EXTRA)
        emit(('d0c7','d2c7')[reg])

    label('zero_extra')
    addr('41f9', EXTRA)
    emit(f'3e3c{(SIZE+respawn.ROWS)//4-1:04x} 4298 51cf fffc')
    # Empty device slots and the adjacent no-blast sentinel are all $FFFF.
    emit(f'3e3c{respawn.POOL:04x} 30fcffff 51cffffa 4e75')
    hook(0x2944, 'new_game')
    emit('33fc0020 ffff2a34')  # new game or password, before X21 restore
    emit('2f07')
    addr('4eb9', labels['zero_extra'])
    emit('2e1f')
    addr('4ef9', S['items36'])  # native 16-slot initial rows

    # Replay native placement twice. Its map base and row pointers survive
    # the first pass. Do not mix the arrival index with the departure index.
    hook(0x4a40, 'place')
    addr('3e39', 0xffff2606)
    addr('4eb9', 0x4a46)
    tail(0, 0xffff2606)
    emit('702f')
    addr('4ef9', 0x4a64)

    hook(0x4a96, 'clear_row')
    tail(0, 0xffff2608)
    emit('7e23 4298 51cf fffc')
    addr('4ef9', V['floor21_clear'])
    r[0x4aa1] = 63  # native remaining counter (subq/bmi)
    hook(0x4ab0, 'store')
    emit('0c44 002f')  # at item 17 switch the destination before writing
    br('6600', 'write_item')
    tail(1, 0xffff2608)
    label('write_item')
    addr('4ef9', S['persist_broken36f'])

    # Both native drop paths call this before any inventory removal.
    # Inspect the live map, not the last checkpoint. The same 6-bit test
    # as $4aa6 counts broken items and treats duplicates as distinct.
    hook(0x96ba, 'capacity')
    emit('48e7 6040')  # d1/d2/a1
    addr('43f9', 0xffff305a)
    emit('323c 03e7 743f')  # 1000 groups of four, 64 free slots
    label('count')
    # Every pickup has bit 5 set. Skip groups without one in a single
    # aligned read; no counter to go stale after a pickup or explosion.
    emit('2019 0280 20202020')
    br('6700', 'next')
    for offset in range(-4, 0):
        emit(f'1029 {offset & 65535:04x} 0200 003f 0c00 0025')
        br('6500', f'skip{offset}')
        emit('5342')
        br('6b00', 'full')
        label(f'skip{offset}')
    label('next')
    br('51c9', 'count')
    emit('4cdf 0206')
    addr('2479', 0xffff2442)
    addr('4ef9', 0x96c0)
    label('full')
    emit('4cdf 0206 70ff 4e75')

    # X21 logical length excludes the independently protected sidecar.
    # An old reader must reject the longer checkpoint instead of silently
    # discarding the last 48 items. Keep legacy length and sum paths intact.
    for p in (S['sram36_f849c'] + 15, S['sram36_f849c_original'] + 3):
        assert r[p] == 3
        r[p] = NEW_LEN >> 8
    for p in (S['sram36_f84a4'] + 15, S['sram36_f84a4_original'] + 3):
        assert r[p] == 0xda
        r[p] = NEW_LEN & 255

    hook(0xf848c, 'save_tail')
    # a2 = SIDE at the end of the X21 copy. Finish the data and sum
    # before the existing code publishes the X21 signature.
    addr('41f9', EXTRA)
    emit(f'45ea008e 3e3c{TOTAL-2:04x} 7000')
    label('save_loop')
    emit('1018 1480 544a e35a d440')  # rol.w #1,d2; add.w d0,d2
    br('51cf', 'save_loop')
    emit('1039 ffff2a35 1480 544a e35a d440 3002 e048')
    addr('4ef9', S['sram36_f8490'])

    hook(0xf8546, 'length')
    emit(f'0c40 {NEW_LEN:04x}')
    br('6700', 'extended_length')
    emit('0c40 0f7c')  # tests 03..08
    br('6700', 'extended_length')
    emit('0c40 0f7a')  # test02: no permanent breach yet
    br('6700', 'extended_length')
    emit('0c40 0cda')
    br('6600', 'old_length')
    label('extended_length')
    emit('303c 03da')
    label('old_length')
    emit('0c40 03da')
    br('6700', 'current_base')
    addr('4ef9', V['load26_old_length'])
    label('current_base')
    addr('4ef9', 0xf854e)

    hook(0xf85a0, 'verify_tail')
    # a0 after an older, short X21 may be before SIDE; consult the
    # declared length via the actual bank, not a trailing sentinel.
    addr('4eb9', S['sram_audio_addr33'])
    # test02 and test03 share the length high byte. D7 must cover
    # precisely the verified bytes, never unused trailing SRAM.
    def extra_length(done):
        emit(f'3e3c{TOTAL-1:04x} 0c2b {NEW_LEN>>8:04x} f844')
        br('6600', done+'_older')
        emit(f'0c2b {NEW_LEN&255:04x} f846')
        br('6700', done)
        emit('5347 0c2b 007c f846')
        br('6700', done)
        emit('5547')  # test02: three fewer bytes
        br('6000', done)
        label(done+'_older')

    extra_length('sum_extra')
    emit('3e3c08ff 0c2b 000c f844')  # $200049 - $200805
    br('6600', 'compare')
    label('sum_extra')
    emit('41eb008e 7000')
    label('verify_loop')
    emit('1010 5448 e35a d440')
    br('51cf', 'verify_loop')
    label('compare')
    addr('4ef9', S['sram36_f85a0'])

    # Restore after X21 validation, before the stock map builder.
    hook(0xf8630, 'restore_tail')
    addr('4eb9', S['sram_audio_addr33'])
    addr('33fcffff', respawn.BREACH)
    emit('33fc0020 ffff2a34')
    extra_length('copy')
    addr('4eb9', labels['zero_extra'])
    emit('3e3c08ff 0c2b 000c f844')
    br('6700', 'copy')
    addr('4ef9', S['pickup_restore36'])  # pre-v37 pickup migration
    label('copy')
    emit('41eb008e')
    addr('43f9', EXTRA)
    emit(f'0c47 {TOTAL-1:04x}')
    br('6600', 'copy_loop')
    # a3 = selected bank sidecar. Ignore an out-of-range value.
    emit('7000 102b 17d2 0c40 0020')
    br('6200', 'skip_psi')
    emit('33c0 ffff2a34')
    label('skip_psi')
    emit('5347')
    label('copy_loop')
    emit('12d0 5448')
    br('51cf', 'copy_loop')
    addr('4ef9', S['pickup_restore_done36'])

    for off, name in refs:
        struct.pack_into('>h', code, off, labels[name] - BASE - off)
    assert BASE + len(code) < respawn.START and set(rom[BASE:BASE+len(code)]) == {255}
    r[BASE:BASE+len(code)] = code
    respawn.install(rom, r, S, labels)
    psi.install(r)
    robot_shading.install(r)
    # Amiga Mission EA50: type 1D skips the type 1A distance/RNG gate.
    # Keep the existing stun check, heading, melee reach and attack cadence.
    gate, aim = S['robot36_c8ac'], S['robot36_c8be']
    assert r[gate:aim] == bytes.fromhex('4eb900005054 02400007 6700000c 0c680c000000 6e000056')
    assert r[aim:aim+6] == bytes.fromhex('4eb90000bc16')
    struct.pack_into('>Hh', r, gate, 0x6000, aim-gate-2)
    # The stock Amiga and ST campaigns use the same ambient schedule
    # already reconstructed for Mission. Keep the two ROM tables independent.
    bot, mixed, none, slime = 0xa3ea, S['ambient_both36'], 0xb426, 0xa496
    ambient = [bot]*4 + [mixed]*2 + [none] + [mixed]*5 + [slime]*4
    assert list(struct.unpack_from('>16I', r, S['mission_ambient'])) == ambient
    assert list(struct.unpack_from('>16I', r, 0x10b4c)) == [bot]*6 + [none] + [bot]*9
    struct.pack_into('>16I', r, 0x10b4c, *ambient)
    struct.pack_into('>H', r, 0x18e, sum(x[0] for x in struct.iter_unpack('>H',r[0x200:])) & 65535)
    return bytes(r)


if __name__ == '__main__':
    out = build(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(out)
    print(hashlib.sha256(out).hexdigest())

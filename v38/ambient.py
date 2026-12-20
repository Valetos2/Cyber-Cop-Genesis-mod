"""38t12. Adapt the two small contact attacks; leave global damage alone."""
import struct


def install(r, labels):
    def edit(p, old, new):
        old = bytes.fromhex(old)
        assert r[p:p+len(old)] == old and len(new) == len(old), hex(p)
        r[p:p+len(old)] = new

    def call(name):
        return struct.pack('>HI', 0x4eb9, labels[name])

    nop = bytes.fromhex('4e71')
    # Slime: fixed initial angle, then keep the native random rebound
    # at A66E instead of freeing the actor on contact.
    edit(0xa520, '3179 ffff260c 0028', bytes.fromhex('317c 0200 0028') + nop)
    edit(0xa626, '217c 0000a62e 003a', call('slime_land') + nop)
    edit(0xa62e, '4eba 14cc 4a79 ffff29ba', call('slime_tick') + nop*2)
    edit(0xa664, '7802 4eba 0696 4efa c26c', call('slime_touch') + nop*2)
    # Floor bot: one shared attack timer; return the consumed actor's
    # place in the spawn count, do not charge a second place.
    edit(0xbc84, '43fa 001c 4eba aada 5279 ffff2730',
         call('bot_attach') + bytes.fromhex('5379 ffff2730') + nop)
    edit(0xbcd0, '7802', bytes.fromhex('7805'))


ASM = """
/* +32 is falling speed until landing, then unused until death
   (A6AA clears it). One bite per 15-tick rebound, even if pinned. */
slime_land:
    clr.w 0x32(a0)
    move.l #0xa62e,0x3a(a0)
    rts
slime_tick:
    tst.w 0x32(a0)
    beq.s slime_anim
    subq.w #1,0x32(a0)
slime_anim:
    jsr 0xbafc
    tst.w 0xffff29ba
    rts
slime_touch:
    tst.w 0x32(a0)
    bne.s slime_wait
    move.w #15,0x32(a0)
    moveq #5,d4
    jmp 0xacfe
slime_wait:
    rts

/* The two native callbacks share $2220. Refresh rather than
   accumulating multiple copies consuming the same countdown. */
bot_attach:
    lea 0xbca2,a1
    jsr 0x6782
    lea 0xbcd8,a1
    jsr 0x6782
    lea 0xbca2,a1
    jmp 0x6764
"""

! G corridor lab. Only the standard bootstrap comes from the owner's 02.
! Both SH-2s start in big-endian SDRAM. Keep off the cartridge after boot.
.section .vectors,"ax"
.macro vec start,stack,restart
.rept 2
.long \start,\stack
.endr
.rept 66
.long hang
.endr
.long vsync_irq,\restart
.endm
vec master,0x06040000,master_reset
vec slave,0x0603f000,slave_reset
master:
 bra master_start
 nop
slave:
 bra slave_start
 nop
master_reset:
 mov.l comm,r1
 mov.l master_request,r2
 mov.l r2,@r1
master_start:
 mov.l stack_m,r15
 mov.l comm,r1
 mov.l master_id,r2
 bsr handshake
 nop
 mov.l main_m,r0
 jmp @r0
 nop
slave_reset:
 mov.l comm,r1
 mov.l slave_request,r2
 mov.l r2,@(4,r1)
slave_start:
 mov.l stack_s,r15
 mov.l comm,r1
 mov.l slave_id,r2
 bsr handshake
 add #4,r1
 mov.l main_s,r0
 jmp @r0
 nop
handshake:
 mov.l irq_clear,r3
 mov #0,r0
 mov.w r0,@r3
 mov.w r0,@r3
wait_md:
 mov.l @r1,r0
 tst r0,r0
 bf wait_md
 mov.l r2,@r1
 mov #48,r0
 ldc r0,sr
 rts
 nop
vsync_irq:
 mov.l r0,@-r15
 mov.l r1,@-r15
 mov.l vint_clear,r1
 mov #0,r0
 mov.w r0,@r1
 mov.l comm,r1
 mov.w @(2,r1),r0
 add #1,r0
 mov.w r0,@(2,r1)
 mov.l @r15+,r1
 mov.l @r15+,r0
 rte
 nop
hang:
 bra hang
 nop
.balign 4
comm: .long 0x20004020
irq_clear: .long 0x20004014
vint_clear: .long 0x20004016
master_id: .long 0x4d333258
slave_id: .long 0x53333258
master_request: .long 0x4d5f4f4b
slave_request: .long 0x535f4f4b
stack_m: .long 0x06040000
stack_s: .long 0x0603f000
main_m: .long _main_m
main_s: .long _main_s

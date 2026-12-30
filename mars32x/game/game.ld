OUTPUT_FORMAT("elf32-sh")
SECTIONS {
 . = 0x06000000;
 .text : { KEEP(*(.entry)) *(.text*) }
 .rodata ALIGN(16) : { *(.rodata*) }
 .data ALIGN(16) : { *(.data*) }
 ASSERT(. <= 0x06008000, "code overlaps 02 meter and queue")
 . = 0x06010000;
 .bss (NOLOAD) : { *(.bss*) *(COMMON) . = ALIGN(16); }
 ASSERT(. < 0x06038000, "SDRAM overflow into stack")
 /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}

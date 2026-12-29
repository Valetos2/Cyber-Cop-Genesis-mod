OUTPUT_FORMAT("elf32-sh")
SECTIONS {
 . = 0x06000000;
 .text : { KEEP(*(.vectors)) *(.text*) }
 .rodata ALIGN(16) : { *(.rodata*) }
 .data ALIGN(16) : { *(.data*) }
 .bss ALIGN(16) (NOLOAD) : { *(.bss*) *(COMMON) . = ALIGN(16); }
 _end = .;
 ASSERT(_end <= 0x06038000, "SDRAM overflow into exchange/stack")
 /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}

ENTRY(start)
SECTIONS {
    .text 0 : { KEEP(*(.vectors)) *(.text*) }
    .rodata 0x6f0000 : { *(.rodata*) }
    .data 0x100100 : { *(.data*) }
    .bss 0x100100 (NOLOAD) : { *(.bss*) *(COMMON) }
    ASSERT(SIZEOF(.text) <= 131072, "boot ROM too large")
    ASSERT(SIZEOF(.rodata) <= 65536, "rodata bank too large")
    ASSERT(SIZEOF(.data) == 0, "initialize static data explicitly")
    ASSERT(. < 0x10c000, "reserve 16 KiB stack")
    /DISCARD/ : { *(.comment*) *(.eh_frame*) *(.note*) }
}

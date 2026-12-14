PHDRS
{
    text    PT_LOAD FLAGS(5);
    rodata  PT_LOAD FLAGS(4);
    data    PT_LOAD FLAGS(6);
    dynamic PT_DYNAMIC;
}

SECTIONS
{
    . = 0;
    .text : { KEEP(*(.text.header)) *(.text .text.*) } :text
    .plt  : { *(.plt .plt.*) } :text

    . = ALIGN(0x1000);
    .rodata    : { KEEP(*(.rodata.mod0)) *(.rodata .rodata.*) } :rodata
    .dynsym    : { *(.dynsym) } :rodata
    .dynstr    : { *(.dynstr) } :rodata
    .hash      : { *(.hash) } :rodata
    .gnu.hash  : { *(.gnu.hash) } :rodata
    .rela.dyn  : { *(.rela.dyn) } :rodata
    .rela.plt  : { *(.rela.plt) } :rodata

    . = ALIGN(0x1000);
    .data       : { *(.data .data.*) } :data
    .init_array : { KEEP(*(.init_array .init_array.*)) } :data
    .dynamic    : { *(.dynamic) } :data :dynamic
    .got        : { *(.got) } :data
    .got.plt    : { *(.got.plt) } :data
    . = ALIGN(8);
    __bss_start = .;
    .bss : { *(.bss .bss.*) *(COMMON) . = ALIGN(8); } :data
    __bss_end = .;

    /DISCARD/ : { *(.eh_frame*) *(.comment) *(.note*) *(.ARM.*) }
}

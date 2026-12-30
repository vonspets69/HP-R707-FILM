/* Unicorn-only address space. The film code and workspace are outside the
   camera application. No representation of physical free memory is implied. */
ENTRY(color_start)
PHDRS {
    film PT_LOAD FLAGS(5);
    scratch PT_LOAD FLAGS(6);
    camera PT_LOAD FLAGS(5);
}
SECTIONS {
    . = 0x07000000;
    .text : { *(.text*) *(.rodata*) } :film
    . = ALIGN(0x10000);
    .data : { *(.data*) } :scratch
    .bss (NOLOAD) : { *(.bss*) *(COMMON) } :scratch
    .camera 0x08000000 : { KEEP(*(.camera)) } :camera
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) }
}
hp_raw_mode = ADDR(.camera) + 0x202c1c - 0x2984;
hp_list = ADDR(.camera) + 0x285644 - 0x2984;

/* Unicorn-only address space. The film code and workspace are outside the
   camera application. No representation of physical free memory is implied. */
hp_entry = 0x0802692c;
ENTRY(hp_entry)
PHDRS {
    film PT_LOAD FLAGS(5);
    scratch PT_LOAD FLAGS(6);
    camera PT_LOAD FLAGS(5);
}
SECTIONS {
    . = 0x07000000;
    .text : { *(.text*) *(.rodata*) } :film
    . = ALIGN(4);
    .data : { *(.data*) } :scratch
    .bss (NOLOAD) : { *(.bss*) *(COMMON) } :scratch
    ASSERT(SIZEOF(.bss) == 0, "Lab image cannot depend on BSS")
    ASSERT(SIZEOF(.data) == 1, "Expected only the Color selection")
    .camera 0x08000000 : { KEEP(*(.camera)) } :camera
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) }
}
hp_raw_mode = ADDR(.camera) + 0x202c1c - 0x2984;
hp_list = ADDR(.camera) + 0x285644 - 0x2984;

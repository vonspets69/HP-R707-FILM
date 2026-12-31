/* Offline application layout. The four repeated UI bitmaps share their
   original equivalents. Retain the stock application size and entry. */
hp_entry = 0x0802692c;
ENTRY(hp_entry)
PHDRS { camera PT_LOAD FLAGS(7); }
SECTIONS {
    . = 0x08000000;
    .head : { KEEP(*(.head)) } :camera
    ASSERT(. == 0x0809c504, "Unexpected end of original bitmap group")
    .text : { *(.text*) *(.rodata*) } :camera
    .data : { *(.data*) } :camera
    .bss (NOLOAD) : { *(.bss*) *(COMMON) } :camera
    ASSERT(SIZEOF(.bss) == 0 && SIZEOF(.data) == 1, "Unexpected Film state")
    ASSERT(. <= 0x0809cd48, "Film does not fit the deduplicated group")
    .camera 0x0809cd48 : { KEEP(*(.camera)) } :camera
    ASSERT(. == 0x0834608c, "Application size changed")
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) }
}
hp_after_initial = ADDR(.head) + 0x259eb4 - 0x2984;
hp_no_selection = ADDR(.head) + 0x25b234 - 0x2984;
hp_raw_mode = ADDR(.head) + 0x202c1c - 0x2984;
hp_list = ADDR(.head) + 0x285644 - 0x2984;
hp_raw_flag = 0x0834d7c4;

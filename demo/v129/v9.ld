/* Every address below is in the HP application RAM image, not the updater. */
ENTRY(mk_tab)
hp_signal121 = 0x07ffd67c + 0x348400;
E = 0x07ffd67c;
movie_continue = E + 0x2924b0;
movie_drop = E + 0x1b96a8;
film_icons = 0x0804a964;
hp_alloc = E + 0x2ed90;
hp_row = E + 0x26004c;
hp_send = E + 0x228868;
hp_draw_menu = E + 0x263c68;
hp_tab_done = E + 0x261ed4;
hp_refresh_end = E + 0x263830;
hp_ok_done = E + 0x264944;
hp_back_tail = E + 0x26424c;
hp_next_tail = E + 0x264298;
hp_key_done = E + 0x2642d0;
hp_lookup = E + 0x282f64;
hp_hint_left = E + 0x264b6c;
hp_hint_tail = E + 0x264b4c;
hp_tab_post = E + 0x263b34;
hp_skip_a = E + 0x197564;
hp_keep_a = E + 0x19743c;
hp_skip_b = E + 0x1985f4;
hp_keep_b = E + 0x19852c;
hp_dark_done = E + 0x17fd40;
hp_status_done = E + 0x196f44;
hp_ticks = E + 0x2f44;
hp_next_mode = E + 0x1c4ad4;
hp_prev_mode = E + 0x1c4bd4;
hp_time = E + 0x2f1c;
hp_timer_tail = E + 0x1bf7d4;
hp_timer_busy = E + 0x1bf910;
hp_status = E + 0x2370f4;
hp_invalidate = E + 0x22d9e0;
hp_begin = E + 0x22927c;
hp_finish = E + 0x229354;
hp_horizontal = E + 0x229800;
hp_vertical = E + 0x22987c;
hp_label = E + 0x258608;
hp_style = E + 0x254fac;
hp_bg = E + 0x235b34;
hp_text = E + 0x3459c8;
hp_drop_label = E + 0x2550a0;
hp_post = E + 0x1c5edc;
hp_timer = E + 0x1bf7a4;
initial_back = E + 0x263990;
list_back = E + 0x285658;
save_back = E + 0x286138;
hp_focus141 = E + 0x1c5034;
curve_back141 = E + 0x9f06c;
matrix_back141 = E + 0x9ef9c;
hp_d144 = E + 0x2fb8f0;
hp_e144 = E + 0x1c5e00;
hp_lut_end = E + 0x20dad0;
hp_a145 = E + 0x201c40;
hp_b145 = E + 0x21eeac;
hp_c145 = E + 0x1cfcfc;
hp_d145 = E + 0x56138;
hp_a143 = E + 0x1980b4;
hp_b143 = E + 0x2cade0;
hp_c143 = E + 0x197fb0;
hp_present140 = E + 0x696c;
hp_key151 = E + 0x110ac;
hp_list151 = E + 0x1d24e8;
flash_next153 = E + 0x1c4ce4;
flash_resume153 = E + 0x2cc6d0;
SECTIONS {
 .speed (E + 0x14c + 0x495c0) : { *(.speed) *(.flight) *(.sq125) }
 .pre153 (E + 0x56b70) : { *(.pre153*) *(.review151) }
 .lv (E + 0x56c58) : { *(.lv) *(.review*) }
 .nav (E + 0x5ade0) : { *(.nav) *(.navdata) }
 .extra (E + 0x142918) : { *(.extra) *v9_roll.o(.rodata.str1.1) *(.usb151a) }
 .menu (E + 0x142C18) : { *(.banner) *(.eye147) *v9_menu.o(.text* .rodata* .data* .bss*) *v9_roll.o(.rodata .fav) *v9_hooks.o(.text* .rodata* .data* .bss*) *(.usb151b) }
 .lcd (E + 0x25D374) : { *(.bank131) *v9_roll.o(.rodata.cst16) *v9_hooks.o(.sharp) *v9_lcd.o(.text* .rodata* .data* .bss*) *(.usb151data) }
 .roll (E + 0x28F7D4) : { *(.movie) *v9_roll.o(.text* .rodata* .data* .bss*) }
 /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment .note*) }
}
ASSERT(SIZEOF(.menu) <= 7312, "Menu too large")
ASSERT(SIZEOF(.lcd) <= 3696, "Display too large")
ASSERT(SIZEOF(.roll) <= 6736, "Roll too large")

exif_back = E + 0x4d7fc;
cursor_back = E + 0x263a6c;
remember_back = E + 0x264170;
hp_plan = E + 0x2d3e54;
caller = E + 0x2cb4ac;
tone_back = E + 0x9f108;
color_back = E + 0x9efe4;
original10 = E + 0x4d9c4;
test10 = E + 0x4d9d4;
two10 = E + 0x218ed8;
still_back = E + 0x219174;
name_back = E + 0x9f1a0;
grain_back = E + 0x4daf0;

small_back = E + 0x21ef64;
af_back = E + 0x2eabd0;
hp_fit = E + 0x2ef75c;

fast_back = E + 0x2eac28;

header_return = E + 0x264244;

rows_back = E + 0x26419c;

volume_back = E + 0x19818;

position_back = E + 0x262344;
header_select = E + 0x26422c;

hp_af_result = E + 0x2caf70;

hp_next_row = E + 0x262c3c;
hp_bitmap_body = E + 0x22e664;
hp_brackets = E + 0x15f3b8;
hp_small_brackets = E + 0x1612a8;

hp_quality125 = E + 0x2226a8;
stage125_8_back = E + 0x218010;
stage125_9_back = E + 0x218198;
stage125_10_back = E + 0x218414;
stage125_11_back = E + 0x2185e8;
stage125_12_back = E + 0x218684;
stage125_13_back = E + 0x9ef54;
stage125_14_back = E + 0x9f128;
stage125_15_back = E + 0x218e5c;
stage125_18_back = E + 0x219218;

pstart_back = E + 0x21ef58;
preview_original = E + 0x4da58;
tstart_back = E + 0x21ef74;
tend_back = E + 0x21efa4;

hp_window147 = E + 0x2dffd4;
hp_focus138 = E + 0x2edf98;

ccd_back0 = E + 0x2d8324;
ccd_back1 = E + 0x2d8540;
ccd_back2 = E + 0x2d85f0;
ccd_back3 = E + 0x2d8644;

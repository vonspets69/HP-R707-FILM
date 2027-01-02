/* ARMv4T. Original HP call frames are unwound by the original epilogues. */
.syntax unified
.arm
.text
.macro fn label
 .global \label
 .type \label,%function
\label:
.endm
/* Only Auto in HP Live View and Status mode descriptions.
 * Keep all five lookup arguments intact for ordinary Auto. */
fn movie_filter
 cmp r5,#46
 bne movie_continue
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq movie_drop
 b movie_continue
 .ltorg
fn mode_text
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq hp_lookup
 ldr r0,=analog_title
 bx lr
fn mk_tab
 mov r0,r4
 bl analog_build
 b hp_tab_done
fn refresh_tab
 mov r0,r4
 bl analog_refresh
 b hp_refresh_end
fn select_tab
 mov r0,r4
 mov r1,#0
 bl analog_action
 b hp_ok_done
fn tab_back
 cmp r0,#2
 beq 1f
 cmp r0,#1
 b hp_back_tail
1:
 mvn r1,#0
 b knob
fn tab_next
 cmp r0,#2
 beq 2f
 cmp r0,#1
 b hp_next_tail
2:
 mov r1,#1
knob:
 mov r0,r4
 bl analog_action
 b hp_key_done
fn tab_title
 cmp r0,#0x41
 ldreq r0,=analog_title
 bxeq lr
 b hp_lookup
fn tab_hint
 cmp r3,#2
 beq hp_hint_left
 ldr r0,[r1,#0x34]
 b hp_hint_tail
fn tab_command
 cmp sl,#2
 moveq r6,#0x65
 movne r6,#0x64
 b hp_tab_post
fn review_a
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 ldrne ip,=nav
 ldrbne ip,[ip,#9]
 cmpne ip,#1
 bne hp_skip_a
 ldr sl,[r4,#8]
 b hp_keep_a
fn review_b
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 ldrne ip,=nav
 ldrbne ip,[ip,#9]
 cmpne ip,#1
 bne hp_skip_b
 ldr sl,[r4,#12]
 b hp_keep_b
fn dark_entry
 str r5,[r4]
 bl analog_dark
 b hp_dark_done
fn status_timeout
 bl analog_timed
 b hp_status_done
/* HP timer lock is already owned. Do not displace any of its 8 slots. */
fn guard_timer
 ldr r0,[sl,#12]
 ldr r1,=0x4639524c
 cmp r0,r1
 bne 1f
 ldr r0,[r5,#0x9c]
 cmp r0,#0
 bne hp_timer_busy
 mov r0,#0
 ldr r1,[sl]
2:
 ldr r2,[r5,r0]
 cmp r2,r1
 beq hp_timer_busy
 add r0,r0,#16
 cmp r0,#128
 blo 2b
1:
 bl hp_time
 b hp_timer_tail
.ltorg

/* New UI 0..100 maps to recipe 0..2.0 in fifths. */
.section .speed,"ax"
.macro scale value,tmp
 ldr \tmp,=nav
 ldrb \tmp,[\tmp,#8]
 cmp \tmp,#0
 subne \tmp,\tmp,#1
 moveq \tmp,#5
 mul \value,\tmp,\value
 push {r2,r3}
 ldr \tmp,=0x33333334
 smull r2,r3,\tmp,\value
 add \value,r3,\value,lsr #31
 pop {r2,r3}
.endm
fn tone10
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq 2f
 ldr ip,=film
 ldrsb r1,[ip,#5]
 ldrsb r7,[ip,#4]
 sub r7,r7,r1
 mul r7,r8,r7
 add r1,r7,r1,lsl #12
 cmp r8,#2048
 rsbhs r7,r8,#4096
 movlo r7,r8
 mul r1,r7,r1
 scale r1,r7
 add r8,r8,r1,asr #16
 ldr r7,=roll
 ldrb r7,[r7]
 cmp r7,#5
 beq 3f
 sub r7,r4,r0
 cmp r7,#260
 mov r1,#0
 ldrsblo r1,[ip,#7]
 ldrsbhi r1,[ip,#8]
 /* Neon Night: pull red down in dark tones. */
 bhs 4f
 ldr r7,=nav
 ldrb r7,[r7,#6]
 cmp r7,#6
 bne 4f
 cmp r8,#2048
 rsblo r1,r1,#0
4:
 mul r1,r8,r1
 scale r1,r7
 add r8,r8,r1,asr #5
3:
 cmp r8,lr
 movhi r8,lr
2:
 strh r8,[r4,r6]
 b tone_back
fn color10
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq 1f
 ldr ip,=film
 ldrsb ip,[ip,#6]
 push {r1}
 ldr r1,=roll
 ldrb r1,[r1]
 cmp r1,#5
 moveq ip,#0
 mul ip,fp,ip
 scale ip,r1
 pop {r1}
 add fp,fp,ip,asr #4
1:
 sub r8,r8,fp
 b color_back
.ltorg
.text
fn route10
 bne two10
 ldr ip,=opt
 ldrb ip,[ip,#4]
 cmp ip,#0
 beq 1f
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq 1f
 ldr ip,=film
 ldrb ip,[ip,#9]
 cmp ip,#0
 ldreq ip,=film
 ldrheq ip,[ip,#10]
 cmp ip,#0
 bne test10
1:
 b original10
fn pixels10
 push {r0-r3,ip,lr}
 mov r0,#16
 mov r1,#0
 bl stamp125
 mov r0,r4
 bl spatial10
 mov r0,#17
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 ldr r2,[r5,#4]
 b still_back

fn volume_default
 mov r1,#1
 stm sp,{r1,r8,sb}
 b volume_back
/* Grain disabled: the radial gain is in [0,256], so skip both
 * random number generation and pixel saturation. */
fn radial10
 movhs r7,#0
 bhs 9f
 cmp r6,#0
 beq grain127
 b grain_back
9:
 lsr r0,r0,#1
 lsr r1,r1,#1
 rsb r2,r1,#0
1:
 rsb r9,r0,#0
 mul r10,r2,r2
 add r10,r10,r10,lsr #1
2:
 mla ip,r9,r9,r10
 lsr ip,ip,r5
 mul r11,ip,r6
 rsb r11,r11,#256
 .rept 2
 ldrb ip,[r3]
 mul ip,r11,ip
 lsr ip,ip,#8
 strb ip,[r3],r4
 .endr
 add r9,r9,#2
 cmp r9,r0
 blt 2b
 add r2,r2,#1
 cmp r2,r1
 blt 1b
 bx lr

fn histogram
 push {r0-r3,ip,lr}
 ldr r0,[sp,#0x30]
 ldr r1,[sp,#0x34]
 ldr r2,[sp,#0x38]
 bl sample_y
 pop {r0-r3,ip,lr}
 ldr r2,[r4,#4]
 b small_back
fn af_gate
 cmp r8,r0
 blo af_back
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 ldrne ip,=opt
 ldrbne ip,[ip,#2]
 cmp ip,#1
 beq 3f
 cmp ip,#4
 bne 1f
 sub ip,r8,r0
 cmp ip,r0,lsr #5
 b af_back
3:
 sub ip,r8,r0
 cmp ip,r0,lsr #6
 b af_back
1:
 cmp r8,r0
 b af_back

fn fast_af
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 ldrne ip,=opt
 ldrbne ip,[ip,#2]
 cmp ip,#2
 subeq r0,r3,r3,lsr #5
 /* Keep sampling after a local contrast dip for the latched eye.
    Nonzero CMP sets carry, so HP's MOVLO stop flag is not raised.
    HP still owns lens limits, sample count, aborts and peak fitting. */
 ldr ip,=goal147
 ldr ip,[ip]
 cmp ip,#0
 cmpeq r1,r0
 b fast_back
.ltorg

/* Same in-place order, 13 pixel margins and saturation as spatial10. */
.section .sharp,"ax"
fn clarity
 push {r4-r8,lr}
 ldr r1,=33709
 add r0,r0,r1
 ldr r2,=1926
 ldr r3,=31104
1:
 ldr r4,=2566
2:
 ldrb r5,[r0,#-12]
 ldrb r6,[r0,#12]
 ldrb r7,[r0,-r3]
 ldrb r8,[r0,r3]
 add r5,r5,r6
 add r7,r7,r8
 add r5,r5,r7
 ldrb r6,[r0]
 sub r5,r6,r5,lsr #2
 adds r6,r6,r5,asr #2
 movmi r6,#0
 cmp r6,#255
 movhi r6,#255
 strb r6,[r0],#1
 subs r4,r4,#1
 bne 2b
 add r0,r0,#26
 subs r2,r2,#1
 bne 1b
 pop {r4-r8,pc}
.ltorg

.section .extra,"ax"
 .section .nav,"ax"
fn initial_tab
 mov r2,sl
 cmp sl,#0
 bne initial_back
 ldr ip,=nav
 ldrb ip,[ip]
 cmp ip,#4
 bls 1f
 b initial_back
1:
 cmp ip,#1
 subhs r2,ip,#1
 b initial_back
fn remember_cursor
 push {r0-r3,ip,lr}
 mov r0,r4
 bl nav_save
 pop {r0-r3,ip,lr}
 mov r1,r5
 b remember_back
fn restore_cursor
 push {r0-r3,ip,lr}
 mov r0,r5
 mov r1,sl
 ldr r2,[fp,#-4]
 ldr r3,=header_return
 cmp r2,r3
 beq 2f
 bl nav_row
 cmp r0,#0
 blt 2f
 mov r6,r0
 subs r1,r6,#2
 movmi r1,#0
 str r1,[sp,#0x48]
2:
 pop {r0-r3,ip,lr}
 sub r1,r6,#1
 b cursor_back
fn list_open
 mov r5,r1
 push {r0-r3,ip,lr}
 bl nav_list
 pop {r0-r3,ip,lr}
 b list_back
fn list_save
 strh r0,[r5,#0x7c]
 push {r0-r3,ip,lr}
 mov r1,r0
 mov r0,r5
 bl nav_choice
 pop {r0-r3,ip,lr}
 b save_back
.ltorg
.section .extra,"ax"
fn smart_iso
 cmp r3,#0
 cmpeq sl,#0
 ldreq ip,[sp,#0x3c]
 cmpeq ip,#0
 bne hp_plan
 push {r0-r3,lr}
 ldr ip,=opt
 ldrb ip,[ip,#5]
 cmp ip,#1
 ldreq ip,=roll
 ldrbeq ip,[ip,#6]
 cmpeq ip,#1
 ldrbeq ip,[r0,#0x2e]
 cmpeq ip,#1
 bne 4f
 ldrb ip,[r0,#0x2f]
 cmp ip,#3
 bhs 4f
 ldr ip,=roll
 ldr ip,[ip]
 tst ip,#0x20000000
 bne 4f
 ldrh r0,[r2,#0x18]
 cmp r0,#1280
 cmpne r0,#1536
 bne 4f
 ldrsh r1,[r2,#0x12]
 ldrsh r3,[r2,#0x16]
 sub r1,r1,r3
 ldr ip,=1514
3:
 add r3,r1,r0
 cmp r3,ip
 bge 4f
 add r0,r0,#256
 cmp r0,#1792
 movlo r3,#200
 movhs r3,#400
 strh r0,[r2,#0x18]
 strh r3,[r2,#14]
 blo 3b
4:
 pop {r0-r3,lr}
 b hp_plan
.ltorg

.section .extra,"ax"
fn enter_rows
 ldr r1,[r4,#0x100]
 cmn r1,#1
 bne rows_back
 push {r0-r3,ip,lr}
 mov r0,r6
 ldr r1,[r4,#0xfc]
 bl nav_row
 cmp r0,#0
 blt 1f
 sub r1,r0,#1
 str r1,[sp,#4]
 subs r0,r0,#2
 movmi r0,#0
 str r0,[r4,#0x104]
1:
 pop {r0-r3,ip,lr}
 b rows_back
.ltorg

.section .reviewexif,"ax",%progbits
fn exif_mix
 push {r0-r2,ip}
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq 2f
 ldr ip,=roll
 ldrb r0,[ip]
 cmp r0,#5
 bne 8f
 ldr ip,=nav
 ldrb r0,[ip,#11]
 and r0,r0,#3
 adr ip,filter_names
 add ip,ip,r0,lsl #4
 mov r1,#0
9:
 ldrb r2,[ip,r1]
 strb r2,[r3,r1]
 add r1,r1,#1
 cmp r2,#0
 bne 9b
 str r1,[sp,#4]
 ldr ip,=film+12
 ldrh r0,[ip]
 cmp r0,#0
 beq 2f
 sub r1,r1,#1
 add ip,r3,r1
 ldr r2,=nav
 ldrb r0,[r2,#6]
 add r0,r0,#48
 strb r0,[ip],#1
 b 5f
8:
 ldr ip,=film+12
 ldrh r0,[ip]
 cmp r0,#0
 beq 2f
 sub r1,r1,#1
 cmp r1,#7
 movhi r1,#7
6:
 mov r2,#47
 strb r2,[r3,r1]
1:
 add r1,r1,#1
 ldrh r0,[ip],#2
 cmp r1,#15
 movhs r0,#0
 strb r0,[r3,r1]
 cmp r0,#0
 bne 1b
 add ip,r3,r1
5:
 mov r0,#32
 strb r0,[ip],#1
 ldr r2,=nav
 ldrb r2,[r2,#8]
 cmp r2,#0
 moveq r2,#6
 cmp r2,#11
 moveq r0,#49
 strbeq r0,[ip],#1
 moveq r2,#1
 add r0,r2,#47
 cmp r0,#48
 strbne r0,[ip],#1
 cmp r2,#1
 bne 7f
 ldr r0,=nav
 ldrb r0,[r0,#8]
 cmp r0,#11
 moveq r0,#48
 strbeq r0,[ip],#1
7:
 mov r0,#48
 strb r0,[ip],#1
 mov r0,#37
 strb r0,[ip],#1
 mov r0,#0
 strb r0,[ip],#1
 sub r1,ip,r3
 str r1,[sp,#4]
2:
 pop {r0-r2,ip}
 b exif_back
.ltorg
filter_names:
 .asciz "Acros Standard"
 .space 1
 .asciz "Acros Yellow"
 .space 3
 .asciz "Acros Red"
 .space 6
 .asciz "Acros Green"
 .balign 4

/* Keep HP tab IDs for actions and cursor memory. Physical order 2,0,1,3. */
.section .nav,"ax"
fn tab_position
 ldmib r5,{r1,r2}
 cmp r1,#2
 addlo r1,r1,#1
 moveq r1,#0
 b position_back
fn tab_previous
 adr r2,previous_ids
 ldrb r2,[r2,r0]
 b header_select
previous_ids: .byte 2,0,3,1
fn tab_following
 adr r2,following_ids
 ldrb r2,[r2,r0]
 b header_select
following_ids: .byte 1,3,0,2

/* No calls, locks or stack use before tail chaining to HP's notification. */
.section .speed,"ax"
fn signal121
 ldr ip,=event121
 ldr ip,[ip]
 cmp ip,r0
 bne hp_signal121
 cmp ip,#0
 beq hp_signal121
 ldr r2,=0x08348db8
 ldr r2,[r2]
 ldr ip,=notice121
 str r2,[ip]
 b hp_signal121
.ltorg

/* Observe HP S1 completion. Keep all five callback arguments intact. */
fn af_result122
 push {r0,r1}
 ldr r0,=0x08348db8
 ldr r1,[r0]
 ldr r0,=af_tick125
 str r1,[r0]
 pop {r0,r1}
 ldr ip,=af122
 str r3,[ip]
 b hp_af_result
.ltorg

.section .speed,"ax"
fn setup_down
 ldr ip,[r4,#0xfc]
 cmp ip,#3
 bne hp_next_row
 push {r0,lr}
 bl hp_next_row
 cmn r0,#1
 popne {r1,pc}
 pop {r0,lr}
 mvn r1,#0
 mov ip,#0
 str ip,[r4,#0x104]
 b hp_next_row
/* DrawBitmap(dev, window, point, descriptor, flags).
   Only suppress stock AF glyphs. Leave window layout and AF logic intact. */
/* Both widget painters may dispatch through a device-specific vtable.
   Keep the fifth argument and the HP target intact on passthrough. */
.macro af_guard
 push {r0-r3,ip,lr}
 mov r0,r3
 bl stock_af128
 cmp r0,#0
 pop {r0-r3,ip,lr}
 movne r0,#0
 bxne lr
.endm
fn filter_brackets
 af_guard
 mov ip,sp
 b hp_bitmap_body
fn af_widget128
 af_guard
 bx ip
fn af_optional128
 push {r0,r1}
 ldr r0,[sp,#8]
 cmp r0,#0
 pop {r0,r1}
 beq af_widget128
 bx ip
.ltorg

fn stage125_8
 push {r0-r3,ip,lr}
 mov r0,#8
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 add r0,sp,#0x164
 b stage125_8_back

fn stage125_9
 push {r0-r3,ip,lr}
 mov r0,#9
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 add r0,sp,#0xf4
 b stage125_9_back

fn stage125_10
 push {r0-r3,ip,lr}
 mov r0,#10
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 ldr r2,[sl,#0xa84]
 b stage125_10_back

fn stage125_11
 push {r0-r3,ip,lr}
 mov r0,#11
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 add r1,sp,#0x68
 b stage125_11_back

fn stage125_12
 push {r0-r3,ip,lr}
 mov r0,#12
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 mov r2,#0x30800
 b stage125_12_back

fn stage125_13
 push {r0-r3,ip,lr}
 mov r0,#13
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 add ip,sp,#0x24
 b stage125_13_back

fn stage125_14
 push {r0-r3,ip,lr}
 mov r0,#14
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 mov r1,#0
 b stage125_14_back

fn stage125_15
 push {r0-r3,ip,lr}
 mov r1,r2
 mov r0,#21
 bl stamp125
 ldr r1,[sp]
 mov r0,#22
 bl stamp125
 mov r0,#15
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 str r0,[sp,#0xc4]
 b stage125_15_back

fn stage125_18
 push {r0-r3,ip,lr}
 mov r0,#18
 mov r1,#0
 bl stamp125
 pop {r0-r3,ip,lr}
 mov r0,r5
 b stage125_18_back

.ltorg

.section .speed,"ax"
fn grain127
 lsr r0,r0,#1
 lsr r1,r1,#1
 rsb r2,r1,#0
1:
 rsb sb,r0,#0
2:
 .rept 2
 eor r7,r7,r7,lsl #13
 eor r7,r7,r7,lsr #17
 eor r7,r7,r7,lsl #5
 ldrb ip,[r3]
 add ip,ip,r7,asr r8
 cmp ip,#255
 movgt ip,#255
 cmp ip,#0
 movlt ip,#0
 strb ip,[r3],r4
 .endr
 add sb,sb,#2
 cmp sb,r0
 blt 2b
 add r2,r2,#1
 cmp r2,r1
 blt 1b
 bx lr
.macro pt k
 push {r0-r3,ip,lr}
 mov r0,#\k
 bl preview127
 pop {r0-r3,ip,lr}
.endm
fn preview_start
 pt 0
 ldr r0,[sb]
 b pstart_back
fn preview_end
 pt 1
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq preview_original
 ldr ip,=opt
 ldrb ip,[ip,#4]
 cmp ip,#0
 beq histogram
 b preview_original
fn thumb_start
 pt 0
 ldr r1,[r4]
 b tstart_back
fn thumb_end
 pt 2
 add r0,sp,#8
 b tend_back
.ltorg

/* Observe HP focus setup without reading the buffer or changing its ROI.
   Each call site owns an independent record. Matching sequence tags
   reject a snapshot interrupted by a producer. */
.section .movie,"ax",%progbits
.align 2
/* HP Focus window, before the original mode-4 CCD setter. */
fn focus147
 push {r0-r3,ip,lr}
 ldr r0,=hp_window147
 cmp ip,r0
 bne 1f
 ldr r0,=goal147
 ldr r1,[r0]
 cmp r1,#0
 beq 2f
 ldr r0,=trace148
 ldm r2,{r3,ip}
 stmia r0,{r1,r3,ip}
 ldr r1,=af122
 ldr r1,[r1]
 str r1,[r0,#12]
 ldr r1,=0x08348db8
 ldr r1,[r1]
 ldr r3,=seen147
 ldr r3,[r3]
 sub r1,r1,r3
 str r1,[r0,#16]
2:
 mov r0,r2
 bl aim147
1:
 pop {r0-r3,ip,lr}
 bx ip
fn eye_a138
 ldr ip,=eye138
 b eye_save138
fn eye_b138
 ldr ip,=eye138+32
 b eye_save138
fn eye_c138
 ldr ip,=eye138+64
eye_save138:
 push {r0-r3}
 ldr r0,[ip]
 add r0,r0,#1
 str r0,[ip]
 str r2,[ip,#4]
 ldr r1,[sp,#16]
 ldr r2,[sp,#20]
 orr r1,r1,r2,lsl #16
 str r1,[ip,#8]
 ldr r1,[sp,#24]
 ldr r2,[sp,#28]
 orr r1,r1,r2,lsl #16
 str r1,[ip,#12]
 ldr r1,[sp,#32]
 str r1,[ip,#16]
 ldr r1,[sp,#4]
 and r2,r1,#31
 cmp r1,#0
 orrne r2,r2,#32
 str r2,[ip,#20]
 str lr,[ip,#24]
 str r0,[ip,#28]
 pop {r0-r3}
 b hp_focus138
.ltorg

/* Observe HP StillS2 calls at entry without altering their arguments. */
.text
.macro phase143 suffix,k,target
fn phase_\suffix
 push {r0-r3,ip,lr}
 mov r0,#\k
 bl mark143
 pop {r0-r3,ip,lr}
 b \target
.endm
phase143 a143,0,hp_a143
phase143 b143,1,hp_b143
phase143 c143,2,hp_c143
phase143 d144,3,hp_d144
phase143 e144,4,hp_e144
/* HP owns r5 generator. Keep ip for the indirect callback and restore
   the original stack before the file service consumes stacked args. */
.macro worker145 suffix,k,target
fn worker_\suffix
 push {r0-r3,ip,lr}
 mov r0,r5
 mov r1,#\k
 bl worker_mark145
 pop {r0-r3,ip,lr}
 b \target
.endm
worker145 a145,0,hp_a145
worker145 b145,1,hp_b145
worker145 c145,2,hp_c145
worker145 d145,3,hp_d145
.pushsection .speed,"ax"
fn lut146
1:
 sub r2,r3,r0
 cmp r2,#8
 blo 2f
 .rept 4
 ldrh r2,[r0]
 add r2,ip,r2,lsl #1
 ldrh r2,[r2]
 strh r2,[r0],#2
 .endr
 cmp r0,r3
 blo 1b
 b hp_lut_end
2:
 ldrh r2,[r0]
 add r2,ip,r2,lsl #1
 ldrh r2,[r2]
 strh r2,[r0],#2
 cmp r0,r3
 blo 2b
 b hp_lut_end
.popsection

/* Sample the two possible luma lanes while HP holds this slot.
   No pointer survives the synchronous handoff. */
fn lanes143
 push {r0-r3,ip,lr}
 mov r1,r0
 ldr r0,[sp,#4]
 bl measure143
 str r0,[sp,#12]
 pop {r0-r3,ip,lr}
 b lanes_done143

/* HP LiveviewDisplayBuffer handoff. No I/O.
   r0 = descriptor, sl = slot*4, r7 = producer offset. */
.section .lv,"ax",%progbits
.balign 4
fn lv140
 push {r1-r3,ip}
 adr r1,lvstat140
 ldr r2,[r1]
 add r2,r2,#1
 str r2,[r1]
 mov ip,sl,lsr #2
 str ip,[r1,#4]
 ldr r3,[r1,#8]
 mov r2,#1
 orr r3,r3,r2,lsl ip
 str r3,[r1,#8]
 str r7,[r1,#12]
 ldr ip,[r0,#4]
 and r3,ip,#31
 str r3,[r1,#16]
 ldr r3,[r0,#-4]
 sub r3,r3,ip
 str r3,[r1,#20]
 ldr r3,[r0,#12]
 str r3,[r1,#24]
 ldrh r3,[r0,#16]
 str r3,[r1,#28]
 ldrb r3,[r0,#18]
 str r3,[r1,#32]
 ldr r3,[r0,#20]
 str r3,[r1,#36]
 ldr r3,[r0,#24]
 str r3,[r1,#40]
 b lanes143
lanes_done143:
 str r3,[r1,#44]
 ldr r3,[r1]
 str r3,[r1,#48]
 pop {r1-r3,ip}
 b hp_present140
/* Read the completion counter FIRST, the start counter LAST.
   A concurrent handoff invalidates this snapshot without blocking. */
fn lv_copy140
 adr r1,lvstat140
 ldr ip,[r1,#48]
 cmp ip,#0
 bxeq lr
 mov r2,#44
1:
 ldr r3,[r1,r2]
 str r3,[r0,r2]
 subs r2,r2,#4
 bne 1b
 ldr r2,[r1]
 cmp r2,ip
 bxne lr
 str ip,[r0,#48]
 ldr r3,=0x3634564c
 str r3,[r0]
 bx lr
 .ltorg
.global lvstat140
lvstat140: .space 52
.section .reviewmat,"ax",%progbits
.balign 4
fn acros141
 ldr ip,=0x0809c994
 cmp r2,ip
 bne 1f
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
 beq 1f
 ldr ip,=nav
 ldrb ip,[ip,#11]
 cmp ip,#1
 adreq r2,yellow141
 cmp ip,#2
 adreq r2,red141
 cmp ip,#3
 adreq r2,green141
1:
 add r4,sp,#0x48
 b matrix_back141
.ltorg
.balign 4
fn curve141
 adr ip,yellow141
 cmp r2,ip
 blo 1f
 adr ip,green141
 add ip,ip,#18
 cmp r2,ip
 ldrls r2,=0x0809c9a6
1:
 add r2,r2,#14
 b curve_back141
.ltorg
yellow141:
 .rept 3
 .short 470,520,10
 .endr
.balign 4
red141:
 .rept 3
 .short 740,260,0
 .endr
.balign 4
green141:
 .rept 3
 .short 180,780,40
 .endr

/* Read only the same width/height fields HP is returning. */
.section .lv,"ax",%progbits
.balign 4
.global ccd_stats
ccd_stats: .space 32
.macro ccd_sample name,obj,off,idx,dst,back
fn \name
 push {r2,r3,ip}
 adr ip,ccd_stats
 ldr r2,[\obj,#\off]
 ldr r3,[\obj,#(\off+4)]
 orr r2,r2,r3,lsl #16
 str r2,[ip,#(\idx*8)]
 ldr r3,[ip,#(\idx*8+4)]
 add r3,r3,#1
 str r3,[ip,#(\idx*8+4)]
 pop {r2,r3,ip}
 ldr \dst,[\obj,#\off]
 b \back
.endm
ccd_sample ccd_crop,r4,0xe4,0,r0,ccd_back0
ccd_sample ccd_line,r0,0xf0,1,r1,ccd_back1
ccd_sample ccd_alt,r0,0xfc,2,r1,ccd_back2
ccd_sample ccd_full,r0,0x108,3,r1,ccd_back3
fn ccd_copy
 adr r1,ccd_stats
 mov r2,#28
1:
 ldr r3,[r1,r2]
 str r3,[r0,r2]
 subs r2,r2,#4
 bpl 1b
 ldr r3,=0x34314443
 str r3,[r0,#32]
 add r0,r0,#136
 ldr r1,=ccd_before
 mov r2,#36
2:
 ldr r3,[r1,r2]
 str r3,[r0,r2]
 subs r2,r2,#4
 bpl 2b
 ldr r3,=0x34315043
 str r3,[r0,#40]
 bx lr
 .ltorg

/* Read HP's Docked switch in the normal drive setup task, never from
 * a SCSI request. Treat errors/unknown values as an ordinary drive.
 * Keep the original media list call, arguments and caller's return. */
.section .usb151a,"ax"
.balign 4
fn usb151
 push {r0,r1,lr}
 sub sp,sp,#4
 mov r0,#23
 mov r1,sp
 str r0,[sp]
 bl hp_key151
 b usb151check
.section .review151,"ax"
.balign 4
usb151check:
 cmp r0,#0
 ldreq r0,[sp]
 cmpeq r0,#0
 ldr r1,=rev151
 b usb151set
 .ltorg
.section .usb151b,"ax"
.balign 4
usb151set:
 ldr r0,[r1,#4]
 ldreq r0,[r1,#8]
 str r0,[r1]
 add sp,sp,#4
 pop {r0,r1,lr}
 b hp_list151
.section .usb151data,"aw"
.balign 4
.global rev151
rev151:
 .ascii "A001A001G151"

/* Do not accept automatic strobe requests before the user's first
   flash-key action. Keep the physical Off and manual modes intact. */
.section .pre153flash,"awx"
.balign 4
.global flash_user153
flash_user153:
 .word 0
fn flash_key153
 mov ip,#1
 str ip,flash_user153
 b flash_next153
fn flash_guard153
 mov r5,r1
 bic ip,r1,#2
 cmp ip,#0
 ldreq ip,flash_user153
 cmpeq ip,#0
 moveq r5,#1
 b flash_resume153

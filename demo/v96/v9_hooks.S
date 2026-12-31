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
 bne hp_skip_a
 ldr sl,[r4,#8]
 b hp_keep_a
fn review_b
 ldr ip,=roll
 ldrb ip,[ip,#6]
 cmp ip,#0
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

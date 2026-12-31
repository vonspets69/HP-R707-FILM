/* Capture menu extension. B at 0x4ce00, E as in v8.S. */
.syntax unified
.arm
.text
.equ base, 0x0804a5c8
origin:
.macro hp file, opcode=0xea000000
 .word \opcode | (((\file + 0x08000000 - 0x2984 - base - (. - origin) - 8) >> 2) & 0xffffff)
.endm
.macro v8 offset
 .word 0xea000000 | (((0x0804ac98 + \offset - base - (. - origin) - 8) >> 2) & 0xffffff)
.endm
.macro addr reg, name
 ldr \reg, =base + (\name - origin)
.endm

/* After the 16 stock objects are built, move pointers 8..15 up one
   and construct a no-value row, using HP's allocator.
   The caller has seven scratch argument words at sp. */
insert:
 mov r0,#0
 str r0,[sp,#4]
 addr r1,title
 str r1,[sp,#8]
 str r0,[sp,#12]
 str r0,[sp,#16]
 str r0,[sp,#20]
 str r0,[sp,#24]
 ldr r5,[r4]
#ifdef FILM_ICON
 addr ip,film_icons
#else
 ldr ip,[r5,#28]
 add ip,ip,#8
#endif
 ldm ip,{r1,r2,r3,ip}
 str ip,[sp]
 hp 0x26004c,0xeb000000
 cmp r0,#0
 beq failed
 mov r1,#60
shift:
 ldr r2,[r5,r1]
 add r3,r5,r1
 str r2,[r3,#4]
 subs r1,r1,#4
 cmp r1,#32
 bhs shift
 str r0,[r5,#32]
 mov r0,#17
 str r0,[r4,#32]
failed:
 ldr r5,[r4,#32]
 hp 0x261404

/* HP refresh has hard-coded indices. Temporarily restore the stock
   order, then reinsert the new pointer before any user navigation. */
before:
 ldr r0,[r4,#32]
 cmp r0,#17
 bne original
 ldr r0,[r4]
 ldr r1,[r0,#32]
 mov r2,#32
compact:
 add r3,r0,r2
 ldr ip,[r3,#4]
 str ip,[r3]
 add r2,r2,#4
 cmp r2,#64
 blo compact
 str r1,[r0,#64]
original:
 ldr r0,[r5,#0x33c]
 hp 0x262cd4

refresh:
 ldr r0,[r4,#4]
 cmp r0,#0
 ldreq r0,[r4,#32]
 cmpeq r0,#17
 bne finish
 ldr r0,[r4]
 ldr r1,[r0,#64]
 mov r2,#60
expand:
 add r3,r0,r2
 ldr ip,[r3]
 str ip,[r3,#4]
 subs r2,r2,#4
 cmp r2,#32
 bhs expand
 str r1,[r0,#32]
 ldr r1,[r0,#28]
 ldrb r2,[r1]
 ldr r1,[r0,#32]
 strb r2,[r1]
finish:
 ldr r0,[r4,#32]
 hp 0x263840

exit_row:
 bne unchanged
 ldr lr,[r5,#32]
 sub lr,lr,#1
 cmp r6,lr
unchanged:
 hp 0x2625f8

/* Preserve the -1 title row and dispatch using the stock jump table.
   The controller receives Color's event; only the Capture focus at
   index 8 identifies the extra row. */
dispatch:
 ldr ip,[r4,#0x108]
 ldr ip,[ip,#32]
 cmp ip,#17
 cmpeq r1,#8
 subge r1,r1,#1
 adds r1,r1,#1
 hp 0x264354
open:
 mov r6,#0x56
 ldr ip,[r4,#0xd4]
 cmp ip,#0
 ldrne r0,[ip,#0xfc]
 beq regular
 cmp r0,#0
 bne regular
 ldr r0,[ip,#0x108]
 ldr r0,[r0,#32]
 cmp r0,#17
 ldreq r0,[ip,#0x100]
 cmpeq r0,#8
 addeq r6,r6,#0x100
regular:
 hp 0x23fd78

/* A private request bit only exists in r7 during construction. HP
   widgets always get their original IDs. Distinguish the two windows
   by the title pointer owned by that window, without global flags. */
base_id:
 bic r2,r7,#0x100
 hp 0x258d0c
parent_id:
 bic ip,r7,#0x100
 strh ip,[r6,#0x20]
 hp 0x258dcc
header:
 tst r7,#0x100
 bne film_title
 hp 0x259674
film_title:
 addr r1,title
 str r1,[r0,#0x74]
#ifdef FILM_ICON
 addr r1,film_header
#else
 ldr r1,=0x0815d614
#endif
 str r1,[r0,#0x78]
 mov r0,#0
 bx lr
.macro isfilm reg
 ldr ip,[\reg,#0x74]
 addr r0,title
 cmp ip,r0
.endm
initial:
 isfilm r4
 bne color_focus
 mov r6,#0xfe
 mov r5,#0
 hp 0x259eb4
color_focus:
 mov r6,#0x6e
 hp 0x259d80

list_id:
 cmp r0,#0xfe
 beq controls
 subs r0,r0,#0x67
 hp 0x2844b0
controls:
 mov r0,#0x6e
 strh r0,[r4,#0x20]
 str r6,[r4,#0x80]
 mov r0,r4
 adr lr,resume
 b dynamic
resume:
 hp 0x2845b8
dynamic:
 push {r4,lr}
 v8 0x134
options_ready:
 add r1,r1,#64
 hp 0x9f2a4
profiles:
 addr r1,colors
 hp 0x9f2a4

/* HP normally closes on OK without a focus change. Controls are
   actions even on the first row. Keep the null-focus check. */
same:
 ldr r2,[r4,#0x74]
 addr r3,title
 cmp r2,r3
 bne standard
 cmp r0,#11
 blo act
standard:
 cmp r1,r0
 hp 0x25b1a4
act:
 mov ip,#0
 hp 0x25b1ac
choose:
 isfilm r4
 ldrh r2,[r4,#0xa4]
 beq setting
 cmp r2,#16
 bhs ignore
 v8 4
setting:
 cmp r2,#11
 bhs ignore
 add r2,r2,#16
 v8 4
ignore:
 ldr ip,=0x0809cd28
 v8 0x124

/* Do not show HP's B&W/Sepia explanation under film controls. */
footer:
 isfilm r6
 bne native_footer
 addr r0,tip
 cmp r5,#7
 blo show
 addr r0,recipe
show:
 str r0,[sp,#8]
 hp 0x25c154
native_footer:
 subs r5,r5,#1
 hp 0x25b94c
.ltorg
.balign 4
colors:
 .space 72
title:
 .space 32
tip:
#ifdef FILM_ICON
 .space 32
recipe:
 .space 52
vignette_off:
 .space 28
film_icons:
 .space 16
film_header:
 .space 64
#else
 .space 64
recipe:
 .space 64
#endif

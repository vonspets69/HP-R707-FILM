/* Film v8 overlay on the exact v7 layout. No absolute host paths.
   State bytes: Color, strength reduction in quarters, warmth, flags.
   Flags: grain 0..1, vignette 2..3, stamp 4, bracket 5, live off 6.
   The 2 saved words immediately after the active word are session presets. */
.syntax unified
.arm
.text
.equ state, 0x0809cd28
.equ rows, 0x0809ccb4
origin:
.macro back file
 .word 0xea000000 | (((\file - 0x2984 - 0x4ac98 - (. - origin) - 8) >> 2) & 0xffffff)
.endm
.macro table reg, sym
 ldr \reg, =0x0804ac98 + (\sym - origin)
.endm

/* Replace the v7 selected_row entry. HP receives only its own effects. */
select_v8:
 ldrh r2,[r4,#0xa4]
 ldr ip,=state
 cmp r2,#15
 strbls r2,[ip]
 bls native
 cmp r2,#16
 beq strength
 cmp r2,#17
 beq warmth
 cmp r2,#18
 beq live_switch
 cmp r2,#19
 beq grain
 cmp r2,#20
 beq vignette
 cmp r2,#21
 beq stamp
 cmp r2,#22
 beq bracket
 cmp r2,#23
 beq save1
 cmp r2,#24
 beq load1
 cmp r2,#25
 beq save2
 cmp r2,#26
 ldreq r2,[ip,#8]
 streq r2,[ip]
 b current
save1:
 ldr r2,[ip]
 str r2,[ip,#4]
 b current
load1:
 ldr r2,[ip,#4]
 str r2,[ip]
 b current
save2:
 ldr r2,[ip]
 str r2,[ip,#8]
 b current
.macro cycle offset
 ldrb r2,[ip,#\offset]
 add r2,r2,#1
 cmp r2,#3
 movhs r2,#0
 strb r2,[ip,#\offset]
 b current
.endm
strength: cycle 1
warmth: cycle 2
.macro toggle mask
 ldrb r2,[ip,#3]
 eor r2,r2,#\mask
 strb r2,[ip,#3]
 b current
.endm
live_switch: toggle 64
stamp: toggle 16
bracket: toggle 32
grain:
 ldrb r2,[ip,#3]
 tst r2,#2
 bicne r2,r2,#3
 addeq r2,r2,#1
 strb r2,[ip,#3]
 b current
vignette:
 ldrb r2,[ip,#3]
 tst r2,#8
 bicne r2,r2,#12
 addeq r2,r2,#4
 strb r2,[ip,#3]
current:
 ldrb r2,[ip]
native:
 cmp r2,#2
 movhi r2,#0
 bx lr

/* Before the HP list constructor, refresh the seven status pointers in E. */
labels_v8:
 ldr ip,=state
 table r3, options
 ldr r1,=rows
.macro status offset,shift,mask,slot,base
 ldrb r2,[ip,#\offset]
 .if \shift
 lsr r2,r2,#\shift
 .endif
 and r2,r2,#\mask
 add r2,r2,#\base
 ldr r2,[r3,r2,lsl #2]
 str r2,[r1,#(4*\slot)]
.endm
 status 1,0,3,16,0
 status 2,0,3,17,3
 status 3,6,1,18,6
 status 3,0,3,19,8
 status 3,2,3,20,11
 status 3,4,1,21,14
 status 3,5,1,22,16
 back 0x9f2a4

/* Keep the 24 byte ASCII field and terminator. Three trailing bytes
   carry a signature and the recipe for the local bracket developer. */
exif_v8:
 ldr ip,=state
 ldrb r2,[ip,#3]
 tst r2,#32
 bne bracket_tag
 ldrb r2,[ip,#1]
 ldrb r9,[ip,#2]
 orr r2,r2,r9,lsl #2
 strb r2,[r3,#22]
 ldrb r2,[ip,#3]
 strb r2,[r3,#23]
 mov r2,#0xf8
 b tag
bracket_tag:
 /* F9 carries the two C-slot color recipes from the instant of exposure. */
 .macro pack offset,dest
 ldrb r2,[ip,#\offset]
 ldrb r9,[ip,#(\offset+1)]
 orr r2,r2,r9,lsl #4
 ldrb r9,[ip,#(\offset+2)]
 orr r2,r2,r9,lsl #6
 strb r2,[r3,#\dest]
 .endm
 pack 4,22
 pack 8,23
 mov r2,#0xf9
tag:
 strb r2,[r3,#21]
 add r3,r6,#32
 back 0x9f1c8

/* Q10 matrix blend before residual correction. r4 advances by six per
   output row. r7 advances by four per input column. lr is scratch here. */
mix_v8:
 rsblt fp,fp,#0
 ldrb ip,[sp,#0x5a]
 cmp ip,#0
 beq mix_done
 sub lr,r4,sp
 sub lr,lr,#0x48
 sub lr,lr,r7,lsr #1
 cmp lr,r7
 moveq lr,#1024
 movne lr,#0
 sub lr,lr,fp
 cmp ip,#2
 addeq fp,fp,lr,asr #1
 addne fp,fp,lr,asr #2
mix_done:
 back 0x9efe0

/* Blend the curve with the original 12-bit node, then warm or cool
   red and blue. No additional stack, shared curves processed last. */
tone_v8:
 ldrb r1,[sp,#0x5a]
 cmp r1,#0
 beq shift
 ldrh r7,[r5,r6]
 sub r7,r7,r8
 cmp r1,#2
 addeq r8,r8,r7,asr #1
 addne r8,r8,r7,asr #2
shift:
 ldrb r1,[sp,#0x5b]
 cmp r1,#0
 beq node
 sub r7,r4,r0
 cmp r7,#260
 beq node
 eorhi r1,r1,#3
 cmp r1,#1
 addeq r8,r8,r8,lsr #3
 subhi r8,r8,r8,lsr #3
 cmp r8,lr
 movhi r8,lr
node:
 strh r8,[r4,r6]
 back 0x9f108
.ltorg

/* HP PreviewDM310 setup. A precomputed linear approximation feeds HP's
   own Y/Cb/Cr writer. Preserve all stock B&W and Sepia descriptors. */
live_v8:
 add r0,r4,#0x4c
 ldr r1,[sp,#0x60]
 ldr r1,[r1,#0x94c]
 cmp r1,#0
 bne live_end
 ldr ip,=state
 ldrb r1,[ip,#3]
 tst r1,#64
 bne live_end
 ldrb r1,[ip]
 sub r1,r1,#3
 cmp r1,#12
 bhi live_end
 table r2, live_lut
 add r1,r1,r1,lsl #1
 add r2,r2,r1,lsl #2
 ldrb r6,[ip,#1]
 mov r3,#0
live_channel:
 ldrsb r1,[r2,r3]
 cmp r3,#9
 addhs r3,r3,#1
 lsl r7,r3,#1
 ldrsb r8,[r0,r7]
 sub r8,r8,r1
 cmp r6,#1
 addeq r1,r1,r8,asr #2
 addhi r1,r1,r8,asr #1
 cmp r3,#10
 blo write_live
 ldrb r8,[ip,#2]
 eorhi r8,r8,#3
 cmp r8,#1
 subeq r1,r1,#9
 cmp r8,#2
 addeq r1,r1,#9
write_live:
 and r1,r1,#255
 strh r1,[r0,r7]
 cmp r3,#11
 beq live_end
 cmp r3,#10
 addne r3,r3,#1
 b live_channel
live_end:
 back 0x2da074
.ltorg

/* Native two-pass path. Use HP's normal skip unless grain or vignette
   was requested for a 5MP image. Preserve all stock nonzero requests. */
route_v8:
 bne use_two
 ldr ip,=state
 ldrb ip,[ip,#3]
 tst ip,#15
 beq skip_two
 ldr ip,[sp,#0xc0]
 cmp ip,#2592
 ldreq ip,[sp,#0xc4]
 cmpeq ip,#1952
 bne skip_two
use_two:
 back 0x218ed8
skip_two:
 back 0x219214

/* The two paths converge after 0x212698 publishes the plane descriptor.
   Work only in the Y plane before HP's optional text and JPEG handoff.
   Main plane uses one byte per pixel. The reduced path uses UYVY. */
still_fx:
 ldr ip,=state
 ldrb ip,[ip,#3]
 tst ip,#15
 beq still_done
 ldr r0,[r4,#0x14]
 cmp r0,#2592
 ldreq r1,[r4,#0x18]
 cmpeq r1,#1952
 ldrheq r2,[r4,#0xc]
 cmpeq r2,#2592
 bne still_done
 ldr r3,[r4]
 cmp r3,#0
 beq still_done
 adds ip,r3,#0x4d0000
 bcs still_done
 adds ip,ip,#0x3400
 bcs still_done
 push {r4-r11,lr}
 mov r4,#1
 mov r5,#15
 adr lr,.+8
 b pixels
 pop {r4-r11,lr}
still_done:
 ldr r2,[r5,#4]
 back 0x219174

small_fx:
 ldr ip,=state
 ldrb ip,[ip,#3]
 tst ip,#15
 beq small_done
 ldr r0,[sp,#0x1c]
 cmp r0,#320
 ldreq r1,[sp,#0x20]
 cmpeq r1,#240
 bne small_done
 ldr r3,[sp,#0x18]
 cmp r3,#0
 beq small_done
 adds ip,r3,#0x25800
 bcs small_done
 push {r4-r11,lr}
 add r3,r3,#1
 mov r4,#2
 mov r5,#9
 adr lr,.+8
 b pixels
 pop {r4-r11,lr}
small_done:
 ldr r2,[r4,#4]
 back 0x21ef64

/* r0 width, r1 height, r3 Y, r4 step, r5 radial shift. Deterministic
   signed noise. Apply gain before grain and saturate to 0..255. */
pixels:
 ldr r6,=state
 ldrb r6,[r6,#3]
 and r7,r6,#3
 and r6,r6,#12
 lsr r6,r6,#2
 mov r8,#32
 cmp r7,#1
 moveq r8,#28
 cmp r7,#2
 moveq r8,#27
 cmp r4,#2
 addeq r8,r8,#2
 ldr r7,=0x9e3779b9
 cmp r8,#32
 movhs r7,#0
 lsr r0,r0,#1
 lsr r1,r1,#1
 rsb r2,r1,#0
pixel_row:
 rsb r9,r0,#0
 mul r10,r2,r2
 add r10,r10,r10,lsr #1
pixel_pair:
 mla ip,r9,r9,r10
 lsr ip,ip,r5
 mul r11,ip,r6
 rsb r11,r11,#256
 .rept 2
 eor r7,r7,r7,lsl #13
 eor r7,r7,r7,lsr #17
 eor r7,r7,r7,lsl #5
 ldrb ip,[r3]
 mul ip,r11,ip
 lsr ip,ip,#8
 add ip,ip,r7,asr r8
 cmp ip,#255
 movgt ip,#255
 cmp ip,#0
 movlt ip,#0
 strb ip,[r3],r4
 .endr
 add r9,r9,#2
 cmp r9,r0
 blt pixel_pair
 add r2,r2,#1
 cmp r2,r1
 blt pixel_row
 bx lr
.ltorg

/* Tint only the foreground of HP Date & Time Imprint. The two chroma
   planes have alternating rows. Reuse HP's clipped byte-mask blender. */
stamp_v8:
 ldr ip,=state
 ldrb ip,[ip,#3]
 tst ip,#16
 beq plain
 ldr ip,[r4,#0x14]
 cmp ip,#2592
 ldreq ip,[r4,#0x18]
 cmpeq ip,#1952
 ldrheq ip,[r4,#0xc]
 cmpeq ip,#2592
 ldrheq ip,[r4,#0xe]
 cmpeq ip,#5184
 ldrheq ip,[r4,#0x10]
 cmpeq ip,#5184
 bne plain
 ldr ip,[r4,#4]
 cmp ip,#0
 beq plain
 add ip,ip,#2592
 ldr r0,[r4,#8]
 cmp ip,r0
 bne plain
 adds ip,r0,#0x9a0000
 bcs plain
 adds ip,ip,#0x6800
 bcs plain
 mov ip,#5184
 str ip,[sp,#8]
 mov ip,#54
 str ip,[sp,#12]
 ldr r2,[r4,#4]
 adr lr,red_plane
 back 0x221c18
red_plane:
 mov ip,#204
 str ip,[sp,#12]
 ldr r2,[r4,#8]
 ldr r1,[sp,#0x20]
 add r3,sp,#0xc0
 adr lr,y_plane
 back 0x221c18
y_plane:
 mov ip,#2592
 str ip,[sp,#8]
 mov ip,#151
 str ip,[sp,#12]
 ldr r2,[r4]
 ldr r1,[sp,#0x20]
 add r3,sp,#0xc0
plain:
 ldr r0,[sp,#0xc8]
 ldr lr,=(0x08000000+0x221a38-0x2984)
 back 0x221c18

/* UYVY, two pixels at a time. Never color HP's shadow pass. */
stamp_small:
 ldr sl,=state
 ldrb sl,[sl,#3]
 tst sl,#16
 beq stamp_next
 cmp r9,#16
 beq stamp_next
 ldrb sl,[r7]
 rsb r2,lr,#256
 add sl,sl,r2
 cmp sl,#160
 movhs r2,#54
 strbhs r2,[r6]
 movhs r2,#204
 strbhs r2,[r6,#2]
stamp_next:
 ldrb lr,[r7],#1
 back 0x221dc4
.ltorg

/* Bind the two extra AE captures to their own settings objects. Do not
   advance a shared counter during the independent output submissions. */
ae_step:
 ldr ip,=state
 ldrb ip,[ip,#3]
 tst ip,#32
 ldr r2,[r2,#0x380]
 movne r2,#0
 cmp r1,#1
 back 0x1aa764
ae_bind:
 ldr r0,[r5,#8]
 ldr ip,=state+8
 cmp r0,#1
 streq r4,[ip,#4]
 cmp r0,#2
 streq r4,[ip,#8]
 back 0x1aa800
ae_init:
 strb r1,[r0,#0x9b1]
 ldr ip,=state
 ldr r1,[ip,#12]
 cmp r1,r0
 moveq r1,#0
 streq r1,[ip,#12]
 ldr r1,[ip,#16]
 cmp r1,r0
 mov r1,#0
 streq r1,[ip,#16]
 back 0x2cd59c

/* Check membership only for enabled film brackets. */
.macro resolve dst,config,tmp
 ldr \dst,=state
 ldrb \tmp,[\dst,#3]
 tst \tmp,#32
 beq 9f
 cmp \config,#0
 beq 9f
 ldr \tmp,[\dst,#12]
 cmp \tmp,\config
 addeq \dst,\dst,#4
 beq 9f
 ldr \tmp,[\dst,#16]
 cmp \tmp,\config
 addeq \dst,\dst,#8
9:
.endm
choose_render:
 cmp r2,#0
 ldrne r3,[r2,#0x94c]
 cmpne r3,#0
 bxne lr
 resolve ip,r2,r3
 ldrb r2,[ip]
 cmp r2,#3
 bxlo lr
 ldrb r3,[ip,#1]
 strb r3,[sp,#0x5a]
 ldrb r3,[ip,#2]
 strb r3,[sp,#0x5b]
 back 0x9ef38
choose_exif:
 ldr r0,=state
 ldr r2,[fp,#-4]
 ldr ip,=(0x08000000+0x218a88-0x2984)
 cmp r2,ip
 bne original_name
 ldr r2,[fp,#-40]
 ldr r2,[r2]
 resolve r0,r2,ip
original_name:
 back 0x9f18c
.ltorg
.balign 4
options:
 .space 72
live_lut:
 .space 156

/* Local application only. Keep the two original mapped segments contiguous.
 * These imports rely on the exact build checked by link_color.py. */
#define LAST_COLOR_ROW 15
#define LAST_RECIPE (LAST_COLOR_ROW - 3)
.syntax unified
.arm
#ifdef R707_PACKED
.section .head,"ax",%progbits
.incbin "build/camera-private.bin", 0, (0x9ee88-0x2984)
.section .camera,"ax",%progbits
/* Share the four previous descriptors, including their original pointers. */
.incbin "build/camera-private.bin", (0x9f6cc-0x2984), (0x1603a8-0x9f6cc)
.incbin "build/camera-private.bin", (0x160368-0x2984), 64
.incbin "build/camera-private.bin", (0x1603e8-0x2984), (0x1f39d0-0x1603e8)
    bl exif_name
.incbin "build/camera-private.bin", (0x1f39d4-0x2984), (0x2197e4-0x1f39d4)
    bl capture_native
.incbin "build/camera-private.bin", (0x2197e8-0x2984), (0x219978-0x2197e8)
#else
.section .camera,"ax",%progbits
.incbin "build/camera-private.bin", 0, (0x219978-0x2984)
#endif
    b finish_setup
#ifdef R707_PACKED
.incbin "build/camera-private.bin", (0x21997c-0x2984), (0x21a870-0x21997c)
    bl saved_preview
.incbin "build/camera-private.bin", (0x21a874-0x2984), (0x21ac70-0x21a874)
    bl thumbnail
.incbin "build/camera-private.bin", (0x21ac74-0x2984), (0x259d84-0x21ac74)
    b initial_row
.incbin "build/camera-private.bin", (0x259d88-0x2984), (0x259de8-0x259d88)
    bl quality_initial
.incbin "build/camera-private.bin", (0x259dec-0x2984), (0x25b208-0x259dec)
    bl check_item
.incbin "build/camera-private.bin", (0x25b20c-0x2984), (0x25b398-0x25b20c)
#else
.incbin "build/camera-private.bin", (0x21997c-0x2984), (0x25b398-0x21997c)
#endif
    bl selected_row
#ifdef R707_PACKED
.incbin "build/camera-private.bin", (0x25b39c-0x2984), (0x25b440-0x25b39c)
    bl quality_commit
.incbin "build/camera-private.bin", (0x25b444-0x2984), (0x25c66c-0x25b444)
    bl browse
.incbin "build/camera-private.bin", (0x25c670-0x2984), (0x2845b4-0x25c670)
#else
.incbin "build/camera-private.bin", (0x25b39c-0x2984), (0x2845b4-0x25b39c)
#endif
    bl color_list
#ifdef R707_PACKED
.incbin "build/camera-private.bin", (0x2845b8-0x2984), (0x2852dc-0x2845b8)
    bl quality_rows
.incbin "build/camera-private.bin", (0x2852e0-0x2984)
#else
.incbin "build/camera-private.bin", (0x2845b8-0x2984)
#endif

.text
#ifdef R707_PACKED
/* Keep HP's own effect in a callee-saved register until the end of
 * setup. HP reuses r4 as the source curve pointer below 0x2198ac. */
capture_native:
    ldr r0,[r0,#0x94c]
    mov r8,r0
    bx lr
#endif
finish_setup:
#ifdef R707_PACKED
    mov r5,r0
    mov r2,r8
    add r0,r7,#0xac
    add r1,r7,#0x5e
    bl color_finish
    mov r0,r5
#else
    push {r0,lr}
    mov r0,r7
    bl color_finish
    pop {r0,lr}
#endif
    ldmdb fp, {r1,r2,r4,r5,r6,r7,r8,r9,r10,fp,sp,pc}

selected_row:
#ifdef R707_PACKED
    ldrh r2,[r4,#0xa4]
    cmp r2,#LAST_COLOR_ROW
    ldr ip,=saved
    strbls r2,[ip]
    cmp r2,#2
    movhi r2,#0
    bx lr
#else
    push {r0,r1,r3,r12,lr}
    mov r12,sp
    bic sp,sp,#7
    push {r4,r12}
    ldrh r0,[r4,#0xa4]
    bl color_commit
    mov r2,r0
    pop {r4,r12}
    mov sp,r12
    pop {r0,r1,r3,r12,pc}
#endif

#ifdef R707_PACKED
/* A missing list item takes the same exit as a missing submenu. */
check_item:
    cmp r0,#0
    beq hp_no_selection
    mvn r3,#0
    bx lr

/* Only commit Color on OK. Skip both temporary selection and restoration
 * before HP asks for the focus item. Other menus continue normally. */
browse:
    mov r6,r0
    ldrh ip,[r6,#0x20]
    cmp ip,#0x56
    bxne lr
    mov r0,#1
    ldmdb fp, {r4,r5,r6,r7,r8,r9,fp,sp,pc}

/* Both reduced images have separate freshly configured input matrices.
 * The small preview engine has a different layout from the JPEG engine.
 * Finish before submission, without touching DMA pixels or the live LCD. */
saved_preview:
    add r0,r4,#0x3c
    add r1,r4,#0x24
    ldr r2,[sp,#0xb0]
    b reduced
thumbnail:
    add r0,r5,#0xac
    add r1,r5,#0x5e
    ldr r2,[sp,#0xc4]
reduced:
    ldr r2,[r2,#0x94c]
    mov r7,lr
    bl color_finish
    ldr r1,[sp,#0x1c]
    mov r0,#0
    bx r7

#include "packed_tables.inc"

/* HP also uses r5 after constructing the list, when it sets the focus. */
initial_row:
    ldrh r5,[r0]
    cmp r5,#0
    bne hp_after_initial
    ldr ip,=saved
    ldrb ip,[ip]
    sub ip,ip,#3
    cmp ip,#LAST_RECIPE
    addls r5,ip,#3
    b hp_after_initial
#endif

#ifdef R707_PACKED
/* HP's JPEG path starts with an empty IFD0 in a little-endian APP1.
 * Use one entry and place its ASCII value in the final 24 reserved bytes.
 * Make, MakerNote, thumbnail and APP7 data keep their original offsets. */
exif_name:
    ldr r9,[sp,#12]
    cmp r9,#0
    cmpeq r4,#16
    cmpeq r5,#380
    cmpeq r1,#0
    bne 2f
    ldr r0,=saved
    ldrb r0,[r0]
    cmp r0,#LAST_COLOR_ROW
    bhi 2f
    ldr r2,=color_rows
    ldr r2,[r2,r0,lsl #2]
    add r3,r6,#16
    add r3,r3,r5
    sub r3,r3,#24
    mov r1,#0
1:  ldrh r0,[r2],#2
    strb r0,[r3,r1]
    add r1,r1,#1
    cmp r0,#0
    bne 1b
    /* Byte stores also work with unaligned output buffers. */
    add r3,r6,#32
    mov r2,#11
3:  strb r0,[r3,r2]
    subs r2,r2,#1
    bpl 3b
    mov r0,#14
    strb r0,[r3]
    mov r9,#1
    strb r9,[r3,#1]
    mov r0,#2
    strb r0,[r3,#2]
    strb r1,[r3,#4]
    mov r0,#94
    strb r0,[r3,#8]
    strb r9,[r3,#9]
    add r4,r4,#12
2:  bx lr

/* Use HP's existing RAW setting in RAM, also initialized by ENRAW.XYZ. */
quality_initial:
    ldrh r5,[r0]
    ldr r0,=hp_raw_flag
    ldr r0,[r0]
    cmp r0,#1
    moveq r5,#6
    bx lr

/* Preserve native preset indices 0..5. Row 6 uses HP's top 5MP preset.
 * Help is checked by HP before reaching the setting dispatch. */
quality_commit:
    ldrh r2,[r4,#0xa4]
    cmp r2,#6
    bxhi lr
    moveq r2,#0
    moveq r0,#1
    movne r0,#0
    push {r0-r3,r12,lr}
    bl hp_raw_mode
    pop {r0-r3,r12,pc}

/* Reuse the outgoing resource call's dead argument word at sp. Move
 * six pointers down one slot. Keep localized Custom and Help intact. */
quality_rows:
    mov r3,#0
4:  ldr r12,[r1,r3]
    str r12,[sp,r3]
    add r3,r3,#4
    cmp r3,#24
    blo 4b
    adr r1,raw_label
    str r1,[sp,#24]
    str r0,[sp,#28]
    mov r1,sp
    bx lr
raw_label:
    .short '5','M','P',' ','R','A','W',' ','+',' ','J','P','E','G',0
    .balign 4
    .ltorg
#endif

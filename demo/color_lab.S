/* Local application only. Keep the two original mapped segments contiguous.
 * These imports rely on the exact build checked by link_color.py. */
.syntax unified
.arm
#ifdef R707_PACKED
.section .head,"ax",%progbits
.incbin "build/camera-private.bin", 0, (0x9ee88-0x2984)
.section .camera,"ax",%progbits
/* Share the four previous descriptors, including their original pointers. */
.incbin "build/camera-private.bin", (0x9f6cc-0x2984), (0x1603a8-0x9f6cc)
.incbin "build/camera-private.bin", (0x160368-0x2984), 64
.incbin "build/camera-private.bin", (0x1603e8-0x2984), (0x219978-0x1603e8)
#else
.section .camera,"ax",%progbits
.incbin "build/camera-private.bin", 0, (0x219978-0x2984)
#endif
    b finish_setup
#ifdef R707_PACKED
.incbin "build/camera-private.bin", (0x21997c-0x2984), (0x259d84-0x21997c)
    b initial_row
.incbin "build/camera-private.bin", (0x259d88-0x2984), (0x25b398-0x259d88)
#else
.incbin "build/camera-private.bin", (0x21997c-0x2984), (0x25b398-0x21997c)
#endif
    bl selected_row
#ifdef R707_PACKED
.incbin "build/camera-private.bin", (0x25b39c-0x2984), (0x25c7c8-0x25b39c)
    bl preview_row
.incbin "build/camera-private.bin", (0x25c7cc-0x2984), (0x2845b4-0x25c7cc)
#else
.incbin "build/camera-private.bin", (0x25b39c-0x2984), (0x2845b4-0x25b39c)
#endif
    bl color_list
.incbin "build/camera-private.bin", (0x2845b8-0x2984)

.text
finish_setup:
    push {r0,lr}
    mov r0,r7
    bl color_finish
    pop {r0,lr}
    ldmdb fp, {r1,r2,r4,r5,r6,r7,r8,r9,r10,fp,sp,pc}

selected_row:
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

#ifdef R707_PACKED
/* Color hover and restore share this site. The original handler has
 * already shifted the index left by 16. Only HP values 0..2 are valid.
 * Keep the saved Film choice and RAW flag untouched while browsing. */
preview_row:
    lsr r2,r2,#16
    cmp r2,#2
    movhi r2,#0
    bx lr

/* HP also uses r5 after constructing the list, when it sets the focus. */
initial_row:
    push {r0,r1,r2,r3,r12,lr}
    mov r12,sp
    bic sp,sp,#7
    push {r4,r12}
    ldrh r0,[r0]
    bl color_initial
    mov r5,r0
    pop {r4,r12}
    mov sp,r12
    pop {r0,r1,r2,r3,r12,lr}
    b hp_after_initial
#endif

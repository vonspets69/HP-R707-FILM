/* Local application only. Keep the two original mapped segments contiguous.
 * These imports rely on the exact build checked by link_color.py. */
.syntax unified
.arm
.section .camera,"ax",%progbits
.incbin "build/camera-private.bin", 0, (0x219978-0x2984)
    b finish_setup
.incbin "build/camera-private.bin", (0x21997c-0x2984), (0x25b398-0x21997c)
    bl selected_row
.incbin "build/camera-private.bin", (0x25b39c-0x2984), (0x2845b4-0x25b39c)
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

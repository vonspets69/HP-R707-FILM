/* ARM9 frame-local variant of film_apply_tables. Identical results to the
 * v4 integer model, checked against its serialized ARM code. All three HP
 * paths have finished reading local matrix/tint temporaries here. Use only
 * sp+0x24..0x67, without moving sp or allocating shared scratch RAM.
 * r0 = curves, r1 = matrix, r2 = HP native effect. */
color_finish:
    cmp r2,#0
    bxne lr
    ldr r2,=saved
    ldrb r2,[r2]
    subs r2,r2,#3
    cmp r2,#LAST_RECIPE
    bxhi lr
    ldrh r3,[r0,#-2]
    cmp r3,#1
    bxhi lr
    add ip,sp,#0x24
    stm ip,{r4-r11,lr}
    ldr ip,=palettes
    add r2,r2,r2,lsl #2
    add r2,ip,r2,lsl #3

    /* Validate input and staged matrix before changing the setup. */
    mov r4,r0
    cmp r3,#0
    moveq r5,#3
    movne r5,#1
.Lvalidate:
    mov r6,#129
.Lword:
    ldrh r7,[r4],#2
    cmp r7,#4096
    bhs .Lreturn
    subs r6,r6,#1
    bne .Lword
    add r4,r4,#2
    subs r5,r5,#1
    bne .Lvalidate

    /* Round each signed row to Q10, add residual to the largest
     * coefficient. For n <= 1,300,000, high(n*ceil(2^32/1000))
     * is exact. The largest source coefficient is positive. */
    add r4,sp,#0x48
    add r5,sp,#0x5c
    ldr r6,=0x418938
.Lrow:
    mov r7,#0
    mov r8,#1024
    mov r9,#0
    mov r10,#0
.Lquant:
    ldrsh r11,[r2],#2
    cmp r11,r9
    movgt r9,r11
    movgt r10,r7
    cmp r11,#0
    rsblt ip,r11,#0
    movge ip,r11
    mov ip,ip,lsl #10
    add ip,ip,#500
    umull lr,r11,ip,r6
    rsblt r11,r11,#0
    sub r8,r8,r11
    str r11,[r5,r7]
    add r7,r7,#4
    cmp r7,#12
    blo .Lquant
    ldr r7,[r5,r10]
    add r7,r7,r8
    str r7,[r5,r10]
    ldm r5,{r7,r8,r9}
    mov r10,r1
.Lcolumn:
    ldrsh ip,[r10]
    mul r11,ip,r7
    ldrsh ip,[r10,#6]
    mla r11,ip,r8,r11
    ldrsh ip,[r10,#12]
    mla r11,ip,r9,r11
    asr r11,r11,#10
    lsl ip,r11,#16
    cmp r11,ip,asr #16
    bne .Lreturn
    strh r11,[r4],#2
    add r10,r10,#2
    sub ip,r10,r1
    cmp ip,#6
    blo .Lcolumn
    sub ip,r4,sp
    cmp ip,#0x5a
    blo .Lrow
    add r4,sp,#0x48
    mov r5,#9
.Lpublish:
    ldrh ip,[r4],#2
    strh ip,[r1],#2
    subs r5,r5,#1
    bne .Lpublish

    /* Convert from blue to red so a shared input survives. Each
     * interval has width 32, 64 or 31, scaled by 4095. The final
     * two reciprocal products are exact on their bounded numerators. */
    add r2,r2,#14
    add r4,r0,#520
    ldr r10,=0x08421085
    ldr r11,=0x01010102
    ldr lr,=4095
.Lchannel:
    cmp r3,#0
    moveq r5,r4
    movne r5,r0
    mov r6,#0
.Lnode:
    ldrh r7,[r5,r6]
    rsb r7,r7,r7,lsl #8
    mov r8,#0
.Linterval:
    sub ip,r8,#2
    cmp ip,#1
    movls r9,#6
    movhi r9,#5
    cmp r8,#5
    beq .Lstep
    cmp r7,lr,lsl r9
    subhi r7,r7,lr,lsl r9
    addhi r8,r8,#1
    bhi .Linterval
.Lstep:
    ldrb r1,[r2,r8]
    add ip,r2,r8
    ldrb ip,[ip,#1]
    sub ip,ip,r1
    mul r1,lr,r1
    mul r7,ip,r7
    cmp r8,#5
    addeq r7,r7,#15
    umulleq ip,r8,r7,r10
    movne ip,#1
    subne r9,r9,#1
    addne r7,r7,ip,lsl r9
    addne r9,r9,#1
    lsrne r8,r7,r9
    add r1,r1,r8
    add r1,r1,#127
    umull ip,r8,r1,r11
    strh r8,[r4,r6]
    add r6,r6,#2
    cmp r6,#256
    bls .Lnode
    sub r2,r2,#7
    sub r4,r4,#260
    cmp r4,r0
    bhs .Lchannel
    mov r1,#0
    strh r1,[r0,#-2]
.Lreturn:
    add ip,sp,#0x24
    ldm ip,{r4-r11,pc}
    .ltorg

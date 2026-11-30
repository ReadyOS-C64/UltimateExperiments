; @@Name is private to one expansion. Remember an original token span
; and its frame scope, then write a stable assembler identifier.
!zone macro_at_token
macro_at_token:
    jsr macro_step
    cmp #'@'
    beq .local
    lda #'@'
    jmp macro_payload_put
.local:
    ldx macro_depth
    bne +
    jmp macro_syntax
+   lda macro_frame_scope-1,x
    sta .scope
    jsr macro_step
    lda macro_input
    sta .token
    lda macro_input+1
    sta .token+1
    jsr macro_token
    lda macro_name
    bne +
    jmp macro_syntax
+   ldx #7
-   lda macro_name,x
    sta .name,x
    dex
    bpl -
    lda macro_input
    sta .resume
    lda macro_input+1
    sta .resume+1
    lda #0
    sta .index
.find:
    ldx .index
    cpx macro_local_count
    beq .new
    lda macro_local_scope,x
    cmp .scope
    bne .next
    lda macro_local_lo,x
    sta macro_input
    lda macro_local_hi,x
    sta macro_input+1
    jsr macro_token
    ldx #7
-   lda macro_name,x
    cmp .name,x
    bne .next
    dex
    bpl -
    bmi .write
.next:
    inc .index
    bne .find
.new:
    cpx #asm_max_labels
    bcc +
    jmp macro_overflow
+   lda .scope
    sta macro_local_scope,x
    lda .token
    sta macro_local_lo,x
    lda .token+1
    sta macro_local_hi,x
    inc macro_local_count
.write:
    lda .resume
    sta macro_input
    lda .resume+1
    sta macro_input+1
    lda #'_'
    jsr macro_payload_put
    lda #'_'
    jsr macro_payload_put
    lda .index
    lsr
    lsr
    lsr
    lsr
    jsr .digit
    lda .index
    and #$0f
.digit:
    cmp #10
    bcc +
    adc #'a'-11
    bne ++
+   adc #'0'
++  jmp macro_payload_put
.scope: !byte 0
.index: !byte 0
.token: !word 0
.resume: !word 0
.name: !fill 8,0

; Two leading underscores identify generated names. An underscore
; inside an authored identifier or character literal remains ordinary.
macro_authored_underscore:
    lda macro_input
    bne +
    dec macro_input+1
+   dec macro_input
    jsr macro_read
    cmp #'A'
    bcc +
    cmp #'Z'+1
    bcs +
    ora #$20
+   jsr is_name
    php
    jsr macro_step
    lda #'_'
    jsr macro_payload_put
    jsr macro_step
    plp
    bcs .done
    cmp #'_'
    bne .done
    jmp macro_syntax
.done:
    rts

macro_next_scope: !byte 0
macro_local_count: !byte 0

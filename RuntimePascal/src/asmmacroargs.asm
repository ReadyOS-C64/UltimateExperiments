; Frame X is about to expand definition Y. Store resolved argument text
; in its own fixed slices, so forwarding can read the still-active frame.
!zone macro_collect_arguments
macro_collect_arguments:
    lda macro_catalog_arity,y
    sta .remaining
    bne +
    jmp macro_finish_line
+   lda macro_arg_frame_offsets,x
    sta .index
    jsr macro_redirect_argument
    lda #>macro_arguments
    sta macro_arg_write+2
.argument:
    jsr macro_space
    cmp #','
    bne .bad
    jsr macro_step
    jsr macro_space
    ldx .index
    lda macro_arg_offsets,x
    sta macro_arg_write+1
    sta .terminate+1
    lda #0
    sta macro_arg_length
    sta .nesting
.read:
    jsr macro_read
    beq .end_argument
    cmp #13
    beq .end_argument
    cmp #10
    beq .end_argument
    cmp #';'
    beq .end_argument
    cmp #','
    bne .parentheses
    ldx .nesting
    beq .end_argument
    bne .copy
.parentheses:
    cmp #'('
    beq .open
    cmp #'['
    beq .open
    cmp #')'
    beq .close
    cmp #']'
    bne .copy
.close:
    dec .nesting
    bmi .bad
    bpl .copy
.open:
    inc .nesting
.copy:
    jsr macro_copy_token_byte
    jmp .read
.end_argument:
    lda .nesting
    bne .bad
    ldx macro_arg_length
    beq .bad
    lda #0
.terminate:
    sta macro_arguments,x
    inc .index
    dec .remaining
    bne .argument
    jsr macro_redirect_output
    jmp macro_finish_line
.bad:
    jmp macro_syntax
.remaining: !byte 0
.index: !byte 0
.nesting: !byte 0

macro_arg_put:
    ldx macro_arg_length
    cpx #macro_argument_bytes-1
    bcc +
    jmp macro_overflow
+
macro_arg_write:
    sta macro_arguments,x
    inc macro_arg_length
    rts
macro_arg_length: !byte 0

macro_arg_frame_offsets:
!for frame, 0, macro_limit_depth-1 {
    !byte frame*macro_max_arguments
}
macro_arg_offsets:
!for slot, 0, macro_limit_depth*macro_max_arguments-1 {
    !byte slot*macro_argument_bytes
}
!if macro_limit_depth*macro_max_arguments*macro_argument_bytes > $100 { !error "argument slices cross their indexed page" }

; A quoted assembly character has exactly one data byte and a closing
; apostrophe. Keep directives, delimiters and placeholders out of it.
!zone macro_copy_token_byte
macro_copy_token_byte:
    cmp #92
    beq .parameter
    cmp #39
    beq .literal
    cmp #'@'
    bne +
    jmp macro_at_token
+   cmp #'_'
    bne +
    jmp macro_authored_underscore
+   jsr macro_payload_put
    jmp macro_step
.literal:
    jsr macro_payload_put
    jsr macro_step
    beq .bad
    cmp #13
    beq .bad
    cmp #10
    beq .bad
    jsr macro_payload_put
    jsr macro_step
    cmp #39
    bne .bad
    jsr macro_payload_put
    jmp macro_step
.parameter:
    ldx macro_depth
    beq .bad
    dex
    jsr macro_step
    sec
    sbc #'1'
    ldy macro_frame_definition,x
    cmp macro_catalog_arity,y
    bcs .bad
    clc
    adc macro_arg_frame_offsets,x
    tax
    ldy macro_arg_offsets,x
.next:
    lda macro_arguments,y
    beq .consumed
    sty .resume+1
    jsr macro_payload_put
.resume:
    ldy #0
    iny
    bne .next
.consumed:
    jmp macro_step
.bad:
    jmp macro_syntax

macro_redirect_argument:
    lda #<macro_arg_put
    sta macro_payload_put+1
    lda #>macro_arg_put
    sta macro_payload_put+2
    rts

macro_redirect_output:
    lda #<macro_put
    sta macro_payload_put+1
    lda #>macro_put
    sta macro_payload_put+2
    rts

macro_payload_put:
    jmp macro_put

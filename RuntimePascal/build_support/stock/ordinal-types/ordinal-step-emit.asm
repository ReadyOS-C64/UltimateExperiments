; A names the operand's ordinal descriptor, or zero for a plain scalar.
; X is zero for Succ and one for Pred. Y is the native output cursor.
; The child's value is already in A/X in the generated program.
!zone emit_ordinal_step
emit_ordinal_step:
    stx .descending
    tax
    beq .scalar
    jsr emit_ordinal_open_data
    !for .offset, 0, 3 {
        lda ordinal_buffer+ordinal_lower+.offset,x
        sta .bounds+.offset
    }
    jsr emit_ordinal_close_data
    jmp .trim
.scalar:
    lda #0
    sta .lower
    sta .lower+1
    ldx #0
    lda emit_type
    cmp #type_word
    bne +
    dex
+   stx .upper+1
    lda #$ff
    sta .upper
.trim:
    lda .descending
    bne .predecessor
    lda .upper
    bne .subtract
    lda .upper+1
    beq .empty
    dec .upper+1
.subtract:
    dec .upper
    jmp .guard
.predecessor:
    inc .lower
    bne .guard
    inc .lower+1
    bne .guard
    ; A reversed interval rejects every input, including a one-member
    ; enum at zero and a one-value subrange at the top of a word.
.empty:
    lda #1
    sta .lower
    lda #0
    sta .upper
    sta .upper+1
.guard:
    lda emit_type
    cmp #type_word
    beq +
    lda #$a2                    ; zero extend the incoming byte
    jsr put
    lda #0
    jsr put
+   lda #object_ordinal_guard
    jsr require_control_version
    lda #$20
    jsr put
    lda #rel_ordinal_guard
    jsr record_operand
    lda #0
    jsr put_word
    !for .offset, 0, 3 {
        lda .bounds+.offset
        jsr put
    }

    ; Select the native arithmetic only when the original value can
    ; move in the requested direction without leaving the type.
    ldx #0
.emit_branch:
    lda .branch,x
    jsr put
    inx
    cpx #.branch_end-.branch
    bne .emit_branch
    lda #3                      ; byte arithmetic length
    ldx emit_type
    cpx #type_word
    bne +
    lda #9                      ; word arithmetic length
+   jsr put
    ldx .descending
    lda .carry,x
    jsr put
    lda .arithmetic,x
    jsr put
    lda #1
    jsr put
    lda emit_type
    cmp #type_word
    beq .word
    rts
.word:
    lda #$48                    ; PHA, TXA, ADC/SBC #0, TAX, PLA
    jsr put
    lda #$8a
    jsr put
    lda .arithmetic,x
    jsr put
    lda #0
    jsr put
    lda #$aa
    jsr put
    lda #$68
    jmp put

.branch: !byte $90,5,$a9,0,$aa,$f0
.branch_end:
.carry: !byte $18,$38
.arithmetic: !byte $69,$e9
.descending: !byte 0
.bounds:
.lower: !word 0
.upper: !word 0
end_emit_ordinal_step:

!ifdef term_ordinal_step {
!ifndef ordinal_emit_step_core_only {
; The operand is a native grouped expression. Its descriptor and
; direction occupy the two unused value bytes on the parent term.
!zone emit_ordinal_step_operand
emit_ordinal_step_operand:
    lda term_low,x
    pha
    lda term_high,x
    pha
    jsr emit_group_operand
    pla
    tax
    pla
    jsr emit_ordinal_step
    ldx emit_term_index
    rts
}
}

; A value is absolute or relative to the start of this module. A label
; forces word-width address selection even when its value happens to fit
; in a byte, so a replay cannot change an instruction's layout.
!zone asm_expression
asm_expression:
    lda #0
    sta asm_has_label
    jsr asm_number
    lda asm_value_is_label
    sta asm_fixup
    jsr asm_space
    cmp #'+'
    beq .combine
    cmp #'-'
    bne .result
.combine:
    sta .operator
    lda asm_number_low
    sta .left
    lda asm_number_high
    sta .left+1
    jsr asm_step
    jsr asm_number
    lda asm_fixup
    asl
    ora asm_value_is_label
    ldx .operator
    cpx #'-'
    beq .subtract
    cmp #3
    beq .bad
    sta asm_fixup
    clc
    lda .left
    adc asm_number_low
    sta asm_number_low
    lda .left+1
    adc asm_number_high
    sta asm_number_high
    bcc .result
    bcs .overflow
.subtract:
    cmp #1
    beq .bad
    tax
    and #1
    eor #1
    and asm_fixup
    sta asm_fixup
    lda .left
    sec
    sbc asm_number_low
    sta asm_number_low
    lda .left+1
    sbc asm_number_high
    sta asm_number_high
    bcs .result
    cpx #3                       ; a label difference is a signed word
    beq .result
.overflow:
    lda asm_pass
    bne .bad
    lda asm_has_label
    beq .bad
.result:
    lda asm_fixup
    beq .done
    lda asm_pass
    beq .word
    lda asm_number_low
    cmp asm_image_end
    lda asm_number_high
    sbc asm_image_end+1
    bcs .bad
.word:
    lda #rel_image_word
    sta asm_fixup
.done:
    rts
.bad:
    jmp asm_syntax
.left: !word 0
.operator: !byte 0

!zone asm_byte_expression
asm_byte_expression:
    jsr asm_space
    cmp #'<'
    beq .select
    cmp #'>'
    beq .select
    lda #0
    beq .save
.select:
    pha
    jsr asm_step
    pla
.save:
    sta .selector
    jsr asm_expression
    lda .selector
    beq .single
    cmp #'<'
    beq .low
    lda asm_number_high
    sta asm_number_low
    lda asm_fixup
    beq .low
    lda #rel_image_high
    bne .sliced
.low:
    lda #0
.sliced:
    sta asm_fixup
    lda #0
    sta asm_number_high
    rts
.single:
    lda asm_number_high
    ora asm_fixup
    beq .done
    jmp asm_syntax
.done:
    rts
.selector: !byte 0

asm_fixup: !byte 0
asm_has_label: !byte 0
asm_value_is_label: !byte 0
asm_image_end: !word 0

; Ambiguous or missing declarations still use source diagnostics.
asm_near_route:
    ldx var_count
    bne +
    jmp asm_syntax
+   jmp abi_near_operand

; A is the REU page and Y is the CPU page. The host snapshot's source
; pages are idle until the app returns to the launcher.
macro_page_dma:
    jsr source_reu_setup
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    sty dma_c64+1
    inc dma_len+1
    rts

asm_put:
    ldy scratch_offset
    jsr put
    sty scratch_offset
    rts


; Routine addresses are explicit word-data entries. Direct routine
; calls use the checked local ABI and its call-graph edges.
asm_word_value:
    jsr asm_space
    cmp #'&'
    beq +
    jmp asm_expression
+   jsr asm_require_layout
    jsr asm_layout_routine_value
    lda #rel_image_word
    sta asm_fixup
    rts

abi_mark_live_variable:
    lda slot_bits,x
    ora abi_live_variables
    sta abi_live_variables
    rts

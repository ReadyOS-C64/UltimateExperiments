!zone emit_arithmetic
arithmetic_near:
    lda term_low,x
    asl
    sta emitted_variable
    jsr emit_operand_carry
    jsr .operand
    lda emit_type
    cmp #type_word
    bne .done
    jsr save_low
    inc emitted_variable
    jsr .operand
    jmp finish_high
.operand:
    lda #$6d                     ; ADC or SBC absolute
    ora operand_sign
    jmp near_operand
.done:
    rts

emit_operand_carry:
    lda operand_sign
    bmi +
    lda #$18                     ; CLC for addition
    jmp put
+   lda emit_arithmetic_version
    bne +
    lda #object_subtraction
    sta emit_arithmetic_version
+
    lda #$38                     ; SEC for subtraction
    jmp put

; emit_term_index and X advance across the factor indexes.
; Each multiply consumes the two-byte left operand from the target stack.
!zone emit_product
emit_product:
    lda term_products,x
    pha
    jsr load_term
.next:
    pla
    sta product_end
    cpx product_end
    beq .done
    pha
    lda term_flags,x
    and #term_operator_mask
    lsr
    ora #rel_multiply
    pha
    lda #$48                    ; push left low
    jsr put
    lda emit_type
    cmp #type_word
    beq .word
    lda #$a9                    ; pad the left byte with zero
    jsr put
    lda #0
    jsr put
    jmp .push
.word:
    lda #$8a                    ; TXA
    jsr put
.push:
    lda #$48
    jsr put
    inc expression_stack
    inc expression_stack
    jsr load_term
    dec expression_stack
    dec expression_stack
    lda emit_type
    cmp #type_word
    beq .call
    lda #$a2                    ; zero-extend the right byte
    jsr put
    lda #0
    jsr put
.call:
    pla
    pha
    cmp #rel_multiply
    bne .division
    lda emit_arithmetic_version
    cmp #object_division
    bcs .emit
    lda #object_multiply
    bne .version
.division:
    lda #object_division
.version:
    sta emit_arithmetic_version
.emit:
    lda #$20
    jsr put
    pla
    jsr record_operand
    lda #0
    jsr put_word
    jmp .next
.done:
    rts

product_end: !byte 0

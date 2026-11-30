; Traverse a body's 5-byte logical records. Output addresses are filled
; before emitting each statement and resolved after the last reachable body.
!zone emit_body_statements
emit_body_statements:
    lda body_stmt_end,x
    sta emit_stmt_end
    lda body_stmts,x
    sta emit_stmt
.next:
    ldx emit_stmt
    cpx emit_stmt_end
    beq .done
    tya
    sta statement_code,x
    lda code_page
    sta statement_code_page,x
    lda statement_kind,x
    cmp #stmt_assign
    beq .assign
    cmp #stmt_result
    beq .result
    cmp #stmt_return
    beq .exit
    cmp #stmt_call
    beq .call
    cmp #stmt_jump
    beq .branch
    jsr emit_condition
.branch:
    jsr emit_branch
    jmp .advance
.assign:
    lda statement_target,x
    bmi .local
    tax
    lda var_kinds,x
    jsr assignment_storage_type
    sta emit_type
    jsr emit_increment
    bcc .advance
    jsr emit_statement_expression
    ldx emit_stmt
    lda statement_target,x
    clc
    adc #1
    jsr store_variable
    jmp .advance
.local:
    jsr emit_local_assignment
    jmp .advance
.call:
    jsr use_procedures
    lda #type_procedure
    sta emit_type
    jsr emit_statement_expression
    jmp .advance
.result:
    lda result_type
    sta emit_type
    jsr emit_statement_expression
.advance:
    inc emit_stmt
    bne .next
.done:
    rts
.exit:
    jsr emit_routine_return
    jmp .advance

emit_statement_expression:
    ldx emit_stmt
    lda statement_end,x
    sta expr_end
    lda statement_first,x
    jmp emit_expression

!zone emit_condition
emit_condition:
    ldx emit_stmt
    lda statement_kind,x
    bmi .word
    lda #type_byte
    bne .type
.word:
    lda #type_word
.type:
    sta emit_type
    lda statement_kind,x
    and #stmt_for
    beq +
    lda statement_mid,x
    jmp emit_for_compare
+   lda statement_mid,x
    sta expr_end
    lda statement_first,x
    jsr emit_expression
    ldx emit_stmt
    lda statement_mid,x
    clc
    adc #1
    cmp statement_end,x
    bne .general
    lda statement_mid,x
    tax
    lda term_kind,x
    bne .general
    jmp compare_literal
.general:
    lda #$48                     ; PHA left low
    jsr put
    lda emit_type
    cmp #type_word
    bne +
    lda #$8a                     ; TXA / PHA left high
    jsr put
    lda #$48
    jsr put
+   lda emit_type
    sta outer_stack
    ldx emit_stmt
    lda statement_end,x
    sta expr_end
    lda statement_mid,x
    jsr emit_expression
    lda #0
    sta outer_stack
    lda #$8d                     ; STA right low
    jsr local_operand
    lda emit_type
    cmp #type_word
    bne .low
    lda #$8e                     ; STX right high
    jsr local_high
    lda #$68                     ; PLA / TAX left high
    jsr put
    lda #$aa
    jsr put
.low:
    lda #$68                     ; PLA left low
    jsr put
    lda emit_type
    cmp #type_word
    bne .compare_low
    lda #$ec                     ; CPX right high
    jsr local_high
    lda #$d0                     ; BNE over the low-byte CMP
    jsr put
    lda #3
    jsr put
.compare_low:
    lda #$cd                     ; CMP right low
    jmp local_operand

!zone compare_literal
compare_literal:
    lda emit_type
    cmp #type_word
    bne .low
    lda #$e0                     ; CPX #high
    jsr put
    lda term_high,x
    jsr put
    lda #$d0                     ; BNE over the low-byte CMP
    jsr put
    lda #2
    jsr put
.low:
    lda #$c9                     ; CMP #low
    jsr put
    lda term_low,x
    jmp put

; Match v := v + 1. Use the storage class and width to select the sequence.
!zone emit_increment
emit_increment:
    ldx emit_stmt
    lda statement_first,x
    clc
    adc #2
    cmp statement_end,x
    beq +
    sec
    rts
+   lda statement_target,x
    pha
    lda statement_first,x
    tax
    lda term_kind,x
    cmp #term_variable
    beq +
    pla
    sec
    rts
+
    pla
    cmp term_low,x
    bne .miss
    lda term_kind+1,x
    bne .miss
    lda term_high+1,x
    bne .miss
    lda term_low+1,x
    cmp #1
    bne .miss
    lda term_low,x
    asl
    sta emitted_variable
    lsr
    tax
    lda var_kinds,x
    and #var_external
    bne .miss
    lda var_kinds,x
    bmi .far
    lda #$ee                     ; INC absolute
    jsr put
    lda emit_type
    cmp #type_word
    bne .byte
    lda #rel_word_inc
    jsr record_operand
    lda emitted_variable
    jsr put_word
    lda #$d0                     ; BNE skips increment of high byte
    jsr put
    lda #3
    jsr put
    lda #$ee
    jsr put
    lda #0
    jsr put_word
    clc
    rts
.byte:
    lda #rel_near_var
    jsr record_operand
    lda emitted_variable
    jsr put_word
    clc
    rts
.far:
    lda emit_type
    cmp #type_word
    beq .far_word
    lda #rel_far_byte_inc
    bne .far_emit
.far_word:
    lda #rel_far_word_inc
.far_emit:
    jsr far_operand
    lda magic+2
    cmp #object_far_increment
    bcs +
    lda #object_far_increment
    sta magic+2
+
    clc
    rts
.miss:
    sec
    rts

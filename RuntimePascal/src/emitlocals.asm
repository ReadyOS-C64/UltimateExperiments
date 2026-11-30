; Each local gets a low and high byte on the hardware stack.
!zone emit_routine_enter
emit_routine_enter:
    lda emit_local_count
    beq .done
    asl
    sta argument_stack
    lda #object_routine_locals
    jsr require_control_version
    lda #$20                       ; JSR stack guard / BCS +1 / RTS
    jsr put
    lda #rel_stack_guard
    jsr record_operand
    lda #0
    jsr put_word
    lda #$b0
    jsr put
    lda #1
    jsr put
    lda #$60
    jsr put
    lda body_index
    asl
    asl
    asl
    asl
    tax
    lda body_local_initials,x
.load:
    pha
    lda #$a9
    jsr put
    pla
    jsr put
.push:
    lda #$48
    jsr put
    inx
    dec argument_stack
    beq .done
    lda body_local_initials,x
    cmp body_local_initials-1,x
    bne .load
    beq .push
.done:
    rts

!zone emit_routine_return
emit_routine_return:
    ldx emit_local_count
    beq .rts
    lda result_type
    cmp #type_procedure
    beq .adjust
    lda #$a8                       ; TAY / TXA preserve the result
    jsr put
    lda #$8a
    jsr put
.adjust:
    lda #$ba                       ; TSX
    jsr put
.next:
    lda #$e8                       ; skip each local word
    jsr put
    jsr put
    dex
    bne .next
    lda #$9a                       ; TXS
    jsr put
    lda result_type
    cmp #type_procedure
    beq .rts
    lda #$aa                       ; TAX / TYA restore the result
    jsr put
    lda #$98
    jsr put
.rts:
    lda #$60
    jmp put

!zone emit_local_assignment
emit_local_assignment:
    and #local_word_tag
    beq .byte
    lda #type_word
    bne .width
.byte:
    lda #type_byte
.width:
    sta emit_type
    jsr emit_statement_expression
    ldx emit_stmt
    lda #2                         ; one PHA, then the low byte instead of high
    sta argument_stack
    lda statement_target,x
emit_frame_store:
    jsr parameter_stack_offset
    lda #$48                       ; PHA preserves low while indexing the stack
    jsr put
    lda emit_type
    cmp #type_word
    bne .index
    lda #$8a                       ; TXA / TAY preserves high
    jsr put
    lda #$a8
    jsr put
.index:
    jsr emit_stack_index
    lda #$68                       ; PLA / STA $0100,X
    jsr put
    lda #$9d
    jsr stack_operand
    lda emit_type
    cmp #type_word
    bne .done
    lda #$ca                       ; DEX / TYA / STA $0100,X
    jsr put
    lda #$98
    jsr put
    lda #$9d
    jmp stack_operand
.done:
    rts

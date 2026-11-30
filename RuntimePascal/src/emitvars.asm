; A near variable uses direct absolute loads/stores. A far variable uses
; LDY #slot-offset followed by a relocated call to the corresponding helper.
!zone emit_variables
load_variable:
    lda term_high,x
    beq +
    jmp emit_pointer_address
+ 
    lda term_low,x
load_variable_id:
    stx variable_saved_x
    tax
    asl
    sta emitted_variable
    lda var_kinds,x
    and #var_external
    bne .external
    lda var_kinds,x
    bmi .far
    ldx variable_saved_x
    lda #$ad                     ; LDA abs
    jsr near_operand
    lda emit_type
    cmp #type_word
    beq +
    rts
+   inc emitted_variable
    lda #$ae                     ; LDX abs
    jmp near_operand
.external:
    lda #0
    jmp emit_external_variable
.far:
    ldx variable_saved_x
    lda #rel_far_read
    jmp far_operand

!zone store_variable
store_variable:
    stx variable_saved_x
    tax
    dex
    txa
    asl
    sta emitted_variable
    lda var_kinds,x
    and #var_external
    bne .external
    lda var_kinds,x
    bmi .far
    ldx variable_saved_x
    lda #$8d                     ; STA abs
    jsr near_operand
    lda emit_type
    cmp #type_word
    bne load_variable_done
    inc emitted_variable
    lda #$8e                     ; STX abs
    jmp near_operand
.external:
    lda #$48                     ; push low, then high (zero for byte)
    jsr put
    lda emit_type
    cmp #type_word
    beq .word
    lda #$a9
    jsr put
    lda #0
    jsr put
    jmp .push_high
.word:
    lda #$8a
    jsr put
.push_high:
    lda #$48
    jsr put
    lda #4
    jsr emit_external_variable
    lda #$ba                     ; TSX / INX / INX / TXS
    jsr put
    lda #$e8
    jsr put
    jsr put
    lda #$9a
    jmp put
.far:
    ldx variable_saved_x
    lda emit_type
    cmp #type_word
    beq +
    lda #$a2                     ; LDX #0 for a byte write
    jsr put
    lda #0
    jsr put
+   lda #rel_far_write
    bne far_operand

load_variable_done:
    rts

near_operand:
    jsr put
    lda #rel_near_var
    jsr record_operand
    lda emitted_variable
    jmp put_word
far_operand:
    pha
    lda #$a0                     ; LDY #offset
    jsr put
    lda #0                       ; canonical immediate is filled by linker
    jsr put
    lda #$20                     ; JSR helper
    jsr put
    pla
    jsr record_operand
    lda emitted_variable
    jmp put_word


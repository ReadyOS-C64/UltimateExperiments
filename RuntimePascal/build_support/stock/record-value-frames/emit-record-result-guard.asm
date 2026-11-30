; A failed guard unwinds both the active routine and its pending operands.
; The packed epilogue already drops a variable byte count before RTS.
!zone emit_pascal_record_guard
emit_pascal_record_guard:
    txa
    pha
    lda #object_routine_locals
    jsr require_control_version
    lda #$20
    jsr put
    lda #rel_stack_guard
    jsr record_operand
    lda #0
    jsr put_word
    lda #$b0
    jsr put
    lda emit_packed_frame_bytes
    pha
    clc
    adc outer_stack
    sta emit_packed_frame_bytes
    lda #packed_frame_epilogue_bytes
    ldx emit_packed_frame_bytes
    bne .skip
    lda #1                       ; RTS alone for a frameless routine
    ldx emit_local_count
    beq .skip
    lda result_type
    beq +
    inx                          ; the scalar result epilogue adds four bytes
    inx
+
    txa
    asl
    adc #3
.skip:
    jsr put
    jsr emit_selected_frame_return
    pla
    sta emit_packed_frame_bytes
    pla
    tax
    rts

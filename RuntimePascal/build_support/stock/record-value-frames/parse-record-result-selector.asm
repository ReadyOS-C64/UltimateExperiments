; X identifies a routine known to return a Record value. The source
; cursor follows the routine name, and the scalar term is reserved.
!zone parse_temporary_record_selector
parse_temporary_record_selector:
    txa
    pha
    lda actual_signature
    pha
    jsr .describe
    tay
    tsx
    lda $0102,x
    sta record_result_call_row+1
    jsr append_parsed_record_result_snapshot
    pla
    sta actual_signature
    pla
    tax
    jsr .describe
    lda aux
    pha
!if hosted {
    jsr select_scalar_record_path
} else {
    jsr resolve_record_field
}
    jsr require_operand_type
    pla
    ldy record_offset
    jsr frame_record_ordinal
    stx value
    lda #0
    sta value+1
    lda #term_temporary_record_selector
    rts

.describe:
    jsr record_result_identity
    sta array_lower
    lda declaration_shapes+1,y
    sta array_lower+1
    jmp describe_frame_record

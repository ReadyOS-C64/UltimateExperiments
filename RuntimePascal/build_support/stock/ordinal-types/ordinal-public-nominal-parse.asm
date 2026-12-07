; The typed argument bridge supplies a resolved enum root. Consume it
; before parsing so any nested call starts with independent state.
!zone parse_public_nominal_actual
parse_public_nominal_actual:
    sta ordinal_assignment_owner
    lda #0
    sta ordinal_public_nominal_actual
    jsr name
    jsr peek
    cmp #'.'
    beq .qualified
    jsr rewind_name
    jmp parse_ordinal_flow_value
.qualified:
    jsr qualified_tail

!zone append_qualified_ordinal_member
append_qualified_ordinal_member:
    lda ordinal_assignment_owner
    clc
    adc #ordinal_enum_names
    tay
    ldx #0
.unit:
    lda ordinal_buffer,y
    cmp import_name,x
    bne .bad
    iny
    inx
    cpx #ordinal_name_bytes
    bcc .unit
    tya
    adc #ordinal_name_bytes-1  ; carry is set by the final CPX
    tay
    lda ordinal_buffer,y
    sta ordinal_length
    iny
    lda #0
    sta value
    sta value+1
.member:
    ldx #0
.match:
    lda ordinal_buffer,y
    cmp ident,x
    bne .skip
    iny
    inx
    cpx #ordinal_name_bytes
    bcc .match
    lda #term_literal
    jmp append_generated_term
.skip:
    iny
    inx
    cpx #ordinal_name_bytes
    bcc .skip
    inc value
    dec ordinal_length
    bne .member
.bad:
    jmp syntax_at_name

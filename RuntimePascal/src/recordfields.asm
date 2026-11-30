; A private record takes precedence over a DLL with the same name.
; The carry is set for the regular qualified-name path.
!zone select_record_field
select_record_field:
    jsr lookup_variable
    bcs .done
    lda var_kinds,x
    and #var_record_array
    cmp #var_record
    bne .qualified
    stx array_reference_id
    jsr lookup_parameter
    bcc .qualified
record_field_from_id:
    +punctuation '.'
    jsr name
    ldx array_reference_id
    lda array_origin_hi,x
    sta array_lower+1
    lda array_origin_lo,x
    tax
resolve_record_field:
    jsr find_record_field
    bcs .unknown
    lda record_names,x
    and #$7f
    sta record_offset
    lda record_names,x
    asl
    lda #type_byte
    bcc +
    asl
+   ldx array_reference_id
    clc
.done:
    rts
.qualified:
    sec
    rts
.unknown:
    jmp syntax_at_name

record_store_statement:
    pha
    lda #stmt_call
    jsr add_statement
    txa
    tay
    pla
    tax
    tya
    pha
    txa
    jsr record_store_term
    pla
    tax
    jsr finish_statement_terms
    lda #stmt_call
    rts


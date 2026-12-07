!zone save_ordinal_array_alias
save_ordinal_array_alias:
    lda declaration_count
    asl
    tax
    cpy #var_array|type_byte
    beq .owned
    cpy #var_array|type_word
    beq .owned
    cpy #var_record_array|type_byte
    bne .clear
    jsr require_numeric_array_axis
.clear:
    lda #0
    beq .save_root
.owned:
    lda ordinal_array_axis
.save_root:
    sta constant_values,x
    txa
    asl
    tay
    ldx #0
.copy_out:
    lda array_lower,x
    sta declaration_shapes,y
    iny
    inx
    cpx #4
    bne .copy_out
    clc
    rts

!zone load_ordinal_array_alias
load_ordinal_array_alias:
    tya
    asl
    asl
    pha
    ; Resolving a Record element may temporarily read two shape rows.
    ; The outer fixed array's domain remains current across that lookup.
    lda declaration_types,y
    cmp #var_record|type_byte
    beq .geometry
    tya
    asl
    tay
    lda constant_values,y
    jsr require_owned_ordinal_array
    sta ordinal_array_axis
.geometry:
    pla
    tay
    ldx #0
.copy_in:
    lda declaration_shapes,y
    sta array_lower,x
    iny
    inx
    cpx #4
    bne .copy_in
    clc
    rts

!zone record_ordinal_unit_arrays
record_ordinal_unit_arrays:
    lda declared_type
    cmp #type_byte
    beq .owned
    cmp #type_word
    beq .owned
    cmp #var_record_array-var_array|type_byte
    bne .clear
    jsr require_numeric_array_axis
.clear:
    lda #0
    beq .save
.owned:
    lda ordinal_array_axis
.save:
    ldx variable_first
.next:
    sta variable_source_lo,x
    inx
    cpx var_count
    bne .next
    clc
    rts

; A non-zero owner is accepted while reading a private named type or
; private unit variable declaration. Other shape consumers are guarded
; until their aggregate description can retain an enum owner.
!zone require_owned_ordinal_array
require_owned_ordinal_array:
    cmp #0
    beq .numeric
    ldx ordinal_array_context
    cpx #2
    bne .bad
    ldx assembly_source
    bne .bad
.numeric:
    rts
.bad:
    jmp syntax_at_name

!zone guard_owned_array_actual
guard_owned_array_actual:
    ldx array_reference_id
    lda variable_source_lo,x
    bne .bad
    lda current_term
    clc
    rts
.bad:
    jmp syntax_at_name

!zone normalize_ordinal_array_geometry
normalize_ordinal_array_geometry:
    lda value
    sec
    sbc array_lower
    sta array_span
    lda value+1
    sbc array_lower+1
    bcc .invalid
    cmp #2
    bcs .invalid
    sta array_span+1
    lda #0
    sec
    sbc array_lower
    sta array_lower
    lda #0
    sbc array_lower+1
    sta array_lower+1
    lda #$80
    clc
    rts
.invalid:
    jmp limit

!zone require_numeric_array_axis
require_numeric_array_axis:
    lda ordinal_array_axis
    bne .bad
    rts
.bad:
    jmp syntax_at_name

!zone record_ordinal_frame_arrays
record_ordinal_frame_arrays:
    sty local_group_type
    tya
    cmp #var_array|type_byte
    beq .owned
    cmp #var_array|type_word
    beq .owned
    lda #0
    beq .save
.owned:
    lda ordinal_array_axis
.save:
    ldx local_group_first
.next:
    sta ordinal_array_frame_axes,x
    inx
    cpx routine_local_count
    bne .next
    lda local_group_type
    clc
    rts

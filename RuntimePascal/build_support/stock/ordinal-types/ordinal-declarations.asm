; Parse-only staged storage. The fixture owns these addresses.
ordinal_descriptor_count = ordinal_parse_work
ordinal_decl_refs = ordinal_descriptor_count+1
ordinal_var_refs = ordinal_decl_refs+max_named_declarations
ordinal_var_type = ordinal_var_refs+max_vars
ordinal_owner_ref = ordinal_var_type+1
ordinal_bound_ref = ordinal_owner_ref+1
ordinal_decl_root = ordinal_bound_ref+1
ordinal_pending_ref = ordinal_decl_root+1
ordinal_pending_length = ordinal_pending_ref+1
ordinal_pending_end = ordinal_pending_length+1

; The scalar storage reader only unwraps these kinds for private unit
; variables. Other scalar, Record, array and callable paths reject them
; until they carry the ordinal descriptor through their own metadata.
ordinal_alias_byte = $c1
ordinal_alias_word = $c2
ordinal_constant_candidate = 1

ordinal_parse_start:
    jsr park_compiler_tables
    lda #0
    ldx #ordinal_var_type-ordinal_parse_work
-   sta ordinal_parse_work,x
    dex
    bpl -
    rts

!zone declare_ordinal_or_ordinary_type
declare_ordinal_or_ordinary_type:
    jsr peek
    cmp #'('
    beq .enum
    jsr is_ordinal_number
    bcc .range
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .range
    pha
!ifdef ordinal_public_names {
    lda ordinal_decl_root
} else {
    lda ordinal_decl_refs,x
}
    ldx declaration_count
    sta ordinal_decl_refs,x
    pla
    jmp finish_named_declaration
.ordinary:
    jsr read_type_declaration
    jmp finish_named_declaration
.enum:
    jmp declare_ordinal_enum
.range:
    jmp declare_ordinal_range

; A successful ordinal type is consumed, and a constant candidate
; stays at its first byte. Keep the caller's original identifier.
!zone scan_ordinal_name
scan_ordinal_name:
    jsr peek
    ora #$20
    jsr is_letter
    bcc .miss
    ldx #7
-   lda ident,x
    pha
    dex
    bpl -
    jsr name
!ifdef ordinal_public_names {
    jsr probe_qualified_ordinal_type
    bcc .restore
}
    jsr lookup_named_declaration
    bcs .rewind
    lda declaration_types,x
    cmp #ordinal_alias_byte
!ifdef ordinal_public_names {
    beq .descriptor
    cmp #ordinal_alias_word
    bne .ordinary
.descriptor:
    ldy ordinal_decl_refs,x
    sty ordinal_decl_root
    bne .restore
.ordinary:
} else {
    beq .restore
    cmp #ordinal_alias_word
    beq .restore
}
    cmp #0
    bne .rewind
    jsr rewind_name
    lda #ordinal_constant_candidate
    bne .restore
.rewind:
    jsr rewind_name
    lda #0
.restore:
    tay
    ldx #0
-   pla
    sta ident,x
    inx
    cpx #8
    bne -
    tya
    beq .miss
    ldx lookup_index
    clc
    rts
.miss:
    sec
    rts

!zone declare_ordinal_enum
declare_ordinal_enum:
    jsr bump
    ldx declaration_count
    inc declaration_count           ; reserve the type's name before its members
    lda #ordinal_alias_byte
    sta declaration_types,x
    lda ordinal_descriptor_count
    clc
    adc #2
    bcc +
    jmp limit
+
    sta ordinal_owner_ref
    sta ordinal_decl_refs,x
    txa
    asl
    asl
    asl
    tay
    ldx #0
.key:
    lda m_unit,x
    sta ordinal_candidate+ordinal_enum_names,x
    lda declaration_names,y
    sta ordinal_candidate+ordinal_enum_names+ordinal_name_bytes,x
    iny
    inx
    cpx #ordinal_name_bytes
    bne .key
    lda #0
    sta ordinal_candidate+ordinal_enum_count
    beq .member
.reserved:
    jsr rewind_keyword
    jmp syntax
.member:
    jsr try_boolean_literal
    bcc .reserved
    ldx #key_nil-keywords
    jsr match_word
    bcc .reserved
    jsr begin_type_declaration
    lda ordinal_candidate+ordinal_enum_count
    cmp #ordinal_max_enum_members
    bcs .full
    asl
    asl
    asl
    tay
    ldx #0
-   lda ident,x
    sta ordinal_candidate+ordinal_enum_members,y
    iny
    inx
    cpx #ordinal_name_bytes
    bne -
    ldx declaration_count
    lda #0
    sta declaration_types,x
    lda ordinal_owner_ref
    sta ordinal_decl_refs,x
    txa
    asl
    tax
    lda ordinal_candidate+ordinal_enum_count
    sta constant_values,x
    lda #0
    sta constant_values+1,x
    inc declaration_count
    inc ordinal_candidate+ordinal_enum_count
    jsr peek
    cmp #','
    bne .end
    jsr bump
    jmp .member
.end:
    +punctuation ')'
    +punctuation ';'
    lda #ordinal_enum
    sta ordinal_candidate
    lda #0
    sta ordinal_candidate+ordinal_lower
    sta ordinal_candidate+ordinal_lower+1
    sta ordinal_candidate+ordinal_upper+1
    lda ordinal_candidate+ordinal_enum_count
    sec
    sbc #1
    sta ordinal_candidate+ordinal_upper
    lda ordinal_candidate+ordinal_enum_count
    asl
    asl
    asl
    clc
    adc #ordinal_enum_members
    jmp add_ordinal_descriptor
.full:
    jmp limit

!zone declare_ordinal_range
declare_ordinal_range:
    jsr read_ordinal_bound
    lda value
    sta ordinal_candidate+ordinal_lower
    lda value+1
    sta ordinal_candidate+ordinal_lower+1
    lda ordinal_bound_ref
    sta ordinal_owner_ref
    +punctuation '.'
    +punctuation '.'
    jsr read_ordinal_bound
    lda ordinal_bound_ref
    cmp ordinal_owner_ref
    bne .bad
    lda value
    sta ordinal_candidate+ordinal_upper
    lda value+1
    sta ordinal_candidate+ordinal_upper+1
    ldy ordinal_owner_ref
    beq .numeric
    sty ordinal_source
    lda #>ordinal_buffer
    sta ordinal_source+1
    lda ordinal_buffer-2,y
    sta ordinal_pending_length
    tax
    ldy #ordinal_enum_names
.base:
    lda (ordinal_source),y
    sta ordinal_candidate,y
    iny
    cpy ordinal_pending_length
    bne .base
    lda #ordinal_enum_range
    bne .shape
.numeric:
    ldx #ordinal_bounds_bytes
    lda ordinal_candidate+ordinal_lower+1
    ora ordinal_candidate+ordinal_upper+1
    beq .byte
    lda #ordinal_word_range
    bne .shape
.byte:
    lda #ordinal_byte_range
.shape:
    sta ordinal_candidate
    txa
    jsr add_ordinal_descriptor
    lda ordinal_pending_ref
    ldx declaration_count
    sta ordinal_decl_refs,x
    lda #ordinal_alias_byte
    ldy ordinal_candidate
    cpy #ordinal_word_range
    bne .finish
    lda #ordinal_alias_word
.finish:
    jmp finish_named_declaration
.bad:
    jmp syntax_at_name

; The type reader accepts a single unsigned literal, one character, or
; a previously declared ordinal constant. Preserve the member's enum.
!zone read_ordinal_bound
read_ordinal_bound:
    lda #0
    sta ordinal_bound_ref
    lda #type_word
    sta literal_type
    jsr peek
    cmp #literal_quote
    beq .character
    cmp #'$'
    beq .prefixed
    cmp #'%'
    beq .prefixed
    cmp #'0'
    bcc .named
    cmp #'9'+1
    bcs .named
    jmp number
.prefixed:
    jmp prefixed_number
.character:
    jmp character_number
.named:
    jsr name
    jsr lookup_constant
    bcs .bad
    cmp #0
    bne .bad
    lda ordinal_decl_refs,x
    sta ordinal_bound_ref
    jmp read_constant
.bad:
    jmp syntax_at_name

is_ordinal_number:
    cmp #literal_quote
    beq .numeric
    cmp #'$'
    beq .numeric
    cmp #'%'
    beq .numeric
    cmp #'0'
    bcc .other
    cmp #'9'+1
    bcc .numeric
.other:
    sec
    rts
.numeric:
    clc
    rts

; Arena records are [size][enum-root reference][descriptor].
; Reserve the complete extent before the native codec writes any byte.
!zone add_ordinal_descriptor
add_ordinal_descriptor:
    sta ordinal_pending_length
    lda ordinal_descriptor_count
    clc
    adc #2
    bcs .full
    sta ordinal_pending_ref
    sta ordinal_target
    adc ordinal_pending_length
    bcs .full
    sta ordinal_pending_end
    lda #>ordinal_buffer
    sta ordinal_target+1
    lda #<ordinal_candidate
    sta ordinal_source
    lda #>ordinal_candidate
    sta ordinal_source+1
    lda ordinal_pending_length
    tax
    jsr encode_ordinal_descriptor
    bcs .invalid
    ldy ordinal_pending_ref
    lda ordinal_pending_length
    sta ordinal_buffer-2,y
    lda ordinal_owner_ref
    sta ordinal_buffer-1,y
    lda ordinal_pending_end
    sta ordinal_descriptor_count
    rts
.full:
    jmp limit
.invalid:
    jmp syntax

; Ordinary type readers must not erase an ordinal declaration's identity
; by treating its byte or word storage width as the declared type.
!zone read_ordinary_alias_kind
read_ordinary_alias_kind:
    lda declaration_types,x
    cmp #ordinal_alias_byte
    beq .bad
    cmp #ordinal_alias_word
    beq .bad
    rts
.bad:
    jmp syntax_at_name

!zone read_ordinal_variable_type
read_ordinal_variable_type:
    lda #0
    sta ordinal_var_type
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
    ldy public_variable
    bne .bad
    ldy variable_storage
    bne .bad
!ifdef ordinal_public_names {
    ldy ordinal_decl_root
} else {
    ldy ordinal_decl_refs,x
}
    sty ordinal_var_type
    and #signature_type_mask
    rts
.ordinary:
    jmp pointer_or_scalar_type
.bad:
    jmp syntax_at_name

record_ordinal_variable:
    sta var_kinds,x
    lda ordinal_var_type
    sta ordinal_var_refs,x
    rts

!zone parse_ordinal_variable_initializer
parse_ordinal_variable_initializer:
    jsr parse_initializer
    ldy ordinal_var_type
    beq .done
    lda variable_initialized
    bne .done
    lda ordinal_buffer+ordinal_lower,y
    sta value
    lda ordinal_buffer+ordinal_lower+1,y
    sta value+1
    inc variable_initialized
.done:
    rts

!zone parse_ordinal_initializer_value
parse_ordinal_initializer_value:
    lda ordinal_var_type
    bne .ordinal
    jmp parse_scalar_value
.ordinal:
    jsr read_ordinal_bound
    ldy ordinal_var_type
    lda ordinal_buffer-1,y
    cmp ordinal_bound_ref
    bne .bad_name
    sty ordinal_source
    lda #>ordinal_buffer
    sta ordinal_source+1
    lda value
    ldx value+1
    jsr check_ordinal_value
    bcs .bad_range
    rts
.bad_name:
    jmp syntax
.bad_range:
    jmp limit

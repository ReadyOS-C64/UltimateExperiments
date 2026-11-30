; Canonical ordinal descriptor for a checked signature annex.
; The caller supplies two zero-page pointers and eight scratch bytes.
; Names use the existing signed DLL's eight-byte canonical spelling.
ordinal_enum = 1
ordinal_byte_range = 2
ordinal_word_range = 3
ordinal_enum_range = 4
ordinal_name_bytes = 8
ordinal_max_enum_members = 16

ordinal_lower = 1
ordinal_upper = 3
ordinal_bounds_bytes = 5
ordinal_enum_names = ordinal_bounds_bytes
ordinal_enum_count = ordinal_enum_names+2*ordinal_name_bytes
ordinal_enum_members = ordinal_enum_count+1

ordinal_length = ordinal_scratch
ordinal_capacity = ordinal_scratch+1
ordinal_last_member = ordinal_scratch+2
ordinal_member = ordinal_scratch+3
ordinal_prior_member = ordinal_scratch+4
ordinal_member_cursor = ordinal_scratch+5
ordinal_prior_cursor = ordinal_scratch+6
ordinal_value_low = ordinal_scratch+7

; A is the exact descriptor length. Carry clear returns the scalar
; storage width in A. No type-table state is changed on failure.
!zone validate_ordinal_descriptor
validate_ordinal_descriptor:
    sta ordinal_length
    cmp #ordinal_bounds_bytes
    bcc .bad
    sbc #1
    clc
    adc ordinal_source
    lda ordinal_source+1
    adc #0
    bcs .bad
    jsr validate_ordinal_bounds
    bcs .bad
    ldy #0
    lda (ordinal_source),y
    cmp #ordinal_enum
    beq .enum
    cmp #ordinal_enum_range
    beq .enum
    cmp #ordinal_byte_range
    beq .byte_range
    cmp #ordinal_word_range
    bne .bad
    lda ordinal_length
    cmp #ordinal_bounds_bytes
    bne .bad
    lda #2
    clc
    rts
.enum:
    jmp validate_ordinal_enum
.byte_range:
    lda ordinal_length
    cmp #ordinal_bounds_bytes
    bne .bad
    jsr ordinal_byte_bounds
    bne .bad
    lda #1
    clc
    rts
.bad:
    sec
    rts

!zone validate_ordinal_bounds
validate_ordinal_bounds:
    ldy #ordinal_lower+1
    lda (ordinal_source),y
    ldy #ordinal_upper+1
    cmp (ordinal_source),y
    bne .ordered
    ldy #ordinal_lower
    lda (ordinal_source),y
    ldy #ordinal_upper
    cmp (ordinal_source),y
.ordered:
    beq .valid
    bcs .bad
.valid:
    clc
.bad:
    rts

ordinal_byte_bounds:
    ldy #ordinal_lower+1
    lda (ordinal_source),y
    ldy #ordinal_upper+1
    ora (ordinal_source),y
    rts

!zone validate_ordinal_enum
validate_ordinal_enum:
    lda ordinal_length
    cmp #ordinal_enum_members+ordinal_name_bytes
    bcc .bad
    ldy #ordinal_enum_count
    lda (ordinal_source),y
    beq .bad
    cmp #ordinal_max_enum_members+1
    bcs .bad
    tax
    dex
    stx ordinal_last_member
    asl
    asl
    asl
    clc
    adc #ordinal_enum_members
    cmp ordinal_length
    bne .bad
    jsr ordinal_byte_bounds
    bne .bad
    ldy #ordinal_upper
    lda (ordinal_source),y
    cmp ordinal_last_member
    beq .check_kind
    bcs .bad
.check_kind:
    ldy #0
    lda (ordinal_source),y
    cmp #ordinal_enum
    bne .names
    ldy #ordinal_lower
    lda (ordinal_source),y
    bne .bad
    ldy #ordinal_upper
    lda (ordinal_source),y
    cmp ordinal_last_member
    bne .bad
.names:
    ldy #ordinal_enum_names
    jsr validate_ordinal_name
    bcs .bad
    jsr validate_ordinal_name
    bcs .bad
    iny                          ; member count follows the two names
.member:
    sty ordinal_member
    jsr validate_ordinal_name
    bcs .bad
    jsr check_unique_ordinal_member
    bcs .bad
    cpy ordinal_length
    bne .member
    lda #1
    clc
    rts
.bad:
    sec
    rts

; A name starts with a lowercase letter. Its tail can also contain
; digits and underscores, with zero padding at the end only.
!zone validate_ordinal_name
validate_ordinal_name:
    lda (ordinal_source),y
    sec
    sbc #'a'
    cmp #'z'-'a'+1
    bcs .bad
    ldx #ordinal_name_bytes-1
.letter:
    iny
    lda (ordinal_source),y
    beq .padding
    cmp #'0'
    bcc .bad
    cmp #'9'+1
    bcc .next
    cmp #'_'
    beq .next
    sec
    sbc #'a'
    cmp #'z'-'a'+1
    bcs .bad
.next:
    dex
    bne .letter
.valid:
    iny
    clc
    rts
.padding:
    dex
    beq .valid
    iny
    lda (ordinal_source),y
    beq .padding
.bad:
    sec
    rts

; Compare this member with each earlier member without borrowing
; any declaration rows. Return Y at the next wire field.
!zone check_unique_ordinal_member
check_unique_ordinal_member:
    lda #ordinal_enum_members
    sta ordinal_prior_member
.prior:
    cmp ordinal_member
    beq .unique
    sta ordinal_prior_cursor
    lda ordinal_member
    sta ordinal_member_cursor
    ldx #ordinal_name_bytes
.byte:
    ldy ordinal_member_cursor
    lda (ordinal_source),y
    ldy ordinal_prior_cursor
    cmp (ordinal_source),y
    bne .next_prior
    inc ordinal_member_cursor
    inc ordinal_prior_cursor
    dex
    bne .byte
    sec
    rts
.next_prior:
    lda ordinal_prior_member
    clc
    adc #ordinal_name_bytes
    sta ordinal_prior_member
    bcc .prior                   ; the last member ends before offset 256
.unique:
    clc
    adc #ordinal_name_bytes
    tay
    rts

; A is source length and X is capacity of ordinal_target. Encode
; and decode use the same packed representation in the type table.
; Validate the full descriptor before committing any byte.
!zone transfer_ordinal_descriptor
encode_ordinal_descriptor:
decode_ordinal_descriptor:
    stx ordinal_capacity
    cmp ordinal_capacity
    beq .validate
    bcs .bad
.validate:
    jsr validate_ordinal_descriptor
    bcs .bad
    lda ordinal_length
    sec
    sbc #1
    clc
    adc ordinal_target
    lda ordinal_target+1
    adc #0
    bcs .bad
    lda ordinal_target+1
    cmp ordinal_source+1
    bne .select
    lda ordinal_target
    cmp ordinal_source
.select:
    bcs .backward
    ldy #0
.forward_byte:
    lda (ordinal_source),y
    sta (ordinal_target),y
    iny
    cpy ordinal_length
    bne .forward_byte
    beq .done
.backward:
    ldy ordinal_length
.backward_byte:
    dey
    lda (ordinal_source),y
    sta (ordinal_target),y
    tya
    bne .backward_byte
.done:
    lda ordinal_length
    clc
    rts
.bad:
    sec
    rts

; A/X are the respective descriptor lengths. Carry clear means the
; full validated wire types match, including nominal enum identity.
!zone compare_ordinal_descriptors
compare_ordinal_descriptors:
    stx ordinal_capacity
    cmp ordinal_capacity
    bne .bad
    jsr validate_ordinal_descriptor
    bcs .bad
    lda ordinal_source
    pha
    lda ordinal_source+1
    pha
    lda ordinal_target
    sta ordinal_source
    lda ordinal_target+1
    sta ordinal_source+1
    lda ordinal_length
    jsr validate_ordinal_descriptor
    pla
    sta ordinal_source+1
    pla
    sta ordinal_source
    bcs .bad
    lda ordinal_length
; A is the common nonzero length from two already validated rows.
compare_validated_ordinal_descriptors:
    tay
.byte:
    dey
    lda (ordinal_source),y
    cmp (ordinal_target),y
    bne .bad
    tya
    bne .byte
    clc
    rts
.bad:
    sec
    rts

; A/X is the unsigned scalar value. ordinal_source points at a
; descriptor already validated by the checked table loader.
; Preserve the value for either successor and return carry on failure.
!zone check_ordinal_value
check_ordinal_value:
    sta ordinal_value_low
    txa
    ldy #ordinal_lower+1
    cmp (ordinal_source),y
    bcc .bad
    bne .upper
    dey
    lda ordinal_value_low
    cmp (ordinal_source),y
    bcc .bad
.upper:
    txa
    ldy #ordinal_upper+1
    cmp (ordinal_source),y
    bcc .ok
    bne .bad
    dey
    lda ordinal_value_low
    cmp (ordinal_source),y
    beq .ok
    bcs .bad
.ok:
    lda ordinal_value_low
    clc
    rts
.bad:
    lda ordinal_value_low
    sec
    rts

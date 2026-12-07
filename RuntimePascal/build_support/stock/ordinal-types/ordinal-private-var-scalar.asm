; Scalar arguments in a typed declaration may sit beside checked VAR
; lanes. Published calls use the existing candidate cache.
!zone prepare_private_ordinal_scalar
prepare_private_ordinal_scalar:
    cmp #typed_body_marker
    bcs .private
    jsr read_ordinal_compiler_lanes
    bcs .fault
    ldx expression_depth
    ldy compile_arg_words-1,x
    beq .ordinary
    cpy #max_args+1
    bcs .ordinary
    lda ordinal_import_row-1,y
    bne .bind
    beq .ordinary
.private:
    pha
    jsr ordinal_compiler_open_data
    pla
    jsr private_ordinal_reference_lane
    jsr ordinal_compiler_close_data
    beq .ordinary
.bind:
    tay
    jsr ordinal_compiler_open_data
    lda ordinal_buffer-1,y
    sta ordinal_public_nominal_actual
    jsr ordinal_compiler_close_data
    bne .nominal
    lda #type_word
    sta expression_type
    lda #1
    sta subscript_promotion
.ordinary:
    lda #0
    clc
    rts
.nominal:
    lda #type_byte
    sta expression_type
    bne .ordinary
.fault:
    lda #err_reu
    sec
    rts

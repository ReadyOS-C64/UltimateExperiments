; Compiler operations on admitted public ordinal rows. No function here
; parses or emits an expression while the coordinator owns banked RAM.
ordinal_qualify_worker = qualify_public_ordinal

!zone ordinal_public_call_control
ordinal_public_call_control:
    cpx #8
    bcs .fault
    pha
    lda .operation_lo,x
    sta .dispatch+1
    lda .operation_hi,x
    sta .dispatch+2
    pla
.dispatch:
    jmp $ffff
.operation_lo:
    !byte <reset_ordinal_compiler_lanes,<ordinal_enter_public_parse,<qualify_public_ordinal,<.intern
!ifdef ordinal_var_stock {
    !byte <.fault,<.fault,<.fault,<.reset_emit
} else {
    !byte <.parse_actual,<.emit_actual,<.emit_prefix,<.reset_emit
}
.operation_hi:
    !byte >reset_ordinal_compiler_lanes,>ordinal_enter_public_parse,>qualify_public_ordinal,>.intern
!ifdef ordinal_var_stock {
    !byte >.fault,>.fault,>.fault,>.reset_emit
} else {
    !byte >.parse_actual,>.emit_actual,>.emit_prefix,>.reset_emit
}
.fault:
    lda #err_reu
    sec
    rts

; A is the current parsed gate. Width and mode changes are restricted
; to the next scalar actual; the visible native walker owns its parse.
!ifndef ordinal_var_stock {
.parse_actual:
    jsr read_ordinal_compiler_lanes
    bcs .fault
    ldx expression_depth
    ldy compile_arg_words-1,x
    beq .untyped
    cpy #max_args+1
    bcs .untyped
    lda ordinal_import_row-1,y
    beq .untyped
    tay
    jsr ordinal_compiler_open_data
    lda ordinal_buffer-1,y
!ifdef ordinal_public_nominal_actual {
    sta ordinal_public_nominal_actual
}
    jsr ordinal_compiler_close_data
    bne .nominal
    lda #type_word
    sta expression_type
    lda #1
    sta subscript_promotion
.untyped:
    lda #0
    clc
    rts
.nominal:
!ifdef ordinal_public_nominal_actual {
    lda #type_byte
    sta expression_type
    bne .untyped
} else {
    lda #err_syntax
    sec
    rts
}

; A is the parent term and Y is the remaining physical argument count.
; Reuse the same row lookup for the sticky failure gate before its JSR.
.emit_actual:
    tax
    tya
    sta .remaining+1
    lda term_attributes,x
    and #term_arity_mask
    sec
.remaining:
    sbc #0
    cmp #max_args
    bcs .untyped
    sta .lane+1
    jsr .emit_row
    bcs .untyped
.lane:
    ldy #0
    lda ordinal_import_row,y
    rts
.emit_prefix:
    tax
    jsr .emit_row
    bcs .untyped
    lda ordinal_import_row
    ora ordinal_import_row+1
    ora ordinal_import_row+2
    rts
.emit_row:
    lda term_kind,x
    cmp #term_local
    beq .local_row
    and #$7f
    cmp #term_external
    bne .not_found
    lda term_high,x
    tay
    lda term_low,x
    jsr unpack_call_key
    lda decoded_call_key+16
    jsr ordinal_compiler_public_marker
    bcs .not_found
    jmp read_ordinal_compiler_lanes
.local_row:
    lda term_low,x
    cmp #max_bodies
    bcs .not_found
    asl
    asl
    tay
    jsr ordinal_compiler_open_data
    ldx #0
-   lda ordinal_callable_rows,y
    sta ordinal_import_row,x
    iny
    inx
    cpx #4
    bne -
    jsr ordinal_compiler_close_data
    clc
    rts
.not_found:
    sec
    rts
}

; A normalized gate and zero-based canonical import ID. After the
; ordinary interner returns, populate its lane row in the same order.
.intern:
    cpy #max_imports
    bcc +
    jmp .fault
+
    pha
    tya
    asl
    asl
    ora #$40
    sta .import+1
    pla
    jsr ordinal_compiler_public_marker
    bcs .plain_import
    jsr read_ordinal_compiler_lanes
    bcc .write
.plain_import:
    lda #0
    ldx #3
-   sta ordinal_import_row,x
    dex
    bpl -
.write:
    jsr ordinal_compiler_open_data
.import:
    ldy #0
    ldx #0
-   lda ordinal_import_row,x
    sta ordinal_publish_lane_refs,y
    iny
    inx
    cpx #4
    bne -
    jsr ordinal_compiler_close_data
    clc
    rts
.reset_emit:
    jsr ordinal_compiler_open_data
    lda #0
    ldx #4*max_imports-1
-   sta ordinal_publish_lane_refs+$40,x
    dex
    bpl -
    jsr ordinal_compiler_close_data
    clc
    rts

end_ordinal_public_call_control:

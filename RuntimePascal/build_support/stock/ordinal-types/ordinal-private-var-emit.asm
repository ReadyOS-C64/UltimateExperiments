!zone select_private_ordinal_emit
select_private_ordinal_emit:
    cpy #0
    beq .emit_prefix
    bne .emit_actual
.untyped:
    lda #0
    clc
    rts
.emit_actual:
    tax
    cpy #1
    bne .not_pointer_write
    lda term_kind,x
    cmp #term_pointer_write
    beq .private_store
.not_pointer_write:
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
    lda term_kind,x
    cmp #term_pointer_write
    beq .private_store
    jsr .emit_row
    bcs .untyped
    lda ordinal_import_row
    ora ordinal_import_row+1
    ora ordinal_import_row+2
    rts
.private_store:
    ldy emit_stmt
    txa
    cmp statement_first,y
    bne .untyped
    lda statement_kind,y
    bpl .untyped
    lda statement_target,y
    clc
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
    tya
    lsr
    lsr
    tax
    lda body_types-1,x
    cmp #typed_body_marker
    bcc .row_ready
    ldy header_low-1,x
    lda header_high-1,x
    ldx #2
    jsr .clear_reference_lane
    dex
    tya
    lsr
    lsr
    lsr
    lsr
    jsr .clear_reference_lane
    dex
    tya
    jsr .clear_reference_lane
.row_ready:
    clc
    rts
.clear_reference_lane:
    and #8
    beq +
    lda #0
    sta ordinal_import_row,x
+   rts
.not_found:
    sec
    rts

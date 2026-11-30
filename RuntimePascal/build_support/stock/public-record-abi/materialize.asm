; Build the Parse view of a previously compiled record. Local
; declarations and fields grow upward. Imported shapes and rows grow
; downward, so a nested field lookup cannot split an open local record.
;
; A/X is the length at record_schema_source. On success X is the root
; declaration slot and A is its packed width. The caller provides the
; current local declaration extent including any reserved declaration,
; and a persistent eight-byte owner table indexed like declaration_names.
; A rejection leaves both floors and every Parse table unchanged.
record_materialize_bad_schema = 1
record_materialize_limit = 2
record_materialize_conflict = 3

ri_slots = record_materialize_work
ri_first = ri_slots+record_schema_max_types
ri_decl_floor = ri_first+record_schema_max_types
ri_field_floor = ri_decl_floor+1
ri_wire = ri_field_floor+1
ri_probe = ri_wire+1
ri_row = ri_probe+1
ri_count = ri_row+1
ri_offset = ri_count+1
ri_width = ri_offset+1
ri_mark = ri_width+1
ri_child = ri_mark+1
ri_mode = ri_child+1
!ifdef record_schema_aggregate_fields {
    ri_stride = ri_mark
}
record_materialize_work_end = ri_mode+1

!zone materialize_record_schema
materialize_record_schema:
    jsr validate_record_schema
    bcc .plan
    lda #record_materialize_bad_schema
    rts
.plan:
    lda record_import_declaration_floor
    sta ri_decl_floor
    lda record_import_field_floor
    sta ri_field_floor
    ldx #0
    stx ri_wire
    stx ri_mode
.next:
    jsr select_import_key
    ldx record_import_declaration_floor
.find:
    cpx #record_schema_max_types
    beq .reserve
    stx ri_probe
    jsr compare_record_import_key
    beq .reuse
    ldx ri_probe
    inx
    bne .find
.reuse:
    ldx ri_probe
    ldy ri_wire
    txa
    sta ri_slots,y
    asl
    asl
    tax
    lda record_schema_parse_shapes,x
    sta ri_row
    jsr materialize_record_rows
    bcs .conflict
    ldy ri_wire
    lda ri_slots,y
    asl
    asl
    tax
    lda ri_row
    cmp record_schema_parse_shapes+1,x
    bne .conflict
    lda ri_offset
    sec
    sbc #1
    cmp record_schema_parse_shapes+2,x
    beq .advance
.conflict:
    lda #record_materialize_conflict
    sec
    rts
.reserve:
    lda ri_decl_floor
    beq .limit
    sec
    sbc #1
    cmp record_import_local_declarations
    bcc .limit
    sta ri_decl_floor
    ora #$80
    ldy ri_wire
    sta ri_slots,y
    lda rs_fields,y
!ifdef record_schema_aggregate_fields {
    and #$7f
}
    asl
    sta ri_width
    asl
    asl
    clc
    adc ri_width
    sta ri_width
    lda ri_field_floor
    sec
    sbc ri_width
    bcc .limit
    cmp record_schema_parse_field_extent
    bcc .limit
    sta ri_field_floor
    sta ri_first,y
.advance:
    inc ri_wire
    lda ri_wire
    cmp rs_count
    bcs commit_record_import
    jmp .next
.limit:
    lda #record_materialize_limit
    sec
    rts

!zone select_import_key
select_import_key:
    ldx ri_wire
    lda rs_keys_lo,x
    sta rs_left
    lda rs_keys_hi,x
    sta rs_left+1
    rts

!zone compare_record_import_key
compare_record_import_key:
    txa
    asl
    asl
    asl
    tax
    ldy #0
.owner:
    lda (rs_left),y
    cmp record_import_owners,x
    bne .done
    inx
    iny
    cpy #record_schema_name_bytes
    bne .owner
.name:
    lda (rs_left),y
    cmp record_schema_parse_names-record_schema_name_bytes,x
    bne .done
    inx
    iny
    cpy #record_schema_key_bytes
    bne .name
.done:
    rts

!zone commit_record_import
commit_record_import:
    lda #$80
    sta ri_mode
    ldy #0
    sty ri_wire
.next:
    lda ri_slots,y
    bpl .advance
    and #$0f
    sta ri_probe
    tax
    lda #record_schema_parse_kind
    sta record_schema_parse_types,x
    jsr select_import_key
    ldx ri_probe
    txa
    asl
    asl
    asl
    tax
    ldy #0
.owner:
    lda (rs_left),y
    sta record_import_owners,x
    inx
    iny
    cpy #record_schema_name_bytes
    bne .owner
.name:
    lda (rs_left),y
    sta record_schema_parse_names-record_schema_name_bytes,x
    inx
    iny
    cpy #record_schema_key_bytes
    bne .name
    lda ri_probe
    asl
    asl
    tax
    ldy ri_wire
    lda ri_first,y
    sta record_schema_parse_shapes,x
    sta ri_row
    jsr materialize_record_rows
    lda ri_probe
    asl
    asl
    tax
    lda ri_row
    sta record_schema_parse_shapes+1,x
    lda ri_offset
    sec
    sbc #1
    sta record_schema_parse_shapes+2,x
    lda #0
    sta record_schema_parse_shapes+3,x
.advance:
    inc ri_wire
    ldy ri_wire
    cpy rs_count
    bcc .next
    lda ri_decl_floor
    sta record_import_declaration_floor
    lda ri_field_floor
    sta record_import_field_floor
    dey
    lda ri_slots,y
    and #$0f
    tax
    lda record_schema_widths,y
    clc
    rts

; In preflight compare existing rows. In commit write rows into the
; space that preflight assigned. All field ordinals come from validation.
!zone materialize_record_rows
materialize_record_rows:
    ldx ri_wire
    lda rs_fields_lo,x
    sta rs_cursor
    lda rs_fields_hi,x
    sta rs_cursor+1
    lda rs_fields,x
!ifdef record_schema_aggregate_fields {
    ldy #record_schema_field_bytes
    ora #0
    bpl +
    ldy #record_schema_extended_field_bytes
+   sty ri_stride
    and #$7f
}
    sta ri_count
    lda #0
    sta ri_offset
.field:
    lda ri_row
    clc
    adc #record_schema_name_bytes-1
    tax
    ldy #0
.name:
    lda (rs_cursor),y
    jsr import_row_byte
    bcs .done
    dex
    iny
    cpy #record_schema_name_bytes
    bne .name
    lda (rs_cursor),y
!ifdef record_schema_aggregate_fields {
    cmp #record_schema_field_string
    bcs .aggregate
}
    cmp #2
    bcc .scalar
    sbc #2
    tay
    lda ri_slots,y
    and #$0f
    asl
    asl
    ora #1
    sta ri_child
    lda record_schema_widths,y
    sta ri_width
    lda ri_offset
    bpl .marker
.scalar:
    tax
    inx
    stx ri_width
    lsr
    lda #0
    ror
    ora ri_offset
!ifdef record_schema_aggregate_fields {
    ldx #0
    stx ri_child
} else {
    sta ri_mark
    lda #0
    sta ri_child
    lda ri_mark
}
.marker:
    pha
    lda ri_row
    clc
    adc #record_schema_name_bytes
    tax
    pla
    jsr import_row_byte
    bcs .done
    inx
    lda ri_child
    jsr import_row_byte
    bcs .done
    inx
    stx ri_row
    lda ri_offset
    clc
    adc ri_width
    sta ri_offset
    lda rs_cursor
    clc
!ifdef record_schema_aggregate_fields {
    adc ri_stride
} else {
    adc #record_schema_field_bytes
}
    sta rs_cursor
    bcc +
    inc rs_cursor+1
+   dec ri_count
    beq +
    jmp .field
+ 
    clc
.done:
    rts

!ifdef record_schema_aggregate_fields {
.aggregate:
    ; Translate the ten-byte row index to its four-byte shape slot.
    ; Both the planning and commit passes use the same mapping.
    lda ri_row
    jsr record_schema_aggregate_slot
    txa
    ora #record_schema_parse_aggregate
    sta ri_child
.shape:
    lda (rs_cursor),y
    sta rs_aggregate_kind-record_schema_name_bytes,y
    jsr import_aggregate_byte
    bcs .done
    inx
    iny
    cpy #record_schema_extended_field_bytes
    bne .shape
    lda rs_aggregate_kind
    jsr record_schema_aggregate_width
    sta ri_width
    lda ri_offset
    jmp .marker
}

!zone import_row_byte
import_row_byte:
    bit ri_mode
    bmi .write
    cmp record_schema_parse_fields,x
    bne .mismatch
    clc
    rts
.mismatch:
    sec
    rts
.write:
    sta record_schema_parse_fields,x
    clc
    rts

!ifdef record_schema_aggregate_fields {
!zone import_aggregate_byte
import_aggregate_byte:
    bit ri_mode
    bmi .write
    cmp record_schema_parse_aggregate_shapes,x
    beq .matches
    sec
    rts
.write:
    sta record_schema_parse_aggregate_shapes,x
.matches:
    clc
    rts
}

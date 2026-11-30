; Build a schema from the current unit's Parse rows. The include binds
; record_schema_parse_* to the existing declaration and field tables.
; A/X is the output capacity, Y is the local declaration ordinal.
; record_schema_source points to writable staging and record_schema_other
; points to the defining unit's eight-byte name. D must be clear.
;
; On success A/X is the length. On failure carry is set and the caller
; discards the staged bytes. The routine never writes past capacity.
rs_wire_ordinal = rs_keys_lo
rs_field_count = rs_fields_hi
rs_field_row_bytes = 10
rs_field_offset = 8
rs_field_child = 9
!ifdef record_schema_aggregate_fields {
    !if rs_field_row_bytes <> record_schema_parse_field_bytes { !error "Aggregate Record field stride mismatch" }
}
!ifdef record_schema_imported {
    !ifndef record_encode_declaration_floor {
        record_encode_declaration_floor = record_import_declaration_floor
    }
}

!zone encode_record_schema
encode_record_schema:
    pha
    txa
    pha
    tsx
    inx
    inx
    stx rs_saved_sp
    pla
    tax
    pla
    jsr record_schema_bounds
    bcc +
    jmp record_schema_invalid
+   ldx record_schema_parse_count
    cpx #record_schema_max_types+1
    bcc +
    jmp record_schema_invalid
+   ldx record_schema_parse_field_extent
    cpx #record_schema_max_fields*rs_field_row_bytes+1
    bcc +
    jmp record_schema_invalid
+   tya
    tax
    jsr canonical_record_declaration
    stx rs_entry
    lda #$ff
    sta rs_walk_parent,x
    ldx #record_schema_max_types
-   sta rs_wire_ordinal-1,x
    dex
    bne -
    stx rs_count
    txa
    jsr write_record_schema_byte
.open:
!ifdef record_schema_imported {
    ldx rs_entry
    lda #$fe
    sta rs_wire_ordinal,x
}
    jsr open_record_schema_entry
.visit:
    ldx rs_entry
    lda rs_walk_next,x
    cmp rs_fields,x
    beq .finish
    tay
    clc
    adc #rs_field_row_bytes
    cmp rs_fields,x
    bcc +
    bne .invalid
+   sta rs_walk_next,x
    lda record_schema_parse_fields+rs_field_child,y
    beq .visit
!ifdef record_schema_aggregate_fields {
    cmp #record_schema_parse_aggregate
    bcs .mark_aggregate
}
    jsr canonical_record_child
!ifndef record_schema_imported {
    cpx rs_entry
    bcs .invalid
}
    lda rs_wire_ordinal,x
    bpl .visit
!ifdef record_schema_imported {
    cmp #$fe
    beq .invalid
}
    lda rs_entry
    sta rs_walk_parent,x
    stx rs_entry
    jmp .open
!ifdef record_schema_aggregate_fields {
.mark_aggregate:
    lda rs_field_count,x
    ora #record_schema_extended_fields
    sta rs_field_count,x
    jmp .visit
}
.finish:
    jsr write_record_schema_entry
    ldx rs_entry
    lda rs_count
    sta rs_wire_ordinal,x
    inc rs_count
    lda rs_walk_parent,x
    bmi .done
    sta rs_entry
    jmp .visit
.done:
    lda rs_count
    ldy #0
    sta (record_schema_source),y
    lda rs_cursor
    sec
    sbc record_schema_source
    pha
    lda rs_cursor+1
    sbc record_schema_source+1
    tax
    pla
    clc
    rts
.invalid:
    jmp record_schema_invalid

!zone open_record_schema_entry
open_record_schema_entry:
    ldx rs_entry
    txa
    asl
    asl
    tay
    lda record_schema_parse_shapes+1,y
!ifdef record_schema_imported {
    cpx record_encode_declaration_floor
    bcc .local
    cmp #record_schema_max_fields*rs_field_row_bytes+1
    bcc .bounded
    bcs .invalid
.local:
}
    cmp record_schema_parse_field_extent
    bcc +
    bne .invalid
+   
!ifdef record_schema_imported {
.bounded:
}
    sta rs_fields,x
    lda record_schema_parse_shapes,y
    cmp rs_fields,x
    bcs .invalid
    sta rs_walk_next,x
    eor #$ff
    sec
    adc rs_fields,x              ; exclusive end minus first row
    ldy #0
.count:
    iny
    sbc #rs_field_row_bytes
    beq .found
    bcs .count
.invalid:
    jmp record_schema_invalid
.found:
    tya
    sta rs_field_count,x
    rts

; Named aliases copy the original first field row. Normalize to the
; earliest declaration of that shape, independently of alias order.
!zone canonical_record_declaration
canonical_record_child:
    tay
    and #3
    cmp #1
    bne .invalid
    tya
    lsr
    lsr
    tax
canonical_record_declaration:
!ifdef record_schema_imported {
    cpx record_encode_declaration_floor
    bcs .imported
}
    cpx record_schema_parse_count
    bcs .invalid
!ifdef record_schema_imported {
.imported:
    cpx #record_schema_max_types
    bcs .invalid
}
    lda record_schema_parse_types,x
    cmp #record_schema_parse_kind
    bne .invalid
    txa
    asl
    asl
    tay
    lda record_schema_parse_shapes,y
    sta rs_width
!ifdef record_schema_imported {
    cmp record_import_field_floor
    bcc .local
    ; A local alias of an imported shape retains its foreign identity.
    ldx record_encode_declaration_floor
    lda #record_schema_max_types
    bne .start
.local:
    ldx #0
    lda record_schema_parse_count
.start:
    sta rs_right
    txa
    asl
    asl
    tay
    cpx rs_right
    bcs .invalid
} else {
    ldx #0
    ldy #0
}
.next:
    lda record_schema_parse_types,x
    cmp #record_schema_parse_kind
    bne .advance
    lda record_schema_parse_shapes,y
    cmp rs_width
    beq .found
.advance:
    iny
    iny
    iny
    iny
    inx
!ifdef record_schema_imported {
    cpx rs_right
} else {
    cpx record_schema_parse_count
}
    bcc .next
.invalid:
    jmp record_schema_invalid
.found:
    rts

!zone write_record_schema_entry
write_record_schema_entry:
!ifdef record_schema_imported {
    ldx rs_entry
    jsr select_schema_owner
}
    ldx #0
.owner:
    txa
    tay
!ifdef record_schema_imported {
    lda (rs_left),y
} else {
    lda (record_schema_other),y
}
    jsr write_record_schema_byte
    inx
    cpx #record_schema_name_bytes
    bne .owner
    lda rs_entry
    asl
    asl
    asl
    tax
.name:
    lda record_schema_parse_names,x
    jsr write_record_schema_byte
    inx
    txa
    and #record_schema_name_bytes-1
    bne .name
    ldx rs_entry
    lda rs_field_count,x
    jsr write_record_schema_byte
    txa
    asl
    asl
    tay
    lda record_schema_parse_shapes,y
    sta rs_field
.field:
    lda rs_field
    clc
    adc #record_schema_name_bytes-1
    tax
    lda #record_schema_name_bytes
    sta rs_index
.field_name:
    lda record_schema_parse_fields,x
    jsr write_record_schema_byte
    dex
    dec rs_index
    bne .field_name
    ldx rs_field
    lda record_schema_parse_fields+rs_field_child,x
!ifdef record_schema_aggregate_fields {
    cmp #record_schema_parse_aggregate
    bcs .aggregate
    cmp #0
}
    bne .child
    lda record_schema_parse_fields+rs_field_offset,x
    asl
    lda #0
    rol
    jmp .kind
.child:
    jsr canonical_record_child
    lda rs_wire_ordinal,x
    bmi .invalid
    clc
    adc #2
.kind:
    jsr write_record_schema_byte
!ifdef record_schema_aggregate_fields {
    ldx rs_entry
    lda rs_field_count,x
    bpl .next
    lda #0
    jsr write_record_schema_byte
    jsr write_record_schema_byte
    jsr write_record_schema_byte
.next:
}
    lda rs_field
    clc
    adc #rs_field_row_bytes
    sta rs_field
    ldx rs_entry
    cmp rs_fields,x
    bne .field
    rts
!ifdef record_schema_aggregate_fields {
.aggregate:
    pha
    and #$c3
    cmp #record_schema_parse_aggregate
    bne .invalid
    pla
    and #$3f
    tax
!ifdef record_schema_aggregate_bank {
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
}
    lda record_schema_parse_aggregate_shapes+1,x
    sta rs_aggregate_span
    lda record_schema_parse_aggregate_shapes+2,x
    sta rs_aggregate_lower
    lda record_schema_parse_aggregate_shapes+3,x
    sta rs_aggregate_lower+1
    lda record_schema_parse_aggregate_shapes,x
!ifdef record_schema_aggregate_bank {
    tay
    pla
    sta $01
    plp
    tya
}
    pha
    jsr record_schema_aggregate_width
    pla
    bcs .invalid
    jsr write_record_schema_byte
    ldx #0
-   lda rs_aggregate_span,x
    jsr write_record_schema_byte
    inx
    cpx #3
    bne -
    beq .next
}
.invalid:
    jmp record_schema_invalid

!zone write_record_schema_byte
write_record_schema_byte:
    pha
    lda rs_cursor
    cmp rs_end
    bne .room
    lda rs_cursor+1
    cmp rs_end+1
    beq .invalid
.room:
    pla
    ldy #0
    sta (rs_cursor),y
    inc rs_cursor
    bne +
    inc rs_cursor+1
+   rts
.invalid:
    jmp record_schema_invalid

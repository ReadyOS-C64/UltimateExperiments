; Portable record schema for the Link preflight loan.
; The including overlay supplies record_schema_zp (12 bytes) and
; record_schema_work (a writable scratch interval). Source is immutable.
record_schema_max_types = 16
record_schema_max_fields = 16
record_schema_max_width = 32
record_schema_name_bytes = 8
record_schema_key_bytes = 2*record_schema_name_bytes
record_schema_field_bytes = record_schema_name_bytes+1
!ifdef record_schema_aggregate_fields {
    record_schema_extended_fields = $80
    record_schema_extended_field_bytes = record_schema_field_bytes+3
    record_schema_field_string = $20
    record_schema_field_byte_array = $21
    record_schema_field_word_array = $22
    record_schema_parse_aggregate = $40
    record_schema_parse_field_bytes = 10
}

record_schema_source = record_schema_zp
record_schema_other = record_schema_source+2
rs_cursor = record_schema_other+2
rs_end = rs_cursor+2
rs_left = rs_end+2
rs_right = rs_left+2

rs_keys_lo = record_schema_work
rs_keys_hi = rs_keys_lo+record_schema_max_types
rs_fields_lo = rs_keys_hi+record_schema_max_types
rs_fields_hi = rs_fields_lo+record_schema_max_types
rs_fields = rs_fields_hi+record_schema_max_types
record_schema_widths = rs_fields+record_schema_max_types
rs_walk_next = record_schema_widths+record_schema_max_types
rs_walk_parent = rs_walk_next+record_schema_max_types
rs_count = rs_walk_parent+record_schema_max_types
rs_entry = rs_count+1
rs_index = rs_entry+1
rs_field = rs_index+1
rs_width = rs_field+1
rs_saved_sp = rs_width+1
record_schema_other_length = rs_saved_sp+1
!ifdef record_schema_aggregate_fields {
    ; Field-name pointers are dead after each name comparison.
    rs_aggregate_kind = rs_left
    rs_aggregate_span = rs_left+1
    rs_aggregate_lower = rs_right
}
record_schema_work_end = record_schema_other_length+2

!ifndef record_schema_encode_only {
; A/X is the low/high byte length. Carry clear returns the root width
; in A. Carry set rejects the entire schema. D must be clear.
; The signed value validator also returns the leaf count minus one in Y.
!zone validate_record_schema
validate_record_schema:
    stx rs_end+1                 ; preserve the input while sampling SP
    tsx
    stx rs_saved_sp
    ldx rs_end+1
    jsr record_schema_bounds
    bcs .invalid
    jsr read_record_schema_byte
    cmp #1
    bcc .invalid
    cmp #record_schema_max_types+1
    bcs .invalid
    sta rs_count
    lda #0
    sta rs_entry
.next:
    jsr validate_record_schema_entry
    inc rs_entry
    lda rs_entry
    cmp rs_count
    bne .next
    lda rs_cursor
    cmp rs_end
    bne .invalid
    lda rs_cursor+1
    cmp rs_end+1
    bne .invalid
!ifdef record_value_leaf_validation {
    ldx rs_count
    lda rs_walk_parent-1,x
    pha
}
    jsr check_record_schema_order
!ifdef record_value_leaf_validation {
    pla
    tay                          ; flattened leaf count minus one
}
    ldx rs_count
    lda record_schema_widths-1,x
    clc
    rts
.invalid:
}
record_schema_invalid:
    ldx rs_saved_sp
    txs
    sec
    rts

!ifndef record_schema_encode_only {
!zone validate_record_schema_entry
validate_record_schema_entry:
    ldx rs_entry
    lda rs_cursor
    sta rs_keys_lo,x
    sta rs_left
    lda rs_cursor+1
    sta rs_keys_hi,x
    sta rs_left+1
    jsr validate_record_schema_name
    jsr validate_record_schema_name
    ldx rs_entry
    beq .field_count
.key:
    dex
    lda rs_keys_lo,x
    sta rs_right
    lda rs_keys_hi,x
    sta rs_right+1
    ldy #record_schema_key_bytes-1
    jsr compare_record_schema_key
    beq .invalid
    cpx #0
    bne .key
.field_count:
    jsr read_record_schema_byte
!ifdef record_schema_aggregate_fields {
    ldx rs_entry
    sta rs_fields,x
!ifdef record_schema_object_version {
    tay
    bpl .count
    lda record_schema_object_version
    cmp #object_record_aggregate
    bcc .invalid
    tya
.count:
}
    and #$7f
}
    cmp #1
    bcc .invalid
    cmp #record_schema_max_fields+1
    bcs .invalid
    ldx rs_entry
!ifndef record_schema_aggregate_fields {
    sta rs_fields,x
}
!ifdef record_value_leaf_validation {
    ; Each field contributes one leaf. A nested field adds only its
    ; child's remaining leaves. The order walk later reuses this row.
    tay
    dey
    tya
    sta rs_walk_parent,x
}
    lda rs_cursor
    sta rs_fields_lo,x
    lda rs_cursor+1
    sta rs_fields_hi,x
    lda #0
    sta rs_field
    sta rs_width
.field:
    jsr validate_record_schema_field
    ldx rs_entry
    inc rs_field
!ifdef record_schema_aggregate_fields {
    lda rs_field
    eor rs_fields,x
    and #$7f
    bne .field
    lda rs_fields,x
    bpl +
    bit rs_field
    bpl .invalid
+
} else {
    lda rs_field
    cmp rs_fields,x
    bne .field
}
    lda rs_width
    sta record_schema_widths,x
    rts
.invalid:
    jmp record_schema_invalid

!zone validate_record_schema_field
validate_record_schema_field:
    lda rs_cursor
    sta rs_left
    lda rs_cursor+1
    sta rs_left+1
    jsr validate_record_schema_name
    lda rs_field
!ifdef record_schema_aggregate_fields {
    and #$7f
}
    beq .kind
    sta rs_index
    ldx rs_entry
    lda rs_fields_lo,x
    sta rs_right
    lda rs_fields_hi,x
    sta rs_right+1
!ifdef record_schema_aggregate_fields {
    lda rs_fields,x
    bmi +
    ldx #record_schema_field_bytes
    bne .earlier
+   ldx #record_schema_extended_field_bytes
}
.earlier:
    ldy #record_schema_name_bytes-1
    jsr compare_record_schema_key
!ifdef record_schema_aggregate_fields {
    bne +
    jmp record_schema_invalid
+
} else {
    beq .invalid
}
    clc
!ifdef record_schema_aggregate_fields {
    txa
    adc rs_right
} else {
    lda rs_right
    adc #record_schema_field_bytes
}
    sta rs_right
    bcc +
    inc rs_right+1
+   dec rs_index
    bne .earlier
.kind:
    jsr read_record_schema_byte
!ifdef record_schema_aggregate_fields {
    ldx rs_entry
    ldy rs_fields,x
    bpl .regular
    pha
    ldx #0
-   jsr read_record_schema_byte
    sta rs_aggregate_span,x
    inx
    cpx #3
    bne -
    pla
    cmp #record_schema_field_string
    bcs .aggregate
    ldx rs_aggregate_span
    bne .invalid
    ldx rs_aggregate_lower
    bne .invalid
    ldx rs_aggregate_lower+1
    bne .invalid
.regular:
}
    cmp #2
    bcc .scalar
    sbc #2
    cmp rs_entry
    bcs .invalid
    tax
!ifdef record_value_leaf_validation {
    lda rs_walk_parent,x
    ldy rs_entry
    adc rs_walk_parent,y          ; CMP left carry clear for a valid child
    sta rs_walk_parent,y
}
    lda record_schema_widths,x
    bne .sum
!ifdef record_schema_aggregate_fields {
.aggregate:
    jsr record_schema_aggregate_width
    bcs .invalid
    tay
    lda rs_field
    ora #$80
    sta rs_field
    tya
!ifdef record_value_leaf_validation {
    ; Aggregate bytes share packed ABI words. An odd final byte takes
    ; a word slot on its own. The field already contributes one slot.
    sec
    sbc #1
    lsr
    clc
    ldx rs_entry
    adc rs_walk_parent,x
    sta rs_walk_parent,x
    tya
}
    bne .sum
}
.scalar:
    adc #1
.sum:
    clc
    adc rs_width
    cmp #record_schema_max_width+1
    bcs .invalid
    sta rs_width
    rts
.invalid:
    jmp record_schema_invalid

; X is preserved. Names and keys occupying different pages compare in place.
!zone compare_record_schema_key
compare_record_schema_key:
.next:
    lda (rs_left),y
    cmp (rs_right),y
    bne .done
    dey
    bpl .next
    lda #0
.done:
    rts

!zone validate_record_schema_name
validate_record_schema_name:
    jsr read_record_schema_byte
    sec
    sbc #'a'
    cmp #'z'-'a'+1
    bcs .invalid
    ldx #record_schema_name_bytes-1
.letter:
    jsr read_record_schema_byte
    beq .padding
    cmp #'0'
    bcc .invalid
    cmp #'9'+1
    bcc .accepted
    cmp #'_'
    beq .accepted
    sec
    sbc #'a'
    cmp #'z'-'a'+1
    bcs .invalid
.accepted:
    dex
    bne .letter
    rts
.padding:
    dex
    beq .done
    jsr read_record_schema_byte
    beq .padding
.invalid:
    jmp record_schema_invalid
.done:
    rts

; Lower child ordinals already guarantee acyclicity. Finish only in
; first-visit postorder from the root, assigning one parent per open row.
; The walk uses bounded scratch instead of pushing recursive frames.
!zone check_record_schema_order
check_record_schema_order:
    ldx rs_count
    lda #0
    sta rs_index
-   sta rs_walk_next-1,x
    dex
    bne -
    ldx rs_count
    dex
    lda #$ff
    sta rs_walk_parent,x
.visit:
!ifdef record_schema_aggregate_fields {
    lda rs_fields,x
    and #$7f
    cmp rs_walk_next,x
    beq .finish
    lda rs_walk_next,x
    ldy rs_fields,x
    bpl .short
    asl
    asl
    sta rs_aggregate_span
    asl
    adc rs_aggregate_span
    bcc .field_kind
.short:
    asl
    asl
    asl
    clc
    adc rs_walk_next,x
.field_kind:
} else {
    lda rs_walk_next,x
    cmp rs_fields,x
    beq .finish
    asl
    asl
    asl
    clc
    adc rs_walk_next,x
}
    adc #record_schema_name_bytes
    tay
    inc rs_walk_next,x
    lda rs_fields_lo,x
    sta rs_left
    lda rs_fields_hi,x
    sta rs_left+1
    lda (rs_left),y
!ifdef record_schema_aggregate_fields {
    cmp #record_schema_field_string
    bcs .visit
}
    cmp #2
    bcc .visit
    sbc #2
    tay
    lda rs_walk_next,y
    bmi .visit
    txa
    sta rs_walk_parent,y
    tya
    tax
    bpl .visit
.finish:
    cpx rs_index
    bne .invalid
    inc rs_index
    lda #$ff
    sta rs_walk_next,x
    lda rs_walk_parent,x
    tax
    bpl .visit
    rts
.invalid:
    jmp record_schema_invalid

}

; Set an exclusive end. A supplied interval must fit within the CPU
; address space and the 511-byte object payload.
!zone record_schema_bounds
record_schema_bounds:
    cpx #2
    bcs .invalid
    clc
    adc record_schema_source
    sta rs_end
    txa
    adc record_schema_source+1
    bcs .invalid
    sta rs_end+1
    lda record_schema_source
    sta rs_cursor
    lda record_schema_source+1
    sta rs_cursor+1
    clc
.invalid:
    rts

!ifdef record_schema_aggregate_fields {
; A is the wire kind. The three shape bytes hold string capacity or
; the inclusive element span followed by the little-endian lower bound.
; Return the packed byte width with carry clear. No endpoint can wrap.
!zone record_schema_aggregate_width
record_schema_aggregate_width:
    cmp #record_schema_field_string
    beq .string
    cmp #record_schema_field_byte_array
    beq .array
    cmp #record_schema_field_word_array
    bne .invalid
.array:
    tax
    lda rs_aggregate_span
    cmp #record_schema_max_width
    bcs .invalid
    adc rs_aggregate_lower         ; CMP left carry clear for a valid span
    lda rs_aggregate_lower+1
    adc #0
    bcs .invalid
    lda rs_aggregate_span
    adc #1
    cpx #record_schema_field_word_array
    bne .width
    asl
    jmp .width
.string:
    lda rs_aggregate_lower
    ora rs_aggregate_lower+1
    bne .invalid
    lda rs_aggregate_span
    beq .invalid
    cmp #record_schema_max_width
    bcs .invalid
    adc #1
.width:
    cmp #record_schema_max_width+1
    rts
.invalid:
    sec
    rts

; A is the byte offset of an existing ten-byte Parse field row.
; X returns the side-table offset for its four-byte shape.
!ifndef record_schema_omit_aggregate_slot {
record_schema_aggregate_slot:
    ldx #$fc
    sec
-   inx
    inx
    inx
    inx
    sbc #record_schema_parse_field_bytes
    bcs -
    rts
}
}

!ifndef record_schema_encode_only {
!zone read_record_schema_byte
read_record_schema_byte:
    lda rs_cursor
    cmp rs_end
    bne .read
    lda rs_cursor+1
    cmp rs_end+1
    beq .invalid
.read:
    ldy #0
    lda (rs_cursor),y
    inc rs_cursor
    bne +
    inc rs_cursor+1
+   ora #0
    rts
.invalid:
    jmp record_schema_invalid

!ifndef record_schema_skip_compare {
; Both operands have passed validation in their current backing.
; Source and other pointers remain unchanged. Carry clear means exact
; identity and layout. Compare full bytes to avoid accepting collisions.
!zone compare_record_schemas
compare_record_schemas:
    cmp record_schema_other_length
    bne .different
    cpx record_schema_other_length+1
    bne .different
    jsr record_schema_bounds
    bcs .different
    lda record_schema_other
    sta rs_right
    lda record_schema_other+1
    sta rs_right+1
    ldy #0
    ldx record_schema_other_length+1
    beq .tail
.page:
    lda (rs_cursor),y
    cmp (rs_right),y
    bne .different
    iny
    bne .page
    inc rs_cursor+1
    inc rs_right+1
.tail:
    cpy record_schema_other_length
    beq .equal
    lda (rs_cursor),y
    cmp (rs_right),y
    bne .different
    iny
    bne .tail
.equal:
    clc
    rts
.different:
    sec
    rts
}
}

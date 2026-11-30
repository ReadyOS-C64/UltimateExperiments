; Versioned public record directory, independent of its enclosing image.
; [count][count * (name[8], offset:u16)][size:u16,schema...]
; Exact extents and dense first use make the directory independently
; checkable. A later alias can reuse an earlier entry's offset.
;
; record_annex_source points to an immutable directory. A/X is its
; length and record_schema_other points to the module name. Carry
; clear returns the directory count in A. The caller supplies a
; separate scratch interval for the counters below.
record_annex_entry_bytes = record_schema_name_bytes+2
record_annex_max_entries = record_schema_max_types
record_annex_source = record_annex_zp
annex_entry = record_annex_source+2
annex_cursor = annex_entry+2
annex_end = annex_cursor+2
annex_offsets_lo = record_annex_work
annex_offsets_hi = annex_offsets_lo+record_annex_max_entries
annex_count = annex_offsets_hi+record_annex_max_entries
annex_index = annex_count+1
annex_check = annex_index+1
annex_saved_sp = annex_check+1
annex_span = annex_saved_sp+1
!ifdef object_record_forwarded {
record_annex_forwarded = annex_span+2
record_annex_base_end = record_annex_forwarded+1
} else {
record_annex_base_end = annex_span+2
}
!ifdef record_signature_annex {
record_annex_signed = record_annex_base_end
record_annex_code_page = record_annex_signed+1
annex_header_bytes = record_annex_code_page+1
annex_unnamed = annex_header_bytes+1
record_annex_work_end = annex_unnamed+1
} else {
record_annex_work_end = record_annex_base_end
}

!ifndef record_schema_encode_only {
!zone validate_record_annex
validate_record_annex:
    stx rs_end+1
    tsx
    stx annex_saved_sp
    ldx rs_end+1
    pha
    lda record_annex_source
    sta record_schema_source
    lda record_annex_source+1
    sta record_schema_source+1
    pla
    jsr record_schema_bounds
!ifdef record_signature_annex {
    bcc +
    jmp record_annex_invalid
+
} else {
    bcs .bad
}
    ldy #0
    lda rs_cursor
    cmp rs_end
    bne .count
    lda rs_cursor+1
    cmp rs_end+1
    beq .bad
.count:
!ifdef record_signature_annex {
    jsr read_signature_annex_counts
} else {
    lda (rs_cursor),y
    cmp #1
    bcc .bad
    cmp #record_annex_max_entries+1
    bcs .bad
    sta annex_count
}
    asl
    sta annex_span
    asl
    asl
    adc annex_span
!ifdef record_signature_annex {
    adc annex_header_bytes
} else {
    adc #1                       ; count takes one byte
}
    clc
    adc record_annex_source
    sta annex_cursor
    lda record_annex_source+1
    adc #0
    bcs .bad
    sta annex_cursor+1
    lda rs_end
    sta annex_end
    lda rs_end+1
    sta annex_end+1
    jsr annex_remaining
    bcc .bad
    lda record_annex_source
    clc
!ifdef record_signature_annex {
    adc annex_header_bytes
} else {
    adc #1
}
    sta annex_entry
    lda record_annex_source+1
    adc #0
    sta annex_entry+1
    lda #0
    sta annex_index
!ifdef record_signature_annex {
    lda annex_count
    beq .unnamed
}
.entry:
    jsr check_annex_entry
    lda annex_entry
    clc
    adc #record_annex_entry_bytes
    sta annex_entry
    bcc +
    inc annex_entry+1
+   inc annex_index
    lda annex_index
    cmp annex_count
    bne .entry
!ifdef record_signature_annex {
.unnamed:
    lda signature_layout_root_count
    sta signature_layout_next_anonymous
.next_unnamed:
    lda annex_unnamed
    beq .extent
    jsr check_schema_packet
    dec annex_unnamed
    bne .next_unnamed
.extent:
}
    jsr annex_remaining
    bcc .bad
    ora annex_span+1
    bne .bad
    lda annex_count
    clc
    rts
.bad:
}
record_annex_invalid:
    ldx annex_saved_sp
    txs
    sec
    rts

!ifndef record_schema_encode_only {
!ifdef record_signature_annex {
; In the signature form, a second count gives the number of dense
; schema-only packets after the named roots. They have no name rows.
!zone read_signature_annex_counts
read_signature_annex_counts:
    lda #0
    sta signature_layout_root_count
    sta annex_unnamed
    lda #1
    sta annex_header_bytes
    lda annex_saved_sp
    sta rs_saved_sp
    jsr read_record_schema_byte
    cmp #record_annex_max_entries+1
    bcs .bad
    sta annex_count
    ldx record_annex_signed
    bne .signed
    cmp #1
    bcc .bad
    rts
.signed:
    inc annex_header_bytes
    jsr read_record_schema_byte
    cmp #signature_layout_max_roots+1
    bcs .bad
    sta annex_unnamed
    ora annex_count
    beq .bad
    lda annex_count
    rts
.bad:
    jmp record_annex_invalid

; The cursor identifies a first-use named packet or the next schema-
; only packet. Save its code-relative length-word offset for Link.
!zone collect_signature_root
collect_signature_root:
    lda record_annex_signed
    beq .done
    ldx signature_layout_root_count
    cpx #signature_layout_max_roots
    bcs .bad
    lda annex_cursor
    sta signature_layout_roots_lo,x
    lda annex_cursor+1
    sec
    sbc record_annex_code_page
    cmp #2
    bcs .bad
    sta signature_layout_roots_hi,x
    inc signature_layout_root_count
.done:
    rts
.bad:
    jmp record_annex_invalid
}

; Directory bounds were checked before reading any fixed-size entry.
!zone check_annex_entry
check_annex_entry:
    lda annex_entry
    sta rs_cursor
    sta rs_left
    lda annex_entry+1
    sta rs_cursor+1
    sta rs_left+1
    ; Name validation shares the schema byte reader. A rejection must
    ; unwind the annex call, including any nested routine frames.
    lda annex_saved_sp
    sta rs_saved_sp
    lda annex_end
    sta rs_end
    lda annex_end+1
    sta rs_end+1
    jsr validate_record_schema_name
    lda record_annex_source
    clc
!ifdef record_signature_annex {
    adc annex_header_bytes
} else {
    adc #1
}
    sta rs_right
    lda record_annex_source+1
    adc #0
    sta rs_right+1
    lda annex_index
    sta annex_check
    beq .offset
.name:
    ldy #record_schema_name_bytes-1
    jsr compare_record_schema_key
    beq .invalid
    lda rs_right
    clc
    adc #record_annex_entry_bytes
    sta rs_right
    bcc +
    inc rs_right+1
+   dec annex_check
    bne .name
.offset:
    ldx annex_index
    ldy #record_schema_name_bytes
    lda (annex_entry),y
    sta annex_offsets_lo,x
    iny
    lda (annex_entry),y
    sta annex_offsets_hi,x
    cmp #2
    bcs .invalid
    lda annex_offsets_lo,x
    clc
    adc record_annex_source
    sta record_schema_source
    lda annex_offsets_hi,x
    adc record_annex_source+1
    bcs .invalid
    sta record_schema_source+1
    cmp annex_cursor+1
    bne .prior
    lda record_schema_source
    cmp annex_cursor
    beq check_annex_schema
.prior:
    ; Only an exact prior offset is a legal alias. Interior pointers,
    ; future records and unused bytes are excluded.
    cpx #0
    beq .invalid
    dex
    lda annex_offsets_lo,x
    ldy annex_index
    cmp annex_offsets_lo,y
    bne .prior
    lda annex_offsets_hi,x
    cmp annex_offsets_hi,y
    bne .prior
    rts
.invalid:
    jmp record_annex_invalid

!zone check_annex_schema
check_annex_schema:
!ifdef record_signature_annex {
    jsr check_schema_packet
    jmp check_schema_publish_key

check_schema_packet:
    jsr collect_signature_root
}
    jsr annex_remaining
!ifdef object_record_forwarded {
    bcs +
.bad_packet:
    jmp record_annex_invalid
+   
} else {
    bcc .invalid
}
    ldx annex_span+1
    bne +
    cmp #3
!ifdef object_record_forwarded {
    bcc .bad_packet
} else {
    bcc .invalid
}
+   ldy #1
    lda (annex_cursor),y
    cmp #2
!ifdef object_record_forwarded {
    bcs .bad_packet
} else {
    bcs .invalid
}
    tax
    dey
    lda (annex_cursor),y
    ; Consume the length word and then the checked schema bytes.
    pha
    lda annex_cursor
    clc
    adc #2
    sta record_schema_source
    lda annex_cursor+1
    adc #0
    sta record_schema_source+1
    pla
    clc
    adc record_schema_source
    sta annex_cursor
    txa
    adc record_schema_source+1
    bcs .invalid
    sta annex_cursor+1
    jsr annex_remaining
    bcc .invalid
    lda annex_cursor
    sec
    sbc record_schema_source
    pha
    lda annex_cursor+1
    sbc record_schema_source+1
    tax
    pla
    jsr validate_record_schema
    bcs .invalid
!ifdef record_value_leaf_validation {
    ldx signature_layout_root_count
    beq +
    tya
    sta signature_layout_leaf_counts-1,x
+
}
!ifdef record_signature_annex {
    rts
check_schema_publish_key:
}
    ldx rs_count
    lda rs_keys_lo-1,x
    sta rs_left
    lda rs_keys_hi-1,x
    sta rs_left+1
    lda record_schema_other
    sta rs_right
    lda record_schema_other+1
    sta rs_right+1
    ldy #record_schema_name_bytes-1
    jsr compare_record_schema_key
!ifdef object_record_forwarded {
    beq .local
    lda record_annex_forwarded
    beq .invalid
    rts
.local:
} else {
    bne .invalid
}
    lda rs_left
    clc
    adc #record_schema_name_bytes
    sta rs_left
    bcc +
    inc rs_left+1
+   lda annex_entry
    sta rs_right
    lda annex_entry+1
    sta rs_right+1
    ldy #record_schema_name_bytes-1
    jsr compare_record_schema_key
    bne .invalid
    rts
.invalid:
    jmp record_annex_invalid

}
annex_remaining:
    lda annex_end
    sec
    sbc annex_cursor
    sta annex_span
    lda annex_end+1
    sbc annex_cursor+1
    sta annex_span+1
    lda annex_span
    rts

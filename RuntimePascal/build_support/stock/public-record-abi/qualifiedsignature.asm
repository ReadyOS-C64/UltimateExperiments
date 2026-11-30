; The gate index comes from name lookup in the live export directory.
; The cached image has passed publication validation and matched its
; saved checksum and unit name. Use the checked roots from its annex.
qualified_signature_pointer = annex_entry
!zone import_published_record_signature
.bad:
    lda #err_cache
    sec
    rts
import_published_record_signature:
    lda qualified_directory_size
    ldx qualified_directory_size+1
    jsr validate_record_annex
    bcs .bad
    lda qualified_import_gate
    lsr
    lsr
    tax
    dex
    jsr typed_shape_registry_read
    cpx #2
    bcs .bad
    sta qualified_signature_pointer
    txa
    clc
    adc #>qualified_object
    sta qualified_signature_pointer+1
    lda qualified_import_wire
    sta .low+1
    lda qualified_import_wire+1
    sta .high
    lda #0
    sta header_record_low
    sta header_record_high
    sta .ordinal+1
!ifdef native_fixed_array_signatures {
    ldx #15
-   sta header_fixed_array_shapes,x
    dex
    bpl -
}
    lda #2
    sta .reference+1
    lda #4
    sta .lanes+1
.next:
.low:
    lda #0
!ifdef native_string_signature_rows {
    and #15
    cmp #typed_bounded_string_argument
    beq .reference
}
    and #record_argument_kind_mask
    cmp #12
    bne .advance
!ifdef native_string_signature_rows {
    clc
}
.reference:
    ldy #0
    lda (qualified_signature_pointer),y
    pha
    iny
    lda (qualified_signature_pointer),y
    tax
    iny
    sty .reference+1
    pla
!ifdef native_string_signature_rows {
    bcs .capacity
}
    jsr lookup_qualified_signature_root
    bcs .bad
    jsr read_qualified_schema_packet
    jsr materialize_qualified_root
    bcs .return
.lanes:
    lda #0
    ldy #max_args
    cmp #1
    beq .pack
.ordinal:
    ldy #0
    inc .ordinal+1
.pack:
    tya
    lsr
    tay
    txa
    bcc .store
    asl
    asl
    asl
    asl
.store:
    ora header_record_low,y
    sta header_record_low,y
!ifdef native_string_signature_rows {
    jmp .advance
.capacity:
!ifdef native_fixed_array_signatures {
    cpx #0
    beq +
    lda #0                      ; an array clears the string capacity
+
}
    tay
    lda #max_args+1
    sbc .lanes+1
    tax
    tya
    sta header_string_capacity,x
    ; A qualified Assembly call can read these lanes again after the
    ; Parse loan ends. The CPU writes to the RAM beneath KERNAL ROM.
    txa
    eor qualified_import_gate    ; the standalone graph marks its gate with bit 0
    tax
    tya
    sta asm_bounded_gate_rows-4,x
!ifdef native_fixed_array_signatures {
    beq .retain_array
}
}
.advance:
    ldy #4
.shift:
    lsr .high
    ror .low+1
    dey
    bne .shift
    dec .lanes+1
    bne .next
    clc
.return:
    rts
.high: !byte 0

!ifdef native_fixed_array_signatures {
; X is the position XOR the gate marker, as used by the string table.
; Preserve the full two-word shape for source and native Assembly
; qualification. The checked group guarantees the extra word is present.
.retain_array:
    txa
    eor qualified_import_gate
    asl
    asl
    tax
    lda qualified_import_gate
    and #$fc                    ; remove the standalone graph flag
    sec
    sbc #4                      ; convert the one-based marker
    asl
    asl
    sta .gate+1
    lda #>fixed_array_gate_rows
    adc #0
    sta .gate+2
    ldy .reference+1
    dey
    dey
.shape:
    lda (qualified_signature_pointer),y
    sta header_fixed_array_shapes,x
.gate:
    sta fixed_array_gate_rows,x
    iny
    inx
    txa
    and #3
    bne .shape
    sty .reference+1
    jmp .advance
}

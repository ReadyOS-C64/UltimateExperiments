; A bounded position consumes one extension word in the same order as
; the nominal Record references. Keep the root list for annex encoding.
!ifdef native_fixed_array_signatures {
    !source "fixed-array-row-address.asm"
    !source "fixed-array-wire-publisher.asm"
} else {
!zone read_bounded_wire_header
read_bounded_wire_header:
    sty .body+1
    jsr read_record_signature_header
    lda signature_group_descriptor
    sta signature_group_arguments
    lda signature_group_descriptor+1
    sta signature_group_arguments+1
    lda #<signature_group_roots
    sta .root+1
    ldy #0
    sty signature_wire_count
.body:
    lda #0
    asl
    asl
    tax
.lane:
    lda bounded_signature_rows,x
    beq .nominal
    pha
    lda signature_group_descriptor
    ora .low_masks,y
    sta signature_group_descriptor
    lda signature_group_descriptor+1
    ora .high_masks,y
    sta signature_group_descriptor+1
    inc signature_emit_has_capacity
    pla
    bne .word
.nominal:
    lda signature_group_arguments
    and #record_argument_kind_mask
    cmp #record_pointer_nibble
    bne .shift
.root:
    lda signature_group_roots
    inc .root+1
.word:
    stx .row+1
    ldx signature_wire_count
    sta signature_wire_words,x
    inc signature_wire_count
.row:
    ldx #0
.shift:
    lda #8
-   lsr signature_group_arguments+1
    ror signature_group_arguments
    lsr
    bne -
    inx
    iny
    cpy #max_args+1
    bcc .lane
    rts
.low_masks:  !byte $0f,$f0,0,0
.high_masks: !byte 0,0,$0f,$f0
}

; The import keys' unit and member already match. A and the key at Y
; identify two alias rows. Preserve the key cursor for the other checks.
!zone compare_bounded_import_capacity
compare_bounded_import_capacity:
    sty .restore_y+1
    sec
    sbc #typed_body_marker
    tax
    lda emitter_imports,y
    sec
    sbc #typed_body_marker
    tay
    lda #max_args+1
    sta .count
.next:
    lda bounded_signature_rows,x
    cmp bounded_signature_rows,y
    bne .different
    inx
    iny
    dec .count
    bne .next
!ifdef native_fixed_array_signatures {
    ; The string pass left both indexes at the next row. Recover the
    ; two ordinals to compare all four array lanes, including results.
    txa
    pha
    tya
    lsr
    lsr
    tax
    dex
    jsr fixed_array_signature_row
    sta .right+1
    sty .right+2
    pla
    lsr
    lsr
    tax
    dex
    jsr fixed_array_signature_row
    sta .left+1
    sty .left+2
    ldx #15
.arrays:
.left:
    lda fixed_array_alias_rows,x
.right:
    cmp fixed_array_alias_rows,x
    bne .different
    dex
    bpl .arrays
}
    clc
    bcc .restore_y
.different:
    sec
.restore_y:
    ldy #0
    rts
.count: !byte 0

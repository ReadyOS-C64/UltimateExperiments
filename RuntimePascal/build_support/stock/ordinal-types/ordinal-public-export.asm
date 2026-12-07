; Prepare public ordinal routines for the native typed trailer writer.
; Body and local-call signatures retain the established scalar format.
; The caller has finished Parse and mapped the checked descriptor arena.
!zone promote_ordinal_exports
promote_ordinal_exports:
    ldx #0
    lda #<exports+8
    sta .export+1
    cpx m_exports
    bne .next
    rts
.next:
    txa
    asl
    asl
    tay
    lda ordinal_callable_rows,y
    ora ordinal_callable_rows+1,y
    ora ordinal_callable_rows+2,y
    ora ordinal_callable_rows+3,y
    beq .advance
    sty .lane+1
.export:
    lda meta
    pha
    and #signature_type_mask
    beq .existing
    pla
    pha
    bpl +
    lda #typed_result_boolean
    bne ++
+   and #signature_type_mask
++  asl
    asl
    asl
    asl
    sta header_high,x
    lda #0
    sta header_low,x
    pla
    and #signature_arity_mask
    lsr
    lsr
    sta body_argument_words,x
    beq .marker
    sta .left+1
    lda #0
    sta .position+1
.lane:
    ldy #0
    lda ordinal_callable_rows,y
    beq .word
    tay
    lda ordinal_buffer,y
    cmp #ordinal_word_range
    beq .word
    lda #typed_argument_byte
    bne .kind
.word:
    lda #typed_argument_word
.kind:
.position:
    ldy #0
    beq .lower
    dey
    bne .upper
    asl
    asl
    asl
    asl
.lower:
    ora header_low,x
    sta header_low,x
    bne .next_lane
.upper:
    ora header_high,x
    sta header_high,x
.next_lane:
    inc .lane+1
    inc .position+1
    dec .left+1
.left:
    lda #0
    bne .lane
.marker:
    txa
    asl
    asl
    clc
    adc #typed_body_marker
    ldy .export+1
    sta meta,y
    bne .advance
.existing:
    pla
.advance:
    lda .export+1
    clc
    adc #10
    sta .export+1
    inx
    cpx m_exports
    bcs .done
    jmp .next
.done:
    rts

; Fill the canonical lane map. Interned import references are already
; parked at the import lane indices by the Generate intern hook.
; Return zero when no lane requires a public ordinal trailer.
!zone prepare_ordinal_public_lanes
prepare_ordinal_public_lanes:
    lda m_exports
    asl
    asl
    sta .exports+1
    lda m_imports
    asl
    asl
    ora #ordinal_annex_import_bit
    sta .end+1
    lda #0
    ldx #ordinal_annex_lane_count-1
.clear:
    sta ordinal_annex_lanes,x
    cpx #ordinal_annex_import_bit
    bcc .clear_ref
    cpx .end+1
    bcc .keep_import
.clear_ref:
    sta ordinal_publish_lane_refs,x
.keep_import:
    dex
    bpl .clear
    sta .present+1
    tax
.exports:
    cpx #0
    beq .imports
    lda ordinal_callable_rows,x
    jsr .write
    inx
    bne .exports
.imports:
    ldx #ordinal_annex_import_bit
.end:
    cpx #0
    beq .done
    lda ordinal_publish_lane_refs,x
    jsr .write
    inx
    bne .end
.done:
.present:
    lda #0
    rts
.write:
    sta ordinal_publish_lane_refs,x
    beq .advance
    tay
    lda ordinal_buffer,y
    cmp #ordinal_word_range
    bne .byte
    lda #$82
    bne .width
.byte:
    lda #$81
.width:
    sta .present+1
.advance:
    sta ordinal_annex_lanes,x
    rts

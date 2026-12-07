; Check the ordinal portion of an explicit source alias before the
; native declaration claims a key. Link still checks its scalar shape.
!macro normalize_ordinal_alias_argument .lane,.header,.mask,.byte_kind {
    ldy ordinal_header_refs+.lane
    beq +
    lda ordinal_buffer,y
    cmp #ordinal_word_range
    beq +
    lda .header
    and #.mask
    ora #.byte_kind
    sta .header
+
}

!zone verify_public_ordinal_external
verify_public_ordinal_external:
    lda extern_count
    cmp #max_imports
    bcc +
    lda #err_limit
    jmp abort
+   lda ordinal_header_refs
    ora ordinal_header_refs+1
    ora ordinal_header_refs+2
    ora ordinal_header_refs+3
    bne +
    ldx #0
    jmp write_visible_ordinal_alias
+
    lda cursor
    pha
    lda source_read+2
    pha
    lda name_source
    pha
    lda name_source+1
    pha
    ldx #7
-   lda ident,x
    pha
    dex
    bpl -
    jsr qualified_name
    jsr find_ordinal_export
    bcs .mismatch
    jsr ordinal_compiler_public_marker
    bcs .mismatch
    pha
    jsr invoke_ordinal_qualification
    bcs .error
    jsr compare_public_ordinal_header
    bcc .matched
.mismatch:
    jmp syntax_at_name
.error:
    jmp abort
.matched:
    pla
    sta .gate+1
    ldx #0
-   pla
    sta ident,x
    inx
    cpx #8
    bcc -
    pla
    sta name_source+1
    pla
    sta name_source
    pla
    sta source_read+2
    pla
    sta cursor
    ; Native Pascal can encode all-word headers as legacy signatures.
    ; Give this alias its own typed marker without changing its shape.
    lda header_descriptor+1
    bne .normalize
    lda declared_type
    bmi .boolean
    and #signature_type_mask
    bpl .result
.boolean:
    lda #typed_result_boolean
.result:
    asl
    asl
    asl
    asl
    ldx declaration_arity
    cpx #3
    bne +
    ora #typed_argument_word
+   sta header_descriptor+1
.normalize:
    +normalize_ordinal_alias_argument 0,header_descriptor,$f0,typed_argument_byte
    +normalize_ordinal_alias_argument 1,header_descriptor,$0f,typed_argument_byte*16
    +normalize_ordinal_alias_argument 2,header_descriptor+1,$f0,typed_argument_byte
.gate:
    ldx #0
    jmp write_visible_ordinal_alias

; Both lane refs come from the current descriptor arena. An identical
; byte layout cannot make descriptors from distinct enum roots equal.
!zone compare_public_ordinal_header
compare_public_ordinal_header:
    ldx #0
.lane:
    lda ordinal_header_refs,x
    cmp ordinal_import_row,x
    beq .next
    cmp #0
    beq .bad
    tay
    lda ordinal_import_row,x
    beq .bad
    stx .index+1
    tax
    lda ordinal_buffer-1,x
    cmp ordinal_buffer-1,y
    bne .bad
    lda ordinal_buffer-2,x
    cmp ordinal_buffer-2,y
    bne .bad
    sta .length
.bytes:
    lda ordinal_buffer,x
    cmp ordinal_buffer,y
    bne .bad
    inx
    iny
    dec .length
    bne .bytes
.index:
    ldx #0
.next:
    inx
    cpx #4
    bcc .lane
    clc
    rts
.bad:
    sec
    rts
.length: !byte 0

!zone read_visible_ordinal_alias
read_visible_ordinal_alias:
    ldy #$91
    bne .open
write_visible_ordinal_alias:
    ldy #$90
    lda extern_count
.open:
    pha
    lda $01
    sta .port+1
    ora #$05
    sta $01
    pla
    cpy #$90
    beq .save
    jsr read_ordinal_alias_gate
    bcc .restore
    bcs .failed
.save:
    jsr save_ordinal_alias_gate
    bcs .failed
.restore:
    pha
.port:
    lda #0
    sta $01
    pla
    rts
.failed:
    lda #err_reu
    bcs .restore

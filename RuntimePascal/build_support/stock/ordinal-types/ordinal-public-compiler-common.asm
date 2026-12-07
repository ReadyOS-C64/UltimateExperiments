!zone ordinal_public_compiler_common
ordinal_compiler_public_marker:
    tay
    cmp #4
    bcc .invalid_marker
    cmp #typed_body_marker
!ifdef ordinal_public_alias_rows {
    bcs .alias
} else {
    bcs .invalid_marker
}
    and #3
    bne .invalid_marker
    tya
    rts
!ifdef ordinal_public_alias_rows {
.alias:
    sbc #typed_body_marker+4*max_bodies
    bcc .invalid_marker
    lsr
    bcs .invalid_marker
    lsr
    bcs .invalid_marker
    cmp #max_imports
    bcs .invalid_marker
    jsr read_ordinal_alias_gate
    bcs .invalid_marker
    cmp #4
    bcc .invalid_marker
    clc
    rts
}
.invalid_marker:
    sec
    rts

ordinal_compiler_any_refs:
    lda ordinal_import_row
    ora ordinal_import_row+1
    ora ordinal_import_row+2
    ora ordinal_import_row+3
    rts

; The visible coordinator already masks interrupts and retains KERNAL
; RAM. Only these short leaf operations take I/O out of the map.
ordinal_compiler_open_data:
    lda $01
    sta .port+1
    and #$fc
    sta $01
    rts
ordinal_compiler_close_data:
    pha
.port:
    lda #0
    sta $01
    pla
    rts

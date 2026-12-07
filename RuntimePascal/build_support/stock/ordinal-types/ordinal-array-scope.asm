; The checked packet contains private array syntax only. Return from a
; lexer error through the same cleanup as a successful bounds read.
!zone ordinal_array_entry
ordinal_array_entry:
!ifdef ordinal_array_nominal {
    sta .action+1
}
    lda parse_sp
    pha
    lda $01
    pha
    and #$fc
    sta $01
    tsx
    dex
    dex
    stx parse_sp
!ifdef ordinal_array_nominal {
.action:
    lda #0
    jsr .dispatch
} else {
    jsr read_named_array_domain
}
    tay                          ; the coordinator restores N and Z from Y
    pla
    sta $01
    pla
    sta parse_sp
    tya
    rts

!ifdef ordinal_array_nominal {
.dispatch:
    cmp #array_write_alias
    bne +
    jmp save_ordinal_array_alias
+   cmp #array_read_alias
    bne +
    jmp load_ordinal_array_alias
+   cmp #array_unit_index
    bne +
    jmp parse_owned_nominal_subscript
+   cmp #array_record_unit
    bne +
    jmp record_ordinal_unit_arrays
+   cmp #array_check_actual
    bne +
    jmp guard_owned_array_actual
+   cmp #array_normalize_geometry
    bne +
    jmp normalize_ordinal_array_geometry
+   cmp #array_record_frame
    bne +
    jmp record_ordinal_frame_arrays
+   cmp #array_frame_index
    bne +
    jmp parse_frame_nominal_subscript
+   cmp #array_restore_frame
    bne +
    jmp mount_nominal_frame_callbacks
+   jmp read_named_array_domain
}

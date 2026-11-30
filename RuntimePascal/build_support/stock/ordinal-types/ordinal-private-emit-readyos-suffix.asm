; Execute from the checked indexed Build loan. Restore the fragment
; beside its ordinary indexed tail before the packed overlay reload.
!zone ordinal_restore_emit_suffix
ordinal_restore_emit_suffix:
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldy #ordinal_emit_suffix_bytes-1 ; X selects the native Emit tail descriptor
.byte:
    lda ordinal_emit_suffix_ram,y
    sta ordinal_emit_suffix_stage,y
    dey
    bpl .byte
    pla
    sta $01
    plp
    jmp read_dispatch_data

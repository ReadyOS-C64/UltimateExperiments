; Park the old schema boundary at the start of the ordinal footer.
; Return its Record flag in A. The initial size comes from the array
; initializer validator and is already within the candidate image.
!zone open_ordinal_guard_footer
open_ordinal_guard_footer:
    lda schema_extent
    sec
    sbc #3
    sta schema_extent
    sta record_schema_source
    lda schema_extent+1
    sbc #0
    bcc .bad
    sta schema_extent+1
    clc
    adc object_code_page
    bcs .return
    sta record_schema_source+1
    ldy #2
    lda (record_schema_source),y
    dey
    ora (record_schema_source),y
    bne .bad
    dey
    lda (record_schema_source),y
    cmp #2
    bcs .return
    pha
    jsr install_ordinal_link_guard
    pla
.return:
    rts
.bad:
    sec
    rts

; The aggregate qualifier stops below this page and the Record Run
; stock ends at $dc00. The visible Link entry is in the active typed
; validator loan, which owns restoration of its entire extent.
ordinal_guard_link_ram = $df10
ordinal_guard_reserve_page = $4c00
install_ordinal_link_guard:
    php
    sei
    lda $01
    pha
    and #$fc
    sta $01
    ldx #end_link_worker-validate_ordinal_guard-1
-   lda seed_ordinal_link_worker,x
    sta ordinal_guard_link_ram,x
    dex
    bpl -
    ldx #end_ordinal_link_gate-ordinal_link_gate-1
-   lda seed_ordinal_link_gate,x
    sta ordinal_link_gate,x
    dex
    bpl -
    pla
    sta $01
    plp
    rts

!if * > record_schema_work { !error "Ordinal codec helpers overlap live schema work" }

seed_ordinal_link_worker:
!pseudopc ordinal_guard_link_ram {
    !source "src/ordinal-guard-validate.asm"
end_link_worker:
}
seed_ordinal_link_gate:
!pseudopc ordinal_link_gate {
    !source "src/ordinal-guard-link-gate.asm"
}
!if end_link_worker > $e000 { !error "Ordinal Link guard crosses its shadow page" }
!if end_ordinal_link_gate > typed_abi_end { !error "Ordinal Link gateway crosses the typed loan" }
!if * > schema_extent | * > schema_saved_zp { !error "Opening the codec would overwrite the guard seed" }

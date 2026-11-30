; Mounted before Pascal Emit starts. Both the normal return and
; abort_emit land here before the decoded Record tool is parked.
!zone emit_with_record_assignment_loan
emit_with_record_assignment_loan:
    jsr swap_record_assignment_emit
    jsr .candidate
    php
    pha
    jsr swap_record_assignment_emit
    pla
    plp
    rts
.candidate:
!ifdef native_string_signature_rows {
    php
    sei
    ldy $01
    tya
    and #$fd
    sta $01
    jsr copy_bounded_emit_veneer
    sty $01
    plp
}
    tsx
    stx emit_sp
    jmp emit_pascal_continue

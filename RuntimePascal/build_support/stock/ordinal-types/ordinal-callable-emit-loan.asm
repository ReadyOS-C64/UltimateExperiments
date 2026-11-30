; Install this driver only after Pascal Emit mounts. It borrows inactive
; assembly code and the retired Parse capsule's hidden pages.
; The canonical emitter's saved abort frame always returns here.
!zone ordinal_emit_source_loan
ordinal_emit_source_loan:
!ifdef ordinal_emit_footer_check {
    ldx #2
.check_footer:
    lda append_array_initial,x
    cmp .footer_instructions,x
    bne .bad_footer
    dex
    bpl .check_footer
}
!ifdef ordinal_emit_prepare_seed {
    ; The signed seed loader can use the saved source span for checksum
    ; and expansion. Preserve source even if the packet check fails.
    jsr .open_hidden
    ldx #0
.save_source:
    !for .page, 0, ordinal_emit_loan_pages-1 {
        lda ordinal_emit_gate_ram+$100*.page,x
        sta ordinal_emit_source_shadow+$100*.page,x
    }
    inx
    bne .save_source
    jsr .close_hidden
    jsr ordinal_emit_prepare_seed
    bcs .release
    jsr .open_hidden
    ldx #0
.checkout:
    !for .page, 0, ordinal_emit_loan_pages-1 {
        lda ordinal_emit_gate_seed+$100*.page,x
        sta ordinal_emit_gate_ram+$100*.page,x
    }
    inx
    bne .checkout
    jsr .close_hidden
} else {
    php
    sei
    lda $01
    pha
    and #$f8
    sta $01
    ldx #0
.checkout:
    !for .page, 0, ordinal_emit_loan_pages-1 {
        lda ordinal_emit_gate_ram+$100*.page,x
        sta ordinal_emit_source_shadow+$100*.page,x
        lda ordinal_emit_gate_seed+$100*.page,x
        sta ordinal_emit_gate_ram+$100*.page,x
    }
    inx
    bne .checkout
    pla
    sta $01
    plp
}
!ifdef ordinal_emit_footer_entry {
    ldy #5
    jsr .rewrite_footer
}
    jsr ordinal_emit_stock_entry
!ifdef ordinal_emit_prepare_seed {
.release:
}
    php
    pha
!ifndef ordinal_emit_only_status {
    txa
    pha
}
!ifdef ordinal_emit_footer_entry {
!ifndef ordinal_emit_only_status {
    tya
    pha
}
    ldy #2
    jsr .rewrite_footer
!ifndef ordinal_emit_only_status {
    pla
    tay
}
}
!ifdef ordinal_emit_prepare_seed {
    jsr .open_hidden
} else {
    sei
    lda $01
    pha
    and #$f8
    sta $01
}
    ldx #0
.restore:
    !for .page, 0, ordinal_emit_loan_pages-1 {
        lda ordinal_emit_source_shadow+$100*.page,x
        sta ordinal_emit_gate_ram+$100*.page,x
    }
    inx
    bne .restore
!ifdef ordinal_emit_prepare_seed {
    jsr .close_hidden
} else {
    pla
    sta $01
}
!ifndef ordinal_emit_only_status {
    pla
    tax
}
    pla
    plp
    rts

!ifdef ordinal_emit_footer_entry {
!ifdef ordinal_emit_footer_check {
.bad_footer:
    lda #err_reu
    jmp fail
}
.rewrite_footer:
    ldx #2
.footer_byte:
    lda .footer_instructions,y
    sta append_array_initial,x
    dey
    dex
    bpl .footer_byte
    rts
.footer_instructions:
    !byte $ad
    !word array_image_length
    !byte $4c
    !word ordinal_emit_footer_entry
}

!ifdef ordinal_emit_prepare_seed {
; The optional seed installation uses two short, non-nested scopes.
.open_hidden:
    php
    sei
    pla
    sta .restore_irq+1
    lda $01
    sta .restore_map+1
    and #$f8
    sta $01
    rts
.close_hidden:
.restore_map:
    lda #0
    sta $01
.restore_irq:
    lda #0
    pha
    plp
    rts
}

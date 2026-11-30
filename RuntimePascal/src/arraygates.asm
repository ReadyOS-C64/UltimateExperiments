; The caller's slot is in Y along with the element width and operation.
; Each gate uses the same five-byte stride as the bulk-buffer gates.
array_gates:
!for mode, 0, 3 {
    !for slot, 0, max_modules-1 {
        ldy #mode*$40+slot
        jmp array_enter
    }
}
!if *-array_gates <> 4*max_modules*5 { !error "array gate stride mismatch" }

array_wide_gates:
!for slot, 0, max_modules-1 {
    ldy #slot
    jmp array_wide_enter
}

array_enter:
    lda $01
    pha
    and #$fe
    sta $01
    jsr array_access
    tay
    pla
    sta $01
    tya
    rts

array_wide_enter:
    lda $01
    pha
    and #$fe
    sta $01
    jsr array_access_wide
    tay
    pla
    sta $01
    tya
    rts

provider_bit: !byte 1,2,4,8,0,0,0,0
    !byte provider_buffer_transfer,provider_buffer_transfer
    !byte provider_buffer,provider_buffer
    !fill 8,provider_array

; The array capture gate returns the owner in bits 1–3. A pointer adds
; the arena selector in bits 0 and 6, giving scalar, low, and high space.
!zone access_borrowed_pointer
access_borrowed_pointer:
    tay
    txa
    and #$b0
    cmp #array_reference
    bne .invalid
    txa
    and #$0e
    lsr
    sta wide_array_slot
    txa
    and #$41
    cmp #$40
    bcc +
    sbc #$3e
+   tax
    tya
    jmp pointer_in_owner
.invalid:
    jmp invalid_pointer

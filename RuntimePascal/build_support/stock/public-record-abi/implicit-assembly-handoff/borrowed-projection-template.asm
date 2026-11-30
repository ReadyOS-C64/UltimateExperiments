.template:
!pseudopc .template {
    tay
    txa
    and #$f1
    cmp #$21
    beq .first_page
    cmp #$60
    bne .invalid
    tya
    clc
    !byte $69
.same_offset:
    !byte 0
    bcc .done
.invalid:
    lda #0
    tax
    beq .done
.first_page:
    tya
    clc
    !byte $69
.next_offset:
    !byte 0
    bcc .done
    tay
    txa
    eor #$41
    tax
    tya
.done:
}
.end:

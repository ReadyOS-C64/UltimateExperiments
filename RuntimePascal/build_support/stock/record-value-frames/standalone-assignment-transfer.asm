!zone record_assignment_transfer
!ifdef native_string_header_stock {
swap_record_assignment_emit:
    ldx #18
    bne .transfer
swap_record_assignment_parse:
    ldx #0
    jsr .transfer
    jsr .transfer
} else {
swap_record_assignment_parse:
    ldx #12
    jsr .transfer
    ldx #0
    beq .transfer
swap_record_assignment_emit:
    ldx #6
}
.transfer:
    ldy #5
.next:
    lda record_assignment_transfer_descriptors,x
    sta dma_c64,y
    inx
    dey
    bpl .next
    iny
    sty dma_len+1
    lda #$92
    jmp dma

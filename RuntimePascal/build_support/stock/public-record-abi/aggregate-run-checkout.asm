; The Run loader supplies the expected seal in A/X and the second
; block's offset in Y. Check all destinations before decoding.
!zone checkout_record_index_packet
checkout_record_index_packet:
    cmp record_index_packet_end-2
    bne .bad
    cpx record_index_packet_end-1
    bne .bad
    lda record_index_packet_stage
    cmp #<dispatch_banked_record_bound
    bne .bad
    lda record_index_packet_stage+1
    cmp #>dispatch_banked_record_bound
    bne .bad
    lda record_index_packet_stage,y
    cmp #<record_bound_vector
    bne .bad
    lda record_index_packet_stage+1,y
    cmp #>record_bound_vector
    bne .bad
!ifdef ordinal_runtime_gate {
    lda record_index_packet_stage+record_index_packet_ordinal_offset
    cmp #<ordinal_runtime_gate
    bne .bad
    lda record_index_packet_stage+record_index_packet_ordinal_offset+1
    cmp #>ordinal_runtime_gate
    bne .bad
}
    lda #<record_index_packet_stage
    sta dma_c64
    lda #>record_index_packet_stage
    sta dma_c64+1
    ldx #>record_index_packet_end
    jsr checksum_through_page
    bne .bad
    php
    sei
    lda $01
    pha
    and #$fc                     ; decoder reads backreferences beneath I/O
    sta $01
!ifdef ordinal_runtime_gate {
    lda #3
    jsr unpack_staged
} else {
    jsr unpack_two_staged_blocks
}
    pla
    sta $01
    plp
    clc
    rts
.bad:
    sec
    rts

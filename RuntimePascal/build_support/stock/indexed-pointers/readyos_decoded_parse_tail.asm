; Both entry addresses are inside a checked page borrowed before parsing.
* = decoded_parse_warm
    jmp .warm
!if * <> decoded_parse_cold { !error "decoded Parse cold entry moved" }
    jmp .cold

.warm:
    lda #>indexed_parse_stage
    sta dma_c64+1
    lda indexed_parse_end-2
    cmp #decoded_parse_head_sum
    bne .fallback
    lda indexed_parse_end-1
    cmp #decoded_parse_head_rolling
    bne .fallback
    ldx #>indexed_parse_end
    jsr checksum_through_page
    bne .fallback
    lda #$91
    jmp .transfer_head
.fallback:
    jmp read_indexed_parse_disk

.cold:
    jsr indexed_parse_heap_busy
    ora heap_page_end+indexed_parse_pages
    bne .packed
    lda #>indexed_parse_stage
    sta dma_c64+1
    jsr decode_indexed_parse_range_stock
    ldx #$90
    lda #>decoded_parse_tail_reu
    jsr transfer_decoded_parse_tail
    lda #$90
    jmp .transfer_head
.packed:
    jmp keep_packed_parse

.transfer_head:
    sta .command+1
    lda host_reu_bank
    sta dma_reu+2
    ldx #0
.next:
    lda #<decoded_parse_descriptors
    ldy #>decoded_parse_descriptors
    jsr prepare_selected_descriptor
.command:
    lda #0
    jsr dma
    tya
    tax
    cpx #decoded_parse_descriptors_end-decoded_parse_descriptors
    bcc .next
    clc
    rts

!source "decoded-parse-descriptors.asm"
!if * > decoded_parse_stage+$fe { !error "decoded Parse worker exceeds checked page" }

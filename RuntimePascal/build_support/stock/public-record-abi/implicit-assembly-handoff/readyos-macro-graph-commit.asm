; The checked graph takes the upper expansion pages out of CPU RAM
; and arms restoration at the compiler return before Link.
!zone macro_graph_commit
    ldx parser_helpers_bank
    inx
    bne .done
    lda macro_output+1
    cmp #>(asm_macro_text+host_parse_reu-asm_macro_text_reu)
    bcc .done
    bne .arm
    lda macro_output
    beq .done
.arm:
    lda #<macro_graph_worker_wire
    sta dma_c64
    lda #>macro_graph_worker_wire
    sta dma_c64+1
    jsr unpack_staged_block
    lda #<macro_worker_ram
    sta compiler_return_call
    lda #>macro_worker_ram
    sta compiler_return_call+1

    lda #>macro_spill_first
    ldy #macro_spill_first_pages
    ldx #>host_parse_reu
    jsr .transfer
    lda #>macro_spill_second
    ldy #macro_spill_second_pages
    ldx #>(host_parse_reu+macro_spill_first_pages*$100)
.transfer:
    sta dma_c64+1
    txa
    jsr prepare_snapshot_pages
    lda #$90
    jmp dma
.done:
    rts

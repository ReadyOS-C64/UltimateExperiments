; Called before the string pool uses this scratch, with KERNAL visible.
; A is the caller-owned REU page, X its bank ($ff for disk only).
; On failure carry is set and A contains the Run diagnostic.
!zone mount_record_index_worker
mount_record_index_worker:
    sta .cache_page
    stx .cache_bank
    jsr release_record_index_dispatch
    lda .cache_bank
    cmp #$ff
    beq .disk
    lda #$91
    jsr .transfer
    jsr .check
    bcc .activate
.disk:
    jsr read_run_stock
    bcs .io
    jsr .check
    bcs .damaged
    lda .cache_bank
    cmp #$ff
    beq .activate
    lda #$90
    jsr .transfer
.activate:
    clc
    jmp arm_record_index_dispatch
.io:
    lda #err_source_io
    sec
    rts
.damaged:
    lda #err_reu
    sec
    rts
.check:
    lda #<record_index_packet_seal
    ldx #>record_index_packet_seal
    ldy #record_index_packet_high_offset
    jmp checkout_record_index_packet
.transfer:
    ldx #0
    stx dma_c64
    stx dma_reu
    stx dma_len
    ldx #>record_index_packet_stage
    stx dma_c64+1
    ldx .cache_page
    stx dma_reu+1
    ldx .cache_bank
    stx dma_reu+2
    ldx #>(record_index_packet_end-record_index_packet_stage)
    stx dma_len+1
    jmp dma
.cache_page:
    !byte 0
.cache_bank:
    !byte $ff

!if <record_index_packet_stage | <record_index_packet_end {
    !error "Record Run transport needs a page-aligned packet"
}

; Backed editor code used while it owns the private aggregate arena.
!zone edit_insert_reu
edit_insert_reu:
    ldx #1
    jsr shift_source_reu
    bcs .cpu
    lda edit_cursor+1
    ora #>source
    sta ptr+1
    lda #0
    sta ptr
    jmp insert_source_write
.cpu:
    jmp insert_source_cpu

!zone edit_delete_reu
edit_delete_reu:
    ldx #0
    jsr shift_source_reu
    bcc .moved
    stx aux                      ; the short return preserves X
    jmp delete_source_cpu
.moved:
    jmp delete_source_done

; Edit owns the source and may overwrite Parse's idle term archive.
; X is one for insertion or zero for deletion. On success, return with
; carry clear and Y at the edit cursor's low byte for the insertion store.
!zone shift_source_reu
shift_source_reu:
    lda edit_length
    sec
    sbc edit_cursor
    tay
    lda edit_length+1
    sbc edit_cursor+1
    beq .short
    pha
    lda #>body_archive_reu
    jsr source_reu_setup
    ; Insertion also moves the terminator. Deletion starts a byte later.
    cpx #1
    tya
    adc #0
    sta dma_len
    pla
    adc #0
    sta dma_len+1
    ldy #$90
    txa
    eor #1
    jsr .transfer
    iny
    txa
    jsr .transfer
    ldy edit_cursor
    clc
.short:
    rts
.transfer:
    clc
    adc edit_cursor
    sta dma_c64
    lda edit_cursor+1
    adc #>source
    sta dma_c64+1
    tya
    jmp dma

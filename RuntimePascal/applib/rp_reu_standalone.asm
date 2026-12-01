; Measure physical banks with reversible scratch writes. The first wrap
; aliases bank zero. Bank $ff is reserved as the empty-slot marker.
!zone reu_probe
rp_reu_probe:
    lda #$5a
    sta $df04
    lda #$a5
    sta $df05
    lda $df04
    cmp #$5a
    bne .absent
    lda $df05
    cmp #$a5
    beq .test_zero
.absent:
    lda #rp_reu_no_device
    sec
    rts

.test_zero:
    lda #0
    sta rp_reu_dma_bank
    lda #<$fff0
    sta rp_reu_dma_offset
    lda #>$fff0
    sta rp_reu_dma_offset+1
    jsr .read
    lda rp_reu_scratch
    sta rp_reu_original_zero
    lda #$a5
    jsr .write
    lda #0
    sta rp_reu_scratch
    jsr .read
    lda rp_reu_scratch
    cmp #$a5
    bne .restore_absent

    lda #1
    sta rp_reu_limit
.probe_bank:
    lda rp_reu_limit
    sta rp_reu_dma_bank
    jsr .read
    lda rp_reu_scratch
    sta rp_reu_original_candidate
    lda #$5a
    jsr .write
    lda #0
    sta rp_reu_scratch
    jsr .read
    lda rp_reu_scratch
    sta rp_reu_read_candidate
    lda #0
    sta rp_reu_dma_bank
    jsr .read
    lda rp_reu_scratch
    sta rp_reu_read_zero
    lda rp_reu_limit
    sta rp_reu_dma_bank
    lda rp_reu_original_candidate
    jsr .write

    lda rp_reu_read_candidate
    cmp #$5a
    bne .finish
    lda rp_reu_read_zero
    cmp #$a5
    bne .finish
    inc rp_reu_limit
    lda rp_reu_limit
    cmp #rp_reu_free_bank
    bne .probe_bank
.finish:
    lda #0
    sta rp_reu_dma_bank
    lda rp_reu_original_zero
    jsr .write
    clc
    rts

.restore_absent:
    lda rp_reu_original_zero
    jsr .write
    jmp .absent
.read:
    ldx #1
    jmp rp_reu_read_scratch
.write:
    sta rp_reu_scratch
    ldx #1
    jmp rp_reu_write_scratch

!zone reu_claim_local
!ifndef rp_reu_first_local_bank { rp_reu_first_local_bank = 0 }
rp_reu_claim_local:
    ldx #rp_reu_first_local_bank
.bank:
    cpx rp_reu_limit
    bcs .exhausted
    txa
    ldy #rp_reu_slots-1
.scan:
    cmp rp_reu_slot_banks,y
    beq .next
    dey
    bpl .scan
    clc
    rts
.next:
    inx
    bne .bank
.exhausted:
    lda #rp_reu_full
    sec
    rts

rp_reu_limit: !byte 0
rp_reu_original_zero: !byte 0
rp_reu_original_candidate: !byte 0
rp_reu_read_candidate: !byte 0
rp_reu_read_zero: !byte 0
rp_reu_scratch: !byte 0

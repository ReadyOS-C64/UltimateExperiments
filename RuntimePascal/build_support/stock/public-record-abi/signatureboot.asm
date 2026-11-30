; Cold-only runtime stock loader. Called after the final compressed
; PRG block has been consumed. Read a bounded, sealed SEQ packet before
; making any part of it available in REU.
!if schema_import_meta_reu+(schema_loan_pages+schema_tail_pages)*$100 > schema_tool_reu {
    !error "cold signature work overlaps installed stock"
}
!zone seed_signature_stock
seed_signature_stock:
    jsr seed_parser_helpers
    lda #$90
    jsr .workspace
    lda #.name_end-.name
    ldx #<.name
    ldy #>.name
    jsr $ffbd
    lda #2
    ldx #8
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcc +
    jmp .bad
+   
    ldx #2
    jsr $ffc6
    bcc +
    jmp .close_bad
+
    lda #>schema_signature_stage
    sta .store+2
    ldx #0
    stx .sum+1
    stx .rolling+1
.byte:
    txa
    pha
    jsr $ffcf
    tay
    pla
    tax
    tya
.store:
    sta schema_tool_ram,x
    clc
.sum:
    adc #0
    sta .sum+1
    clc
.rolling:
    adc #0
    sta .rolling+1
    inx
    bne .status
    inc .store+2
    lda .store+2
    cmp #>(schema_tool_ram+(schema_loan_pages+schema_tail_pages)*$100)
    beq .last
.status:
    jsr $ffb7
    beq .byte
    bne .close_bad
.last:
    jsr $ffb7
    cmp #$40
    bne .close_bad
    lda .sum+1
    ora .rolling+1
    bne .close_bad
    jsr .close
    lda #0
    sta dma_c64
    lda #>schema_signature_stage
    sta dma_c64+1
    jsr unpack_staged_block
    lda #>schema_tool_reu
    jsr source_reu_setup
    inc dma_reu+2
    lda #>schema_tool_ram
    sta dma_c64+1
    lda #schema_loan_pages
    sta dma_len+1
    lda #$90
    jsr dma
    lda #>schema_tail_reu
    jsr source_reu_setup
    lda #>(schema_tool_ram+schema_loan_pages*$100)
    sta dma_c64+1
    lda #schema_tail_pages
    sta dma_len+1
    lda #$90
    jsr dma
    lda #$91
    jsr .workspace
    jmp finish_cold_seed
.close_bad:
    jsr .close
.bad:
    lda #$91
    jsr .workspace
    lda #$80
    sta standalone_seeded
    ldx #<.message
    ldy #>.message
    jsr say
    jmp finish_cold_seed
.close:
    jsr $ffcc
    lda #2
    jmp $ffc3
.workspace:
    ; The typed backup and qualifier are unused during cold boot. The
    ; borrowed CPU pages include the native assembly archive helpers.
    pha
    lda #>schema_import_meta_reu
    jsr source_reu_setup
    inc dma_reu+2
    lda #>schema_tool_ram
    sta dma_c64+1
    lda #schema_loan_pages+schema_tail_pages
    sta dma_len+1
    pla
    jmp dma
.name:
    !text "RPSLINK,S"
.name_end:
.message:
    !text 13,"BAD RPSLINK",13,0

; ReadyOS Precog schema v5. The launcher maps CPU $1000-$c5ff to REU
; $0000-$b5ff. Use the app's REU tail for overlays and DLL objects.
!zone readyos_host
readyos_return = $c80c
readyos_token = $c834
readyos_control = $c83b
readyos_types = $b640
readyos_map = $b740
readyos_app_state = 1
readyos_tail = $b600
!if readyos_tail+reu_bytes > $10000 { !error "workspace exceeds ReadyOS app tail" }

host_reu_claim:
    lda readyos_token
    beq .unavailable             ; token 0 is the launcher
    clc
    adc #<readyos_map
    sta dma_reu
    lda #>readyos_map
    adc #0
    sta dma_reu+1
    lda readyos_control
    sta dma_reu+2
    sta host_reu_bank            ; sentinel for missing/invalid DMA
    lda #<host_reu_bank
    sta dma_c64
    lda #>host_reu_bank
    sta dma_c64+1
    lda #0
    sta dma_len+1
    lda #1
    sta dma_len
    lda #$91
    jsr dma
    lda host_reu_bank
    cmp readyos_control
    bcc .unavailable
    beq .unavailable
    ; Confirm that this mapping references a snapshot bank, not a
    ; resource or another unallocated range.
    clc
    adc #<readyos_types
    sta dma_reu
    lda #>readyos_types
    adc #0
    sta dma_reu+1
    lda #<mapped_type
    sta dma_c64
    lda #>mapped_type
    sta dma_c64+1
    lda #0
    sta mapped_type
    lda #$91
    jsr dma
    lda mapped_type
    cmp #readyos_app_state
    bne .unavailable
    lda #>readyos_tail
    sta host_reu_page
    clc
    rts
.unavailable:
    lda #err_reu
    jmp fail

host_source_drive:
    ldx $c839
    cpx #8
    bcc +
    cpx #16
    bcc .ready
+   ldx #8
.ready:
    rts

host_leave = readyos_return

mapped_type: !byte 0
resume_cookie: !byte 0
resumed: !text msg_clear,msg_runtime," RESUM",msg_ed,13,0

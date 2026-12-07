; Cold-only port of ReadyOS schema v5 reu_alloc_owned_bank. The launcher
; retains APP_ALLOC records across resume and frees them on app eviction.
; The main overlay seeds have already moved to REU, so load_stage is free.
!zone allocate_parser_bank
readyos_header = $b600
readyos_token_apps = $be00
readyos_resources = $c240
readyos_app_limit = 64
readyos_resource_count = 64
readyos_resource_size = 16
readyos_app_alloc = 3
readyos_resource_app_alloc = 6

allocate_parser_bank:
    lda #<readyos_header
    ldy #>readyos_header
    ldx #4
    jsr .read_control
    ldx #3
.check_magic:
    lda load_stage,x
    cmp .magic,x
    bne .unavailable
    dex
    bpl .check_magic
    lda readyos_token
    ldy #>readyos_token_apps
    ldx #1
    jsr .read_control
    lda load_stage
    cmp #readyos_app_limit
    bcs .unavailable
    sta .owner

    ; Start after the control bank and exclude bank 255, the failure value.
    ; Schema v5 marks all fixed and physically unavailable banks nonzero.
    lda #<readyos_types
    ldy #>readyos_types
    ldx #$ff
    jsr .read_control
    ldx readyos_control
.bank:
    inx
parser_bank_ceiling = *+1
    cpx #$ff
    beq .unavailable
    lda load_stage,x
    bne .bank
    stx .bank_number

    lda #readyos_resource_count
    sta .records_left
    lda #<readyos_resources
    ldy #>readyos_resources
.record:
    ldx #1
    jsr .read_control
    lda load_stage
    cmp #$ff
    beq .claim
    dec .records_left
    beq .unavailable
    lda dma_reu
    clc
    adc #readyos_resource_size
    bcc +
    inc dma_reu+1
+   ldy dma_reu+1
    jmp .record
.unavailable:
    lda #$ff
    rts

.claim:
    ; No control writes until both a bank and a resource record are free.
    lda #<.owner
    sta dma_c64
    lda #>.owner
    sta dma_c64+1
    lda #readyos_resource_size
    sta dma_len
    lda #$90
    jsr dma
    lda .bank_number
    clc
    adc #<readyos_types
    sta dma_reu
    lda #>readyos_types
    adc #0
    sta dma_reu+1
    lda #<.owned_type
    sta dma_c64
    lda #>.owned_type
    sta dma_c64+1
    lda #1
    sta dma_len
    lda #$90
    jsr dma
    lda .bank_number
    rts

.read_control:
    sta dma_reu
    sty dma_reu+1
    stx dma_len
    lda #0
    sta dma_len+1
    sta dma_c64
    lda #>load_stage
    sta dma_c64+1
    lda readyos_control
    sta dma_reu+2
    lda #$91
    jmp dma

.magic: !byte $52,$43,$42,$35
.owned_type: !byte readyos_app_alloc
.records_left: !byte 0
.owner: !byte 0,0,readyos_resource_app_alloc
.bank_number: !byte 0
    !byte 0,0,$ff,$ff,1,$ff,0,0,$72,$70,$63,$63

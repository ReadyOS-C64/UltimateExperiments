; This temporary loader and the packet stream are the final boot reads.
!ifdef ordinal_archive_profile {
ordinal_boot_bank = $07fe
}
!zone boot_system_stock
boot_system_stock:
!if hosted {
!ifndef ordinal_archive_profile {
    lda stock_cache_bank
    beq .failed
}
}
    lda $cc                     ; prevent the KERNAL cursor writing into scratch
    pha
    lda #1
    sta $cc
    lda #.name_end-.name
    ldx #<.name
    ldy #>.name
    jsr $ffbd                   ; SETNAM
    jsr host_source_drive
    lda #2
    ldy #1
    jsr $ffba                   ; SETLFS, use the PRG load address
    lda #0
    jsr $ffd5                   ; LOAD the disposable screen-RAM code
    bcs .restore
!ifdef ordinal_archive_profile {
!if hosted {
    ; The loader uses screen RAM for the probe and leaves the packed
    ; launch seeds intact. Bound all three allocations before seeding.
    jsr $0406
    sta parser_bank_ceiling
    lda #$ff
    sta ordinal_boot_bank
    jsr seed_runtime
    ldx #$ff
    stx parser_bank_ceiling
    bcs .restore
    lda ordinal_boot_bank
    cmp #$ff
    beq .missing_ordinal_bank
    sta ordinal_stock_bank
}
}
    jsr host_source_drive
!if hosted {
    ldy #1                      ; ReadyOS archive
    lda stock_cache_bank
    jsr $0400
!ifdef ordinal_archive_profile {
    bcs .restore
    jsr host_source_drive
    lda ordinal_stock_bank
    ldy #ordinal_archive_profile
    jsr $0400
}
    bcs .restore
    lda parser_helpers_bank
    cmp #$ff
    beq .stock_ready
    jsr host_source_drive
    lda parser_helpers_bank
    ldy #2                      ; decoded workers in the work bank
    jsr $0400
    bcs .restore
    jsr $0406                   ; exclusive physical bank limit
    sta parser_bank_ceiling
    jsr allocate_parser_bank
    ldx #$ff
    stx parser_bank_ceiling
    cmp #$ff
    beq .stock_ready
    tax
    lda stock_cache_bank
    ldy parser_helpers_bank
    jsr $0403                   ; verify and mirror admitted Record stock
    jmp .restore
.stock_ready:
    clc
!ifdef ordinal_archive_profile {
    bcc .restore
.missing_ordinal_bank:
    sec
}
} else {
    ldy #0                      ; standalone archive
    lda #2
!ifdef ordinal_archive_profile {
    jsr $0409                   ; admit both standalone archives
} else {
    jsr $0400
}
}
.restore:
    pla
    sta $cc
!if hosted {
    bcc .done
.failed:
    lda #0
    sta stock_cache_bank
    sec
.done:
} else {
    bcs .done
    jsr prewarm_asm_macro
.done:
}
    rts
.name: !text "RPSTAGE"
.name_end:

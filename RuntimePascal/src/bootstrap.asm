; Cold-only code. Once seeding is done, the phase windows can overwrite
; this routine and its input bytes.
!zone seed_runtime
seed_runtime:
    lda $01
    pha
    and #$fe                    ; read and write unpacked bytes under BASIC
    sta $01
    ldx #3
-   lda ptr,x
    pha
    dex
    bpl -
    ; Install the primary spans and tool seeds before unpacking any CPU
    ; helpers that can reuse their launch addresses.
    ldx #0
.seed:
    lda boot_seed_source_lo,x
    sta dma_c64
    lda boot_seed_source_hi,x
    sta dma_c64+1
    jsr .transfer
    inx
    cpx #12
    bne .seed
    lda boot_seed_source_lo,x
    sta ptr
    lda boot_seed_source_hi,x
    sta ptr+1

    jsr unpack_boot_block
    lda #<boot_stage
    sta dma_c64
    lda #>boot_stage
    sta dma_c64+1
    ldx #13
    jsr .transfer
.helpers:
    jsr unpack_boot_block
    bcc .helpers
    ; Copy the staged helper pages after the last launch stream byte.
    lda #>boot_upper_stage
    ldy #>record_init_helpers_ram
    ldx #2
    jsr .copy_pages
    lda #>boot_mid_stage
    ldy #>for_parser_ram
    ldx #(array_upper_ram-for_parser_ram)/$100
    jsr .copy_pages
    lda #>boot_high_stage
    ldy #>compiler_high_ram
    ldx #(library_disk_ram-compiler_high_ram)/$100
    jsr .copy_pages
    ; The upper array data is unused during cold installation.
    lda #<array_upper_ram
    sta dma_c64
    lda #>array_upper_ram
    sta dma_c64+1
    ldx #12
    jsr .transfer
    jsr seed_parser_helpers

    ldx #0
-   pla
    sta ptr,x
    inx
    cpx #4
    bne -
    pla
    sta $01
    rts
.copy_pages:
    sta ptr+1
    sty aux+1
    ldy #0
    sty ptr
    sty aux
.copy_page:
    lda (ptr),y
    sta (aux),y
    iny
    bne .copy_page
    inc ptr+1
    inc aux+1
    dex
    bne .copy_page
    rts
.transfer:
    lda host_reu_bank
!if hosted = 0 {
    cpx #3
    bcc +
    cpx #13
    bcs +
    lda #1
+
}
    sta dma_reu+2
    lda .reu_lo,x
    sta dma_reu
    lda .reu_hi,x
    clc
    adc host_reu_page
    sta dma_reu+1
    lda boot_seed_length_lo,x
    sta dma_len
    lda boot_seed_length_hi,x
    sta dma_len+1
    lda #$90
    jmp dma
.reu_lo: !byte 0,<phase_token_budget,<asm_encoder_reu,<asm_layout_reu,<asm_abi_reu,<asm_owned_reu,<asm_pointer_reu,<asm_record_reu,<asm_header_reu,<asm_macro_reu,<asm_macro_map_seed_reu,<asm_validate_reu,<asm_macro_control_reu,<tail_seed_reu
.reu_hi: !byte 0,>phase_token_budget,>asm_encoder_reu,>asm_layout_reu,>asm_abi_reu,>asm_owned_reu,>asm_pointer_reu,>asm_record_reu,>asm_header_reu,>asm_macro_reu,>asm_macro_map_seed_reu,>asm_validate_reu,>asm_macro_control_reu,>tail_seed_reu
; Twelve direct seeds, then the start of the compressed CPU images.
boot_seed_source_lo: !fill 14,0
boot_seed_source_hi: !fill 14,0
boot_seed_length_lo: !byte 0,0,0,0,0,0,0,0,0,0,0,0,<asm_macro_control_size,<(end_tail_seed-seed_runner)
boot_seed_length_hi: !byte 0,0,0,0,0,0,0,0,0,0,0,0,>asm_macro_control_size,>(end_tail_seed-seed_runner)

!zone seed_parser_helpers
seed_parser_helpers:
!if hosted {
    jsr allocate_parser_bank
    sta parser_helpers_bank
    cmp #$ff
    beq .resident               ; the unpacked image is the fallback copy
    lda #>source_limit
    sta source_limit_page
} else {
    lda #0
}
    lda #$90
    ldx #high_parser_cache_descriptor
    ldy #end_parser_cache_descriptors
    jsr transfer_parser_cache
    ldx #parse_scanner_descriptor
    jsr expand_parse_scanner
    lda #$90
    ldx #scanner_cache_descriptor
    ldy #high_parser_cache_descriptor
    jsr transfer_parser_cache
    jmp seed_editor_cache
!if hosted {
.resident:
    lda #>source_cpu_limit
    sta source_limit_page
    rts
!source "src/readyos_workspace.asm"
}

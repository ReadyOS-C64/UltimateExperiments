    lda asm_external_gate_count
    beq .done
    ldx #0
.copy:
    lda native_sign_boot_image,x
    sta native_sign_bootstrap,x
    inx
    cpx #native_sign_boot_image_end-native_sign_boot_image
    bne .copy
.done:
    rts

native_sign_boot_image:
!pseudopc native_sign_bootstrap {
    !zone native_sign_loader
!ifndef stock_rpsign_page {
    lda #.filename_end-.filename
    ldx #<.filename
    ldy #>.filename
    jsr native_sign_open
    bcs .close
}
    lda #>asm_graph_qualify_gates
    ldx #>native_sign_end
    jsr native_sign_read
.close:
    jsr native_sign_close
    bcs .io
    lda native_sign_end-2
    cmp #<native_sign_seal
    bne .invalid
    lda native_sign_end-1
    cmp #>native_sign_seal
    bne .invalid
    lda #0
    sta dma_c64
    lda #>asm_graph_qualify_gates
    sta dma_c64+1
    ldx #>native_sign_end
    jsr checksum_through_page
    bne .invalid
    jmp asm_graph_qualify_gates
.io:
    lda #err_source_io
    bne .fail
.invalid:
    lda #err_reu
.fail:
    jmp abort_emit
.filename: !text "RPSIGN,S"
.filename_end:

    !fill native_sign_open-*,0
!ifdef stock_rpsign_page {
    rts
} else {
    jsr $ffbd
    jsr host_source_drive
    lda #lf_source
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcs +
    ldx #lf_source
    jmp $ffc6
+   rts
}

    !fill native_sign_close-*,0
!ifdef stock_rpsign_page {
    rts
} else {
    php
    jsr $ffcc
    lda #lf_source
    jsr $ffc3
    plp
    rts
}

    !fill native_sign_read-*,0
!ifdef stock_rpsign_page {
    sta dma_c64+1
    lda #stock_rpsign_page
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #stock_rpsign_pages
    sta dma_len+1
    lda #$91
    jsr dma
    clc
    rts
} else {
    !zone native_sign_pages
    stx .end_page+1
    sta .store+2
    lda #0
    sta .store+1
.byte:
    jsr $ffcf
.store:
    sta asm_graph_qualify_gates
    jsr $ffb7
    tay
    inc .store+1
    bne .status
    inc .store+2
    lda .store+2
.end_page:
    cmp #0
    beq .end
.status:
    tya
    beq .byte
    sec
    rts
.end:
    tya
    eor #$40
    cmp #1
    rts
}
    !if * > declaration_names { !error "qualifier reader crosses the declarations" }
}
native_sign_boot_image_end:

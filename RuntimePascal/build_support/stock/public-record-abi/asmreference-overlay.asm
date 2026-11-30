!zone load_asm_owned
abi_begin_record_address:
    txa
    pha
    jsr load_asm_references
    pla
    tax
    jmp abi_record_index_address

restore_asm_loans:
    bit asm_buffer_loan
    bpl .private
    lda #$91
    jsr transfer_reference_backup
.private:
!if hosted {
    lda asm_buffer_loan
    lsr
    bcc .restored
    lda #$91
    jmp transfer_asm_buffers
}
.restored:
    rts

load_asm_pointer:
    jsr load_asm_owned
; Macro expansion has returned its library input. Keep the displaced
; Buffer intact there until Build returns, including checksum failures.
load_asm_references:
    bit asm_buffer_loan
    bmi .done
    lda #$90
    jsr transfer_reference_backup
    lda #$80
    ora asm_buffer_loan
    sta asm_buffer_loan
    ldx #reference_seed-reference_transfers
    lda #$91
    jsr transfer_reference_tool
    ldx #asm_seed_references
    jsr verify_asm_seed
    beq +
    jmp asm_tool_unavailable
+   jmp unpack_staged_block
.done:
    rts

!zone owned_tool
load_asm_owned:
    lda .loaded
    bne .done
    lda #>asm_owned_ram
    ldy #>asm_owned_end
    jsr park_execution_range
    ldx #owned_seed-reference_transfers
    lda #$92
    jsr transfer_reference_tool
    ldx #asm_seed_owned
    jsr verify_asm_swapped_seed
    jsr unpack_staged_block
    inc .loaded
    lda #$92
    jmp dma
.done:
    rts
.loaded: !byte 0

transfer_reference_backup:
    ldx #0
transfer_reference_tool:
!if hosted {
    pha
    lda #<reference_transfers
    ldy #>reference_transfers
    jmp transfer_selected_descriptor
} else {
    pha
    ldy #0
-   lda reference_transfers,x
    sta dma_c64,y
    inx
    iny
    cpy #phase_transfer_stride
    bcc -
    pla
    jmp dma
}
reference_transfers:
    !word buffer_ram,asm_reference_backup_reu
    +phase_transfer_bank 1
    !word buffer_bytes
reference_seed:
    !word asm_reference_packed_ram
!if hosted {
    !word (asm_reference_reu+readyos_tail)&$ffff
} else {
    !word asm_reference_reu
}
    +phase_transfer_bank 1
    !word asm_reference_token_bytes
owned_seed:
    !word asm_owned_packed_ram
!if hosted {
    !word (asm_owned_reu+readyos_tail)&$ffff
} else {
    !word asm_owned_reu
}
    +phase_transfer_bank 1
    !word asm_owned_token_bytes

!zone abi_match_reference
abi_match_reference:
    cmp #abi_nominal_owned
    bcc +
    jmp abi_match_owned_record
+   cmp #abi_nil_kind
    bne .typed
    lda abi_call_reference
    and #signature_array|signature_pointer
    cmp #signature_pointer
    rts
.typed:
    cmp abi_call_reference
    rts

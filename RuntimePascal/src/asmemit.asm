emit_assembly:
    lda var_count
    beq +
    jsr asm_load_state_layout
    jsr prepare_asm_state
+
    lda #>asm_encoder_ram
    ldy #>statement_workspace
    jsr park_execution_range
    ldx #0
    jsr load_asm_seed
    bit assembly_source
    bmi .preflight
    lda body_count
    cmp m_exports
    beq +
.preflight:
    jsr asm_macro_prepass
+   ldx #1
    jsr load_asm_seed
    bit assembly_source
    bmi .validate
    lda body_count
    cmp m_exports
    bne .validate
    jmp assemble_module
.validate:
    ldx #asm_seed_validate
    jsr load_asm_seed
    jmp asm_validate_module

; Load compressed opcode/expressions and encoder images.
!zone load_asm_seed
load_asm_seed:
    lda .targets_lo,x
    sta dma_c64
    lda .targets_hi,x
    sta dma_c64+1
    lda .sources_lo,x
    sta dma_reu
    lda host_reu_page
    clc
    adc .sources_hi,x
    sta dma_reu+1
    lda host_reu_bank
!if hosted = 0 {
    cpx #2
    bcc +
    lda #1
+
}
    sta dma_reu+2
    lda .lengths_lo,x
    sta dma_len
    lda .lengths_hi,x
    sta dma_len+1
    lda #$91
    jsr dma
    jsr verify_asm_seed
    bne asm_tool_unavailable
    jmp unpack_staged_block
asm_tool_unavailable:
    lda #err_reu
    jmp abort_emit
.targets_lo: !byte <asm_opcode_packed_ram,<asm_encoder_packed_ram,<asm_layout_packed_ram,<asm_abi_packed_ram,<asm_macro_packed_ram,<asm_macro_map_packed_ram,<asm_validate_packed_ram
.targets_hi: !byte >asm_opcode_packed_ram,>asm_encoder_packed_ram,>asm_layout_packed_ram,>asm_abi_packed_ram,>asm_macro_packed_ram,>asm_macro_map_packed_ram,>asm_validate_packed_ram
.sources_lo: !byte <asm_opcode_reu,<asm_encoder_reu,<asm_layout_reu,<asm_abi_reu,<asm_macro_reu,<asm_macro_map_seed_reu,<asm_validate_reu
.sources_hi: !byte >asm_opcode_reu,>asm_encoder_reu,>asm_layout_reu,>asm_abi_reu,>asm_macro_reu,>asm_macro_map_seed_reu,>asm_validate_reu
.lengths_lo: !byte <asm_opcode_token_bytes,<asm_encoder_token_bytes,<asm_layout_token_bytes,<asm_abi_token_bytes,<asm_macro_token_bytes,<asm_macro_map_token_bytes,<asm_validate_token_bytes
.lengths_hi: !byte >asm_opcode_token_bytes,>asm_encoder_token_bytes,>asm_layout_token_bytes,>asm_abi_token_bytes,>asm_macro_token_bytes,>asm_macro_map_token_bytes,>asm_validate_token_bytes

; Layout loads on demand for relaxable branches and the typed ABI.
load_asm_layout:
    lda #>asm_layout_ram
    ldy #>asm_layout_end
    jsr park_execution_range
    ldx #2
    jmp load_asm_seed

; The expansion tool occupies the encoder's execution range in preflight.
asm_macro_prepass:
    lda #>asm_layout_ram
    ldy #>asm_layout_end
    jsr park_execution_range
    ldx #5
    jsr load_asm_seed
    ldx #4
    jsr load_asm_seed
    jsr macro_control_swap
    ldx #asm_seed_macro_control
    jsr verify_asm_swapped_seed
    jmp asm_macro_expand

; Every layout pass reads the same expanded stream from REU.
macro_next_source_page:
    clc
    adc #(>asm_macro_text_reu)-(>asm_macro_text)
    ldy #>asm_source_page
    jsr macro_page_dma
    lda #$91
    jsr dma
    ldy asm_cursor
    jmp asm_read_memory

; This loan may also cover the start of the ABI tool. Return it
; before either starting Emit or unwinding an unsuccessful prepass.
!zone macro_control_swap
macro_control_swap:
    lda host_reu_page
    clc
    adc #>asm_macro_control_reu
    ldy #>asm_macro_control_ram
    jsr macro_page_dma
    lda #asm_macro_control_pages
    sta dma_len+1
    lda #$92
    jmp dma

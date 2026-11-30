; An eight-byte entry holds expanded position, original line and the
; outer call site. Two bytes stay available for source-file identities.
!zone macro_note_line
macro_note_line:
    lda asm_macro_map_end+1
    cmp #>(asm_macro_map_reu+asm_macro_text_bytes)
    bcc +
    jmp macro_overflow
+   ldx asm_macro_map_end
    lda macro_output
    sta asm_layout_workspace,x
    lda macro_output+1
    sta asm_layout_workspace+1,x
    lda macro_line_start
    sta asm_layout_workspace+2,x
    sta asm_layout_workspace+4,x
    lda macro_line_start+1
    eor #>source
    sta asm_layout_workspace+3,x
    sta asm_layout_workspace+5,x
    lda macro_depth
    beq .next
    lda macro_root_call
    sta asm_layout_workspace+4,x
    lda macro_root_call+1
    sta asm_layout_workspace+5,x
.next:
    txa
    clc
    adc #8
    sta asm_macro_map_end
    bne .done
    jsr macro_flush_map
    inc asm_macro_map_end+1
.done:
    rts

macro_flush_map:
    lda asm_macro_map_end+1
    ldy #>asm_layout_workspace
    jsr macro_page_dma
    lda #$90
    jmp dma

; The normal assembler retains its precise offset diagnostic. Macro
; emission enters here with a cursor into the immutable expanded text.
!zone asm_macro_error
asm_macro_error:
    lda #>asm_macro_map_reu
    sta .page
.read_page:
    lda .page
    ldy #>asm_layout_workspace
    jsr macro_page_dma
    lda #$91
    jsr dma
    ldx #0
.next:
    lda .page
    cmp asm_macro_map_end+1
    bne .compare
    cpx asm_macro_map_end
    beq .finish
.compare:
    lda asm_cursor
    cmp asm_layout_workspace,x
    lda asm_cursor+1
    sbc asm_layout_workspace+1,x
    bcc .finish
    lda asm_layout_workspace+2,x
    sta error_at
    lda asm_layout_workspace+3,x
    sta error_at+1
    lda asm_layout_workspace+4,x
    sta source_error_offset
    lda asm_layout_workspace+5,x
    sta source_error_offset+1
    txa
    clc
    adc #8
    tax
    bne .next
    inc .page
    bne .read_page
.finish:
    lda #1
    sta source_diagnostic
    lda #err_syntax
    jmp abort_emit
.page: !byte 0

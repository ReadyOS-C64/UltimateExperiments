; Batch the byte-for-byte part of line expansion in the current source
; and output pages. The usual single-byte path handles quoting, macro
; escapes, lines and page boundaries.
!zone macro_copy_mapped_run
macro_copy_mapped_run:
    jsr macro_read
    ldx macro_source_operand_page
    stx macro_copy_page+2
    ldx macro_output+1
    cpx #>(asm_macro_text+asm_macro_text_bytes)
    ldx macro_output
    bcs .run_end
.byte:
    cmp #32
    bcc .run_end
    cmp #';'
    beq .run_end
    cmp #39
    beq .run_end
    cmp #92
    beq .run_end
    cmp #'@'
    beq .run_end
    cmp #'_'
    beq .run_end
    cpx #$ff
    beq .run_end
    cpy #$ff
    beq .run_end
    sta emitter_imports,x
    inx
    iny
    cpy macro_end
    bne macro_copy_page
    lda macro_input+1
    cmp macro_end+1
    bne macro_copy_page
    lda #0
.run_end:
    stx macro_output
    sty macro_input
    tax                         ; set the returned byte's flags for .copy
    rts
macro_copy_page:
    lda source,y
    jmp .byte

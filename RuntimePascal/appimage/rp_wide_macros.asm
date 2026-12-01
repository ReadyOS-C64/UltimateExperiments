; Keep plain raw sources on the native reader. The macro prepass has a
; smaller source-map budget and is needed only for macro/control directives.
!zone rp_wide_macro_detect
rp_wide_macro_detect:
.line:
    jsr asm_space
    beq .end
    cmp #13
    beq .advance
    cmp #10
    beq .advance
    cmp #'.'
    bne .skip
    jsr asm_step
    ora #$20
    cmp #'m'
    beq .m
    cmp #'a'
    beq .expand
    cmp #'i'
    beq .expand
    cmp #'r'
    beq .expand
    bne .skip
.m:
    jsr asm_step
    ora #$20
    cmp #'o'                    ; .module uses the wide assembler
    beq .skip
.expand:
    sec
    rts
.skip:
    jsr asm_read
    beq .end
    cmp #13
    beq .advance
    cmp #10
    beq .advance
    jsr asm_step
    jmp .skip
.advance:
    jsr asm_step
    jmp .line
.end:
    clc
    rts

; The raw header installs the seed verifier and borrows part of the
; bridge at the end of Emit. Save the bridge before loading that header.
rp_wide_macro_bridge_bytes = window+emitter_size-asm_macro_bridge
!if rp_wide_macro_bridge_bytes > $80 { !error "Raw macro bridge copy exceeds an indexed span" }
rp_wide_macro_save:
    ldx #rp_wide_macro_bridge_bytes-1
-   lda asm_macro_bridge,x
    sta rp_wide_macro_bridge,x
    dex
    bpl -
    rts

; The existing macro tool treats a raw project module as one public span.
; It restores the borrowed worker pages before returning to this routine.
rp_wide_macro_expand:
    ldx #rp_wide_macro_bridge_bytes-1
-   lda rp_wide_macro_bridge,x
    sta asm_macro_bridge,x
    dex
    bpl -
    lda #0
    sta asm_body_begin_lo
    sta asm_body_begin_hi
    sta var_count
    lda edit_length
    sta asm_body_end_lo
    lda edit_length+1
    sta asm_body_end_hi
    lda #1
    sta body_count
    sta m_exports
    lda #$80
    sta assembly_source
    jsr asm_macro_prepass
    ldx #1
    jsr load_asm_seed
    lda #>asm_macro_text
    sta rp_wide_start_page
    lda asm_body_end_lo
    sta asm_end
    lda asm_body_end_hi
    ora #>source
    sta asm_end+1
    +rp_wide_asm_redirect asm_read_page_route, macro_next_source_page
    +rp_wide_asm_redirect asm_syntax, asm_macro_error
    lda #>asm_source_page
    sta asm_read_memory+2
    rts

rp_wide_macro_bridge: !fill rp_wide_macro_bridge_bytes,0

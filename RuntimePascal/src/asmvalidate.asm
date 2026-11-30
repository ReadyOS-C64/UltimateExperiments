; Check unpublished bodies with the normal readers and ABI checks.
; Only count their output. Keep import and relocation writes disabled.
!zone asm_validate
asm_validate_module:
    bit assembly_source
    bpl +
    jsr asm_macro_attach
+   lda var_count
    beq +
    jsr abi_initialize_state
+   jsr asm_clear_metadata
    ldx m_exports
    cpx body_count
    bne .begin
    jmp assemble_module

.begin:
    lda #$4c
    sta put
    lda #<.count_byte
    sta put+1
    lda #>.count_byte
    sta put+2
    lda #$60
    sta asm_record_fixup
    sta record_operand
    sta intern_key
.next:
    cpx body_count
    beq .restore
    lda body_marks,x
    bne .advance
    stx body_index
    lda #0
    sta asm_pass
    sta asm_needs_symbols
    jsr .reset_layout
.layout:
    lda #0
    sta asm_label_count
    jsr .pass
    lda asm_needs_symbols
    beq .done_body
    lda scratch_offset
    sta asm_image_end
    lda code_page
    sta asm_image_end+1
    lda asm_layout_loaded
    beq .resolved
    jsr asm_assess_branches
    bcs .layout
.resolved:
    inc asm_pass
    jsr .pass
.done_body:
    ldx body_index
.advance:
    inx
    bne .next
.restore:
    jsr .reset_layout
    lda #$48                    ; PHA / LDA code_page at the shared writer
    sta put
    lda #$ad
    sta put+1
    sta asm_record_fixup        ; LDA asm_pass
    lda #<code_page
    sta put+2
    lda #$8e                    ; STX term_offset
    sta record_operand
    lda #$8c                    ; STY import_saved_y
    sta intern_key
    jmp assemble_module

.reset_layout:
    lda asm_layout_loaded
    beq +
    lda #0
    sta asm_replay_needed
    jmp asm_clear_relaxations
+   rts

.pass:
    lda #0
    sta scratch_offset
    sta code_page
    sta asm_relax_index
    ldx body_index
    jsr asm_select_body_source
    jsr asm_enter_body
    jsr asm_body
    jmp asm_end_body

.count_byte:
    iny
    bne +
    inc code_page
+   rts

asm_clear_metadata:
    lda #0
    ldx #<imports
-   sta meta,x
    inx
    bne -
    rts
asm_macro_attach:
    lda #$4c
    sta asm_read_page_route
    sta asm_syntax
    lda #<asm_macro_error
    sta asm_syntax+1
    lda #>asm_macro_error
    sta asm_syntax+2
    lda #<macro_next_source_page
    sta asm_read_page_route+1
    lda #>macro_next_source_page
    sta asm_read_page_route+2
    lda #>asm_source_page
    sta asm_read_memory+2
    rts


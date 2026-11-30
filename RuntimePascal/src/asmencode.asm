!zone assemble_module
assemble_module:
    lda var_count
    beq +
    jsr abi_initialize_state
+   lda #0
    ldx #<imports
-   sta meta,x
    inx
    bne -
    sta asm_pass
    sta asm_needs_symbols
    sta emit_control_abi
    sta emit_arithmetic_version
.start_pass:
    sta m_imports
    sta m_relocs
    sta code_page
    sta scratch_offset
    sta body_index
    sta export_offset
    sta m_entry_pages
    sta asm_relax_index
    ldx asm_pass
    bne +
    sta asm_label_count
+   lda #>object
    sta put_byte+2
    lda #$ff
    sta asm_page
.body:
    ldx body_index
    cpx body_count
    beq .finish
    cpx m_exports
    bcc .export
    lda body_marks,x
    beq .next_body
    bne .source
.export:
    ldy export_offset
    lda scratch_offset
    sta exports+9,y
    lda exports+8,y
    jsr use_call_signature
    lda exports+8,y
    and #signature_type_mask
    cmp #type_procedure
    bne +
    jsr use_procedures
+   ldx body_index
    lda code_page
    beq +
    lda slot_bits,x
    ora m_entry_pages
    sta m_entry_pages
+   lda export_offset
    clc
    adc #10
    sta export_offset
.source:
    jsr asm_select_body_source
    jsr asm_enter_body
    jsr asm_body
    jsr asm_end_body
.next_body:
    inc body_index
    bne .body
.finish:
    lda asm_pass
    bne .publish
    lda asm_needs_symbols
    beq .publish
    ; Retain the complete layout before widening any branch. Only
    ; modules with symbolic references need to replay their bodies.
    lda scratch_offset
    sta asm_image_end
    lda code_page
    sta asm_image_end+1
    lda asm_layout_loaded
    beq .final_pass
    jsr asm_assess_branches
    bcs .replay
.final_pass:
    inc asm_pass
.replay:
    lda #0
    jmp .start_pass
.publish:
    jsr asm_check_local_calls
    jsr asm_finish_relocations
    jsr select_control_object
    jsr finalize_candidate
    clc
    rts

asm_select_body_source:
    lda asm_body_begin_lo,x
    sta asm_cursor
    lda asm_body_begin_hi,x
    ora #>source
    sta asm_cursor+1
    lda asm_body_end_lo,x
    sta asm_end
    lda asm_body_end_hi,x
    ora #>source
    sta asm_end+1
    rts

; The source reader uses logical page addresses. Only a crossing into a
; parked page needs DMA. It never invokes the overwritten Pascal scanner.
!zone asm_read
asm_step:
    inc asm_cursor
    bne asm_read
    inc asm_cursor+1
asm_read:
    ldy asm_cursor
    cpy asm_end
    lda asm_cursor+1
    sbc asm_end+1
    bcs .end
    lda asm_cursor+1
    cmp asm_page
    beq .read
    sta asm_page
asm_read_page_route:
    cmp #>source_extension
    bcc .page
    pha
    lda source_parked
    beq .resident
    pla
    clc
    adc #(>source_extension_reu)-(>source_extension)
    jsr source_reu_setup
    lda #>asm_source_page
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    lda #>asm_source_page
    bne .page
.resident:
    pla
.page:
    sta .read+2
asm_read_memory:
.read:
    lda source,y
    rts
.end:
    lda #0
    rts

asm_space:
    jsr asm_read
-   cmp #32
    beq +
    cmp #9
    bne ++
+   jsr asm_step
    jmp -
++  cmp #0
    rts

!zone asm_body
asm_body:
    jsr asm_space
    beq .done
    cmp #13
    beq .newline
    cmp #10
    beq .newline
    cmp #';'
    beq .comment
    jsr asm_statement
    jsr asm_space
    beq .done
    cmp #13
    beq .newline
    cmp #10
    beq .newline
    cmp #';'
    bne asm_syntax
.comment:
    jsr asm_step
    beq .done
    cmp #13
    beq .newline
    cmp #10
    bne .comment
.newline:
    jsr asm_step
    jmp asm_body
.done:
    rts

asm_syntax:
    lda asm_cursor
    sta error_at
    sta source_error_offset
    lda asm_cursor+1
    eor #>source
    sta error_at+1
    sta source_error_offset+1
    lda #1
    sta source_diagnostic
    lda #err_syntax
    jmp abort_emit

asm_pending:
    lda #err_assembly_pending
    jmp abort_emit

!zone asm_statement
asm_statement:
    cmp #'.'
    bne +
    jmp asm_directive
+
    jsr asm_read_name
    ldx asm_name_length
    beq .syntax
    cmp #':'
    bne +
    jmp .label
+   cpx #3
    bne .syntax
    cmp #33
    bcc .lookup
    cmp #';'
    beq .lookup
.syntax:
    jmp asm_syntax
.lookup:
    jsr asm_before_code
    lda #<asm_modes
    sta .row+1
    lda #>asm_modes
    sta .row+2
.loop:
    ldy #0
    jsr .row
    beq .syntax
    tax
    ldy #3
.compare:
    jsr .row
    cmp asm_name-1,y
    bne .advance
    dey
    bne .compare
    stx asm_mode_count
    ldy #4
    jsr .row
    sta asm_first_mode
    jsr asm_operand
    jsr .find_mode
    bcc .opcode
    lda asm_mode
    sec
    sbc #3
    cmp #3
    bcs .bad
    adc #6
    sta asm_mode
    jsr .find_mode
    bcs .bad
.opcode:
    jsr asm_track_opcode
    jsr asm_put
    lda asm_mode
    cmp #2
    bcc .done
    jsr asm_write_low
    lda asm_mode
    sec
    sbc #6
    cmp #4
    bcc asm_write_high
.done:
    rts
.label:
    jsr asm_before_code
    jsr asm_define_label
    jsr asm_step
    jsr asm_space
    cmp #33
    bcc .check_end
    cmp #';'
    beq .check_end
    jmp asm_statement
.check_end:
    rts
.advance:
    txa
    asl
    clc
    adc #4
    adc .row+1
    sta .row+1
    bcc +
    inc .row+2
+   jmp .loop
.bad:
    jmp asm_syntax
.find_mode:
    ldx asm_mode_count
    ldy #4
.mode:
    jsr .row
    iny
    cmp asm_mode
    beq .found
    iny
    dex
    bne .mode
    sec
    rts
.found:
    jsr .row
    clc
    rts
.row:
    lda asm_modes,y
    rts

asm_write_low:
    jsr asm_record_fixup
    lda asm_number_low
    jmp asm_put
asm_write_high:
    lda asm_number_high
    jmp asm_put

!zone asm_directive
asm_directive:
    jsr asm_step
    jsr asm_read_name
    ldx asm_name_length
    cpx #4
    bne .extended
    ldy #0
    lda asm_name
    cmp #'b'
    beq .match
    ldy #4
.match:
    ldx #0
-   lda asm_name,x
    cmp .names,y
    bne .extended
    iny
    inx
    cpx #4
    bne -
    sty .value+1
    jsr asm_before_code
.value:
    lda #0
    cmp #4
    bne .wide
    jsr asm_byte_expression
    jsr asm_write_low
    jmp .comma
.wide:
    jsr asm_word_value
    jsr asm_write_low
    jsr asm_write_high
.comma:
    jsr asm_space
    cmp #','
    bne .done
    jsr asm_step
    jmp .value
.done:
    rts
.extended:
    jsr asm_require_layout
    jmp asm_extended_directive
.names: !text "byteword"

asm_require_layout:
    lda asm_layout_loaded
    bne +
    jsr load_asm_layout
    jsr asm_clear_relaxations
    inc asm_layout_loaded
+   rts

; The freshly decoded encoder keeps these calls inert for raw bodies.
asm_enter_body: jmp asm_noop
asm_before_code: jmp asm_noop
asm_track_opcode: jmp asm_noop
asm_end_body: jmp asm_plain_end
asm_capture_depth: jmp asm_noop
asm_check_branch: jmp asm_noop
asm_raw_branch: jmp asm_noop
asm_check_local_calls: jmp asm_noop

asm_noop:
    rts
asm_plain_end:
    lda #$60
    jmp asm_put

!zone asm_operand
asm_operand:
    ldx #0
    stx asm_mode
    stx asm_fixup
    jsr asm_space
    beq .done
    cmp #13
    beq .done
    cmp #10
    beq .done
    cmp #';'
    beq .done
    cmp #'#'
    beq .immediate
    cmp #'('
    bne +
    jmp .indirect
+
    cmp #'+'
    bne +
    jmp .positive
+
    cmp #'-'
    bne +
    jmp .negative
+
    ldx asm_first_mode
    cpx #12
    bne +
    jsr asm_read_name
    jmp asm_branch_label
+
    cmp #'@'
    bne +
    jmp asm_near_route
+   ora #$20
    cmp #'a'
    bne .address
    cpx #1
    bne .address
    jsr asm_step
    cmp #33
    bcc .accumulator
    cmp #';'
    beq .accumulator
    lda asm_cursor
    bne +
    dec asm_cursor+1
+   dec asm_cursor
.address:
    jsr asm_expression
    ldx #3
    lda asm_number_high
    ora asm_has_label
    beq asm_address_mode
    ldx #6
asm_address_mode:
    stx asm_mode
    jsr asm_space
    cmp #','
    bne .done
    jsr asm_step
    jsr asm_register
    clc
    adc asm_mode
    sta asm_mode
.done:
    rts
.accumulator:
    lda #1
    sta asm_mode
    rts
.immediate:
    jsr asm_step
    jsr asm_byte_expression
    lda #2
    sta asm_mode
    rts
.short:
    sta asm_mode
    lda asm_number_high
    ora asm_fixup
    beq .done
    jmp asm_syntax
.indirect:
    jsr asm_step
    jsr asm_expression
    jsr asm_space
    cmp #','
    bne .after_index
    jsr asm_step
    jsr asm_register
    cmp #1
    bne .bad
    jsr .close
    lda #10
    bne .short
.after_index:
    jsr .close
    jsr asm_space
    cmp #','
    beq .after_y
    lda #9
    sta asm_mode
    rts
.after_y:
    jsr asm_step
    jsr asm_register
    cmp #2
    bne .bad
    lda #11
    bne .short
.close:
    jsr asm_space
    cmp #')'
    bne .bad
    jmp asm_step
.positive:
    jsr .displacement
    lda asm_number_low
    bmi .bad
    bpl .relative
.negative:
    jsr .displacement
    lda asm_number_low
    cmp #129
    bcs .bad
    lda #0
    sec
    sbc asm_number_low
    sta asm_number_low
.relative:
    lda #12
    bne .short
.displacement:
    jsr asm_raw_branch
    jsr asm_step
    jsr asm_number
    lda asm_value_is_label
    bne .bad
    rts
.bad:
    jmp asm_syntax

asm_register:
    jsr asm_space
    ora #$20
    sec
    sbc #'x'-1
    beq .bad
    cmp #3
    bcs .bad
    pha
    jsr asm_step
    pla
    rts

!zone asm_number
asm_number:
    lda #0
    sta asm_number_low
    sta asm_number_high
    sta asm_value_is_label
    jsr asm_space
    cmp #39
    bne +
    jmp .character
+
    ldx #10
    cmp #'$'
    bne +
    ldx #16
    bne .prefix
+   cmp #'%'
    beq .binary
    cmp #'0'
    bcc .name
    cmp #'9'+1
    bcc .start
.name:
    jmp asm_constant
.binary:
    ldx #2
.prefix:
    jsr asm_step
.start:
    stx asm_radix
    lda #0
    sta .seen
.digit:
    jsr asm_read
    cmp #'0'
    bcc .finish
    cmp #'9'+1
    bcc .decimal
    ora #$20
    cmp #'a'
    bcc .finish
    cmp #'f'+1
    bcs .finish
    sec
    sbc #'a'-10
    bcs .check
.decimal:
    sec
    sbc #'0'
.check:
    cmp asm_radix
    bcs .finish
    sta .digit_value
    lda #1
    sta .seen
    lda asm_number_low
    sta .multiplier_low
    lda asm_number_high
    sta .multiplier_high
    ldx asm_radix
    dex
.multiply:
    clc
    lda asm_number_low
    adc .multiplier_low
    sta asm_number_low
    lda asm_number_high
    adc .multiplier_high
    sta asm_number_high
    bcs .bad
    dex
    bne .multiply
    clc
    lda asm_number_low
    adc .digit_value
    sta asm_number_low
    bcc +
    inc asm_number_high
    beq .bad
+   jsr asm_step
    jmp .digit
.finish:
    lda .seen
    beq .bad
    rts
.character:
    jsr asm_step
    beq .bad
    cmp #13
    beq .bad
    cmp #10
    beq .bad
    sta asm_number_low
    jsr asm_step
    cmp #39
    bne .bad
    jmp asm_step
.bad:
    jmp asm_syntax
.seen: !byte 0
.digit_value: !byte 0
.multiplier_low: !byte 0
.multiplier_high: !byte 0

asm_layout_loaded: !byte 0
asm_relax_index: !byte 0
asm_cursor: !word 0
asm_end: !word 0
asm_page: !byte 0
asm_name: !fill 8,0
asm_first_mode: !byte 0
asm_mode: !byte 0
asm_mode_count: !byte 0
asm_number_low: !byte 0
asm_number_high: !byte 0
asm_radix: !byte 0

!source "src/asmsymbols.asm"
!source "src/asmfixups.asm"

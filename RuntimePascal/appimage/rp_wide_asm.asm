; Assemble the current raw Assembly source buffer into an owned REU image.
; Include with the linked compiler symbols, rp_appimage, and rp_wide_link.
; The caller initializes the image with rp_wide_reset and sets edit_length.
; rp_wide_metadata can override the separate 20-byte symbol workspace.
; Success registers one page-aligned module. A=0 on success, or a compiler
; error on failure. The previous module list survives a failed assembly.

!if (<rp_image_buffer) | (<source) | (<rp_image_max_size) { !error "Wide assembly needs page-aligned memory bounds" }

!macro rp_wide_asm_redirect .entry, .handler {
    lda #$4c
    sta .entry
    lda #<.handler
    sta .entry+1
    lda #>.handler
    sta .entry+2
}

!zone rp_wide_asm
rp_wide_assemble:
    php
    cld
    lda $01
    pha
    and #$fe
    sta $01
    lda #0
    sta .registered
    sta last_error
    sta source_diagnostic
    sta rp_wide_asm_module_name
    ldx rp_wide_count
    bne .keep_references
    sta rp_wide_reference_count
.keep_references:
    lda rp_wide_reference_count
    sta .saved_references
    jsr .assemble
    sta .status
    beq .restore
    lda .saved_references
    sta rp_wide_reference_count
    ldx .registered
    beq .restore
    dec rp_wide_count
    lda rp_wide_offset
    sta rp_wide_size
    lda rp_wide_offset+1
    sta rp_wide_size+1
.restore:
    lda #$ff
    sta active_overlay
    pla
    sta $01
    plp
    lda .status
    cmp #1
    rts

.assemble:
    lda source_limit_page
    cmp edit_length+1
    bcc .bad_extent
    lda rp_wide_size
    bne .bad_extent
    lda #>rp_image_max_size
    sec
    sbc rp_wide_size+1
    bcc .bad_extent
    sta .limit
    lda #phase_emit
    jsr overlay_load
    bcc .load
    lda #err_reu
    jmp fail
.bad_extent:
    lda #err_limit
    jmp fail
.load:
    tsx
    stx emit_sp
    lda #>asm_encoder_ram
    ldy #>statement_workspace
    jsr park_execution_range
    jsr rp_wide_macro_save
    jsr .load_guard
    ldx #0
    jsr load_asm_seed
    ldx #1
    jsr load_asm_seed
    jsr .raw_extent
    jsr .reset_source
    jsr rp_wide_macro_detect
    bcc .configure
    jsr rp_wide_macro_expand
.configure:
    ; The decoded Emit tools are reloaded for the next compiler operation.
    +rp_wide_asm_redirect asm_put, rp_wide_asm_put
    +rp_wide_asm_redirect asm_record_fixup, rp_wide_asm_fixup
    +rp_wide_asm_redirect asm_constant, rp_wide_asm_number_name
    +rp_wide_asm_redirect asm_expression, rp_wide_asm_expression
    +rp_wide_asm_redirect asm_directive, rp_wide_asm_directive
    +rp_wide_asm_redirect asm_word_value, asm_expression
    +rp_wide_asm_redirect asm_require_layout, asm_syntax

    lda #0
    sta asm_pass
    sta asm_label_count
    sta asm_needs_symbols
    sta rp_wide_asm_qualified
    sta body_index
    sta var_count
    sta rp_image_chunk
    jsr .body

    lda rp_wide_asm_module_name
    beq .length
    ldx #7
-   lda rp_wide_asm_module_name,x
    sta rp_wide_query_module,x
    dex
    bpl -
    jsr rp_wide_find_module
    bcs .length
    jmp asm_syntax

.length:
    lda #0
    sta rp_wide_length
    lda scratch_offset
    sta asm_image_end
    cmp #1
    lda code_page
    sta asm_image_end+1
    adc #0                      ; include any partial page in the image
    sta rp_wide_length+1
    jsr rp_wide_add
    bcc .emit
    jmp emit_limit
.emit:
    sta rp_wide_asm_slot
    inc .registered
    jsr rp_wide_register_module_name
    lda rp_wide_offset+1
    clc
    adc #>rp_image_start
    sta rp_wide_asm_base_page
    inc asm_pass
    jsr .body
    lda code_page
    cmp asm_image_end+1
    bne .changed
    ldy scratch_offset
    cpy asm_image_end
    bne .changed
    cpy #0
    beq .done
    lda #0
.pad:
    sta rp_image_buffer,y
    iny
    bne .pad
    jsr rp_wide_asm_flush
.done:
    lda #0
    rts
.changed:
    jmp asm_syntax
.body:
    lda #0
    sta scratch_offset
    sta code_page
    jsr .reset_source
    jmp asm_body

.raw_extent:
    lda #>source
    sta rp_wide_start_page
    lda edit_length
    sta asm_end
    lda edit_length+1
    clc
    adc #>source
    sta asm_end+1
    rts

.reset_source:
    lda #0
    sta asm_cursor
    lda rp_wide_start_page
    sta asm_cursor+1
    lda #$ff
    sta asm_page
    rts

; The ordinary Parse header normally loads the checked tool directory.
; Raw source starts at Emit, so read that same packed header explicitly.
.load_guard:
    lda #<asm_header_packed_ram
    sta dma_c64
    lda #>asm_header_packed_ram
    sta dma_c64+1
    lda #<asm_header_reu
    sta dma_reu
    lda host_reu_page
    clc
    adc #>asm_header_reu
    sta dma_reu+1
!if hosted {
    lda host_reu_bank
} else {
    lda #1
}
    sta dma_reu+2
    lda #<asm_header_token_bytes
    sta dma_len
    lda #>asm_header_token_bytes
    sta dma_len+1
    lda #$91
    jsr dma
    jsr checksum_staged_seed
    beq .guard_valid
    lda #err_reu
    jmp abort_emit
.guard_valid:
    jmp unpack_two_staged_blocks

.registered: !byte 0
.saved_references: !byte 0
.status: !byte 0
.limit: !byte 0
rp_wide_asm_limit = .limit
rp_wide_asm_base_page: !byte 0
rp_wide_asm_slot: !byte 0
rp_wide_asm_module_name: !fill 8,0
rp_wide_asm_qualified: !byte 0
rp_wide_start_page: !byte 0

!source "appimage/rp_wide_macros.asm"

rp_wide_register_module_name:
    ldx rp_wide_asm_slot
    lda #0
    sta rp_wide_export_counts,x
    txa
    asl
    asl
    asl
    tax
    ldy #0
-   lda rp_wide_asm_module_name
    beq .empty
    lda rp_wide_asm_module_name,y
.empty:
    sta rp_wide_module_names,x
    inx
    iny
    cpy #8
    bcc -
    rts

!zone rp_wide_asm_put
rp_wide_asm_put:
    pha
    lda code_page
    cmp rp_wide_asm_limit
    bcc .room
    jmp emit_limit
.room:
    ldy scratch_offset
    lda asm_pass
    beq .advance
    pla
    pha
    sta rp_image_buffer,y
.advance:
    iny
    sty scratch_offset
    bne .done
    lda asm_pass
    beq .new_page
    txa
    pha
    jsr rp_wide_asm_flush
    pla
    tax
    ldy #0
.new_page:
    inc code_page
.done:
    pla
    rts

!zone rp_wide_asm_flush
rp_wide_asm_flush:
    php
    sei
    lda #0
    sta $df04
    sta rp_image_chunk
    lda rp_wide_offset+1
    clc
    adc code_page
    sta $df05
    lda rp_wide_bank
    sta $df06
    lda #$90
    jsr rp_image_dma
    plp
    cmp #0
    beq .done
    lda #err_reu
    jmp abort_emit
.done:
    rts

; The assembler has already validated a local label's 16-bit offset.
; Page-aligned modules also preserve its low byte for the < operator.
!zone rp_wide_asm_fixup
rp_wide_asm_fixup:
    lda rp_wide_asm_qualified
    bne .qualified
    lda asm_pass
    beq .done
    lda asm_fixup
    beq .done
    cmp #rel_image_word
    beq .word
    cmp #rel_image_high
    bne .invalid
    lda asm_number_low
    clc
    adc rp_wide_asm_base_page
    sta asm_number_low
    rts
.word:
    lda asm_number_high
    clc
    adc rp_wide_asm_base_page
    sta asm_number_high
.done:
    rts
.qualified:
    lda #0
    sta rp_wide_asm_qualified
    lda asm_pass
    beq .done
    lda scratch_offset
    sta rp_wide_operand
    lda code_page
    sta rp_wide_operand+1
    lda asm_fixup
    beq .save                    ; the native '<' selector clears the kind
    cmp #rel_image_high
    beq .high_part
    cmp #rel_image_word
    bne .invalid
    lda #rp_wide_word
    bne .save
.high_part:
    lda #rp_wide_high
.save:
    ldx rp_wide_asm_slot
    jsr rp_wide_save_reference
    bcc .done
    jmp rp_wide_asm_symbol_error
.invalid:
    jmp asm_syntax

rp_wide_asm_number_name:
    jsr asm_read_name
    lda asm_name_length
    beq .invalid
    jmp asm_label_value

rp_wide_asm_symbol_error:
    cmp #rp_wide_err_slots
    bne .check_reu
    jmp emit_limit
.check_reu:
    cmp #rp_wide_err_dma
    bne .invalid
    lda #err_reu
    jmp abort_emit

; A qualified name has an absolute operand width on both passes. The
; existing expression/byte selector handles literals and local labels.
!zone rp_wide_asm_expression
rp_wide_asm_expression:
    lda #0
    sta rp_wide_asm_qualified
    jsr asm_space
    cmp #'_'
    beq .probe
    ora #$20
    cmp #'a'
    bcc .ordinary
    cmp #'z'+1
    bcs .ordinary
.probe:
    lda asm_cursor
    sta .start
    lda asm_cursor+1
    sta .start+1
    jsr asm_read_name
    cmp #'.'
    bne .restore
    ldx #7
-   lda asm_name,x
    sta rp_wide_query_module,x
    dex
    bpl -
    jsr asm_step
    jsr asm_read_name
    lda asm_name_length
    beq .invalid
    ldx #7
-   lda asm_name,x
    sta rp_wide_query_symbol,x
    dex
    bpl -
    jsr asm_space
    cmp #'+'
    beq .invalid
    cmp #'-'
    beq .invalid
    lda #1
    sta asm_has_label
    sta rp_wide_asm_qualified
    lda #0
    sta asm_number_low
    sta asm_number_high
    lda #rel_image_word
    sta asm_fixup
    rts
.restore:
    lda .start
    sta asm_cursor
    lda .start+1
    sta asm_cursor+1
.ordinary:
    lda #0
    sta asm_has_label
    jmp asm_expression+5         ; resume after the native flag reset
.invalid:
    jmp asm_syntax
.start: !word 0

!zone rp_wide_asm_directive
rp_wide_asm_directive:
    jsr asm_step
    jsr asm_read_name
    ldx asm_name_length
    cpx #6
    beq .symbol_directive
    cpx #4
    bne .standard
    ldx #3
.match:
    lda asm_name,x
    cmp .fill,x
    bne .standard
    dex
    bpl .match
    jsr asm_expression
    lda asm_has_label
    bne .bad_fill
    lda asm_number_low
    sta .count
    lda asm_number_high
    sta .count+1
    jsr asm_space
    cmp #','
    bne .bad_fill
    jsr asm_step
    jsr asm_byte_expression
    lda asm_has_label
    bne .bad_fill
    jmp .emit_fill
.bad_fill:
    jmp asm_syntax
.standard:
    jmp asm_directive+6          ; resume after the two scanner calls
.symbol_directive:
    ldy #0
    lda asm_name
    cmp #'m'
    beq .known_name
    ldy #6
.known_name:
    ldx #0
-   lda asm_name,x
    cmp .names,y
    bne .standard
    iny
    inx
    cpx #6
    bcc -
    cpy #6
    bne .export
    jsr .identifier
    lda asm_pass
    bne .recorded
    lda rp_wide_asm_module_name
    bne .invalid
    ldx #7
-   lda asm_name,x
    sta rp_wide_asm_module_name,x
    dex
    bpl -
.recorded:
    rts
.export:
    jsr .identifier
    lda asm_pass
    beq .recorded
    lda rp_wide_asm_module_name
    beq .invalid
    jsr asm_find_label
    bcs .invalid
    lda asm_label_lo,x
    sta rp_wide_symbol
    cmp asm_image_end
    lda asm_label_hi,x
    sta rp_wide_symbol+1
    sbc asm_image_end+1
    bcs .invalid
    ldx #7
-   lda asm_name,x
    sta rp_wide_query_symbol,x
    dex
    bpl -
    lda rp_wide_asm_slot
    sta rp_wide_query_slot
    jsr rp_wide_save_export
    bcc .recorded
    jmp rp_wide_asm_symbol_error
.identifier:
    jsr asm_space
    jsr asm_read_name
    lda asm_name_length
    bne .recorded
.invalid:
    jmp asm_syntax
.emit_fill:
    ; Layout advances in one operation. Emission writes complete pages
    ; to REU and leaves the last partial page in the shared output buffer.
    lda scratch_offset
    clc
    adc .count
    sta .end
    lda code_page
    adc .count+1
    bcs .limit
    cmp rp_wide_asm_limit
    bcc .room
    bne .limit
    ldy .end
    bne .limit
.room:
    sta .end+1
    lda asm_pass
    bne .write
    lda .end+1
    sta code_page
    lda .end
    sta scratch_offset
    rts
.write:
    ldy scratch_offset
.page:
    lda code_page
    cmp .end+1
    beq .partial
    lda asm_number_low
-   sta rp_image_buffer,y
    iny
    bne -
    jsr rp_wide_asm_flush
    inc code_page
    ldy #0
    beq .page
.partial:
    cpy .end
    beq .done
    lda asm_number_low
-   sta rp_image_buffer,y
    iny
    cpy .end
    bne -
.done:
    sty scratch_offset
    rts
.limit:
    jmp emit_limit
.fill: !text "fill"
.names: !text "moduleexport"
.count: !word 0
.end: !word 0

!source "appimage/rp_wide_names.asm"

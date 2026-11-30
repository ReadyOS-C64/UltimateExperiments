; Resolve the nominal destination first. A capture emits a packed
; destination word, kept on the Run stack across the actual call.
abi_result_destination_captured = 1
!zone abi_read_result_destination
abi_read_result_destination:
    jsr asm_space
    cmp #'='
    bne .bad
    jsr asm_step
    cmp #'>'
    bne .bad
    jsr asm_step
    lda asm_call_result_roots
    lsr
    lsr
    lsr
    lsr
    ora #abi_value_record
    sta abi_call_reference
    jsr abi_read_value
    jsr abi_value_match_argument
    bne .bad
    lda abi_value_words
    sta abi_result_words
    lda abi_value_mask
    sta abi_result_widths
    lda abi_value_source_key
    bne .storage
    sta abi_result_destination_mode
    lda abi_value_slot
    sta abi_result_destination
    jmp .reserve
.bad:
    jmp abi_call_error
.storage:
    cmp #abi_owned_value_key
    bne .pointer
    lda abi_reference_slot
    and #$20
    bne .row
    lda abi_owned_address_lo
    sta abi_result_destination
    ldx abi_owned_address_hi
    dex                            ; private handles have one-based pages
    txa
    ora #array_record_copy
    sta abi_result_destination_mode
    bne .reserve
.row:
    jsr abi_capture_record_index
    jmp .private
.pointer:
    jsr abi_checked_value_handle
    lda abi_value_source_key
    cmp #abi_private_value_key
    beq .private
    jsr abi_normalize_borrowed_value
    ldx #$49                       ; EOR #mode retains invalid handle tags
    ldy #array_string_reference_copy
    bne .capture
.private:
    ldx #$69                       ; ADC #mode converts the one-based page
    ldy #array_record_copy-1
.capture:
    stx .pack_operation
    sty .pack_operand
    ldx #0
.byte:
    lda .pack_shape,x
    jsr asm_put
    inx
    cpx #.shape_end-.pack_shape
    bne .byte
    jsr abi_push_register_word
    jsr abi_add_word_depth
    lda #abi_result_destination_captured
    sta abi_result_destination_mode
.reserve:
    lda abi_result_words
    jmp abi_reserve_record_words

.pack_shape:
    !byte $48,$8a,$18               ; PHA / TXA / CLC
.pack_operation: !byte 0
.pack_operand: !byte 0
    !byte $aa,$68                  ; TAX / PLA
.shape_end:

abi_emit_saved_result_destination:
    lda abi_result_words
    asl
    adc #1
    sta parameter_offset
    ldy scratch_offset
    jsr load_stack_word
    sty scratch_offset
    jsr abi_push_register_word
    jmp abi_add_word_depth

abi_result_words: !byte 0
abi_result_widths: !byte 0
abi_result_destination: !byte 0
abi_result_destination_mode: !byte 0

; Initially R result bytes precede the captured handle and N prepared
; argument bytes. Park a duplicate handle below the move, then pop it
; into the two slots beyond the resulting N arguments and R result bytes.
!zone abi_prepared_result_destination
abi_save_prepared_result_destination:
    lda abi_reserved_record_bytes
    clc
    adc #2
    sta .saved_low
    sta .clear_low
    tax
    dex
    stx .saved_high
    stx .clear_high
    ldx #0
.save:
    lda .save_code,x
    jsr asm_put
    inx
    cpx #.save_end-.save_code
    bne .save
    rts

.save_code:
    !byte $ba,$bd                 ; TSX / LDA $0100+low offset,X / PHA
.saved_low: !byte 0,1,$48
    !byte $bd                     ; LDA $0100+high offset,X / PHA
.saved_high: !byte 0,1,$48
    !byte $a9,0,$9d                ; zero the original handle bytes
.clear_low: !byte 0,1
    !byte $9d
.clear_high: !byte 0,1
.save_end:

    jmp asm_return_value
    jmp asm_check_raw_return

!zone asm_return_value
asm_return_value:
    lda abi_return_kind
    cmp #typed_record_value_result
    beq .record
!ifdef native_string_signature_rows {
    jmp asm_maybe_bounded_return
} else {
    jmp abi_return
}
.record:
    jsr abi_require_balanced
    ldx body_index
    lda asm_record_rows+max_bodies+max_imports,x
    lsr
    lsr
    lsr
    lsr
    ora #abi_value_record
    sta abi_call_reference
    jsr abi_read_value
    jsr abi_value_match_argument
    beq .matched
    jmp abi_call_error
.matched:
    lda abi_value_source_key
    beq .frame
    jsr abi_push_stored_value
.frame:
    ; Bytes beyond the routine's locals, explicit arguments and return
    ; address belong to the caller. A stored operand has temporary words
    ; on top of the same frame and starts at SP+1.
    lda emit_local_count
    clc
    adc abi_arg_count
    asl
    adc #3
    adc abi_depth
    sta .destination
    lda #1
    ldx abi_depth
    bne .source_ready
    lda abi_value_slot
    clc
    adc abi_value_words
    asl
    sta .source
    lda .destination
    sec
    sbc .source
.source_ready:
    sta .source
    lda abi_value_words
    asl
    sta .copy_size
    jsr asm_emit_record_copy

    lda abi_depth
    beq .frame_bytes
    lda abi_value_words
    ldx #type_procedure
    jsr abi_cleanup_words          ; the snapshot already zero-extended its bytes
    jmp .return
.frame_bytes:
    ; Byte leaves of a raw incoming frame may carry a nonzero high
    ; byte. The field mask starts at the first declaration leaf.
    lda .copy_size
    clc
    adc .destination
    sta .byte_high
    lda #$ba                       ; TSX
    jsr asm_put
    lda #0
    jsr abi_immediate
    ldx abi_value_words
.leaf:
    dec .byte_high
    dec .byte_high
    lsr abi_value_mask
    bcs .next
    lda #$9d                       ; STA $0100+offset,X
    jsr asm_put
    lda .byte_high
    jsr asm_put
    lda #1
    jsr asm_put
.next:
    dex
    bne .leaf
.return:
    lda #type_procedure            ; there is no A/X result to preserve
    sta result_type
    jmp abi_return

; The move variant also clears each source byte after reading it. The
; forward move writes into a lower gap, so a later read always sees its
; original byte. The shared tail branches back over the emitted width.
asm_emit_record_copy:
    lda #asm_record_copy_tail
    bne .setup
asm_emit_record_move:
    lda #asm_record_copy_clear
.setup:
    sta asm_record_copy_skip+1
    clc
    adc #<(.copy_loop-.copy_end-1-asm_record_copy_clear)
    sta asm_record_copy_branch+1
    ldx #0
    jmp asm_record_copy_emit_loop
asm_record_copy_branch:
    lda #0
    jmp asm_put

.copy:
    !byte $ba,$a0                  ; TSX / LDY #byte count
.copy_size: !byte 0
.copy_loop:
    !byte $bd                      ; LDA $0100+source,X
.source: !word $0100
    !byte $9d                      ; STA $0100+destination,X
.destination: !word $0100
.clear:
    !byte $a9,0,$9d                ; LDA #0 / STA $0100+source,X
.clear_source: !word $0100
.tail:
    !byte $e8,$88,$d0              ; INX / DEY / BNE (patched displacement)
.copy_end:
.byte_high: !byte 0
asm_record_copy_code = .copy
asm_record_copy_size = .copy_end-.copy
asm_record_copy_clear = .clear-.copy
asm_record_copy_tail = .tail-.copy
asm_record_copy_bytes = .copy_size
asm_record_copy_source = .source
asm_record_copy_dest = .destination
asm_record_move_source = .clear_source


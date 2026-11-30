; Keep the queued words in place while emitting a second ABI argument
; list. Ordinary arguments replay their captured stack bytes. A string
; reference is copied into a separate cell of the formal capacity.
!zone asm_emit_bounded_prepared
asm_emit_bounded_prepared:
    lda asm_bounded_call_mode
    beq .ordinary
    lda #1
    sta asm_bounded_in_prepared
    lda abi_prepared
    sta asm_bounded_old_words
    asl
    sta .queue_bytes+1
    jsr abi_known_depth
    sec
.queue_bytes:
    sbc #0
    sta asm_bounded_queue_base
    jmp asm_emit_bounded_call
.ordinary:
    ldx #0
.next:
    jsr abi_next_argument_kind
    beq .ready
    jsr asm_match_prepared_argument
    inx
    bne .next
.ready:
    cpx abi_prepared_count
    bne asm_bad_prepared_argument
    lda abi_prepared
    sta abi_call_arity
    jsr asm_clear_prepared
    jsr asm_result_emit_prepared
    lda #0
    rts

asm_clear_prepared:
    lda #0
    sta abi_prepared
    sta abi_prepared_count
    rts

asm_emit_prepared_argument:
    cpx abi_prepared_count
    bcs asm_bad_prepared_argument
    ldy asm_bounded_capacities,x
    bne .string
    jsr asm_match_prepared_argument
    jmp asm_replay_prepared_words
.string:
    lda abi_prepared_kinds,x
    cmp #signature_array|signature_string
    bne asm_bad_prepared_argument
    jmp asm_emit_bounded_snapshot

asm_match_prepared_argument:
    jsr abi_reference_wire_kind
    sta abi_call_reference
    lda abi_prepared_kinds,x
    jsr asm_value_storage_ram
    bne asm_bad_prepared_argument
    rts
asm_bad_prepared_argument:
    jmp abi_call_error

!zone asm_replay_prepared_words
asm_replay_prepared_words:
    lda asm_prepared_offsets,x
    asl
    sta .start_bytes+1
    lda abi_depth
    sec
    sbc asm_bounded_queue_base
    sec
.start_bytes:
    sbc #0
    sta parameter_offset
    txa
    tay
    iny
    cpy abi_prepared_count
    bcc .following
    lda abi_prepared
    bne .width
.following:
    lda asm_prepared_offsets,y
.width:
    sec
    sbc asm_prepared_offsets,x
    asl
    beq asm_bad_prepared_argument
    sta .bytes
    clc
    adc abi_depth
    cmp #65
    bcs asm_bad_prepared_argument
    sta abi_depth
    ldy scratch_offset
    jsr emit_stack_index
    lda #$a0                     ; LDY #physical byte count
    jsr put
    lda .bytes
    jsr put
    ldx #0
-   lda .loop,x
    jsr put
    inx
    cpx #.end-.loop
    bne -
    sty scratch_offset
    rts
.loop:
    lda $0100,x
    pha
    dex
    dey
    bne .loop
.end:
.bytes: !byte 0

asm_bounded_in_prepared: !byte 0
asm_bounded_old_words: !byte 0
asm_bounded_queue_base: !byte 0

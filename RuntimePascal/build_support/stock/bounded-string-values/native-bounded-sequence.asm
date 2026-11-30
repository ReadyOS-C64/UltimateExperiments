; A snapshot holds one or more fragments. Its capacity is the formal's
; bound, and every fragment uses the same checked Array.WriteXB key.
!zone parse_bounded_value_term
parse_bounded_value_term:
    pha
    lda string_assignment_mode
    pha
    lda bounded_string_groups
    pha
    lda #0
    sta bounded_string_groups
    jsr .term
    pla
    sta bounded_string_groups
    pla
    sta string_assignment_mode
    pla
    sta term_products,x
    lda term_count
    sta argument_end,x
    rts
.term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    lda #array_string_copy
    sta string_assignment_mode
.next:
    jsr .piece
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcc .seal
    cmp #array_string_concat_last
    bcc .next
.seal:
    jsr seal_bounded_copy_key
    lda #term_bounded_string_actual
    ldx #0
    jmp save_term
.piece:
    lda current_term
    pha
    jsr reserve_term
    jsr parse_bounded_source_words
    jsr finish_bounded_source_words
    lda string_assignment_mode
    sta value
    lda #0
    sta value+1
    lda #term_bounded_string_piece
    ldx #0
    jmp save_term

!zone parse_bounded_source_words
parse_bounded_source_words:
    lda #$ff
    sta array_span
.opening:
    jsr peek
    cmp #'('
    bne .read
    inc bounded_string_groups
    lda bounded_string_groups
    cmp #max_expression_depth
    bcs .bad
    jsr bump
    jmp .opening
.read:
    jsr parse_string_assignment_source
    bcs +
    lda #0
    jsr append_string_operand
    clc
    rts
+   jsr try_copy_bounded_source
    bcc .whole
    jsr peek
    ora #$20
    jsr is_letter
    bcc .bad
    jsr append_bounded_character
    sec
    rts
.whole:
    clc
    rts
.bad:
    jmp syntax

; Keep addition as a fragment delimiter. A byte-valued term can itself
; be a call or a selector, and its argument occupies one hardware word.
append_bounded_character:
    lda expression_type
    pha
    lda #type_byte
    sta expression_type
    lda term_count
    pha
    lda #0
    jsr term
    pla
    tay
    jsr finish_array_argument
    pla
    sta expression_type
    rts

; The scalar source's second word carries the append phase. A whole
; source already supplied both descriptor words.
finish_bounded_source_words:
    php
    jsr select_bounded_sequence_mode
    plp
    bcc +
    lda string_assignment_mode
    sta value
    lda #string_character_bound
    sta value+1
    jmp array_literal_argument
+   rts

; Leave the enclosing call or Exit delimiter for its own parser. Only
; parentheses opened in this string expression can close here.
!zone select_bounded_sequence_mode
select_bounded_sequence_mode:
    jsr peek
    ldx bounded_string_groups
    beq .mode
    cmp #'+'
    beq .mode
    cmp #')'
    bne .bad
    dec bounded_string_groups
    jsr bump
    jmp select_bounded_sequence_mode
.mode:
    jmp bounded_string_mode_at_token
.bad:
    jmp syntax

bounded_string_groups: !byte 0

; The caller's scope releases the pooled actual. Each fragment uses two
; descriptors for the checked copy, and the stable original stays below
; them for the final call. The Run concat stack handles nested fragments.
!zone emit_bounded_actual
emit_bounded_actual:
    txa
    pha
    lda term_products,x
    pha
    tax
    lda #emit_string_reservation
    jsr emit_string_value_operation
    pla
    tax
    lda #emit_string_reference
    jsr emit_string_value_operation
    pla
    tax
    txa
    pha                         ; original term and its import key
    lda expression_stack
    pha
    lda outer_stack
    clc
    adc #8
    sta expression_stack
    inx
.piece:
    stx emit_term_index
    txa
    pha
    lda term_low,x
    cmp #array_string_concat_first
    bcs +
    lda #frame_string_bound
+   ora #1
    tax
    lda #emit_string_copy_destination
    jsr emit_string_value_operation
    ldx emit_term_index
    lda #2
    jsr emit_argument_span
    pla
    tax
    lda term_next,x
    pha
    tsx
    lda $0103,x                  ; next piece, saved stack depth, original term
    tax
    stx emit_term_index
    lda #4
    sta emitted_args
    lda #type_procedure
    sta emit_type
    ; Both managed actual kinds already take the typed external path.
    jsr emit_call_target
    stx .end+1
    pla
    tax
.end:
    cpx #0
    bne .piece
    pla
    sta expression_stack
    pla
    tax
!ifdef native_record_string_expressions {
    lda term_kind,x
    cmp #term_record_string_actual
    bne .reference
    lda #emit_string_record_actual_address
    jsr emit_string_value_operation
    lda #1
    bne .ready
.reference:
}
    lda #2
.ready:
    ldx .end+1
    clc
    rts

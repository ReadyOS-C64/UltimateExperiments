; Flat statement records carry expression ranges and symbolic jump targets.
; Only the outer body may end with the function-result assignment.

; A concatenation is a contiguous series of calls. Only its last call
; commits the checked result to the destination.
!zone parse_string_assignment
parse_string_assignment:
    +punctuation ':'
    +punctuation '='
    lda #array_string_copy
    sta string_assignment_mode
.next:
    lda #stmt_call
    jsr add_statement
    txa
    pha
    jsr parse_string_assignment_term
    pla
    tax
    jsr finish_statement_terms
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcc .done
    cmp #array_string_concat_last
    bcc .next
.done:
    lda #stmt_call
    rts

select_string_assignment_mode:
    jsr string_assignment_delimiter
    cmp #'+'
    bne .last_part
    jsr bump
    lda string_assignment_mode
    cmp #array_string_concat_first
    lda #array_string_concat_first
    bcc .selected
    lda #array_string_concat_next
    bne .selected
.last_part:
    lda string_assignment_mode
    cmp #array_string_concat_first
    bcc .selected
    lda #array_string_concat_last
.selected:
    sta string_assignment_mode
    rts

!zone parse_statements
parse_statements:
    lda #0
    sta nesting
    lda #loop_outside
    sta loop_pending
    +kw key_begin
    lda body_type
    cmp #type_procedure
    bne .function_next
.procedure_next:
parse_statement_sequence:
    +try_kw key_end
    bcc .closed
    jsr parse_statement
    +try_kw key_end
    bcc .closed
    +punctuation ';'
    jmp .procedure_next
.function_next:
    +try_kw key_end
    bcc .check_exits
    jsr parse_statement
    cmp #stmt_result
    beq .result
    +try_kw key_end
    bcc .check_exits
    +punctuation ';'
    jmp .function_next
.check_exits:
    jmp verify_function_exit
.result:
    jsr peek
    cmp #';'
    bne +
    jsr bump
+   +kw key_end
.closed:
    rts

!zone parse_statement
parse_statement:
    +try_kw key_if
    bcs +
    jmp parse_if
+   +try_kw key_while
    bcs +
    jmp parse_while
+   +try_kw key_repeat
    bcs +
    jmp parse_repeat
+   +try_kw key_for
    bcs +
    jmp parse_for
+   +try_kw key_case
    bcs +
    jmp parse_case
+   +try_kw key_begin
    bcc .block
    jsr try_loop_word
    bcs parse_named_statement
    jmp parse_loop_jump
.block:
    jsr enter_nesting
    +try_kw key_end
    bcc .block_done
.block_next:
    jsr parse_statement
    +try_kw key_end
    bcc .block_done
    +punctuation ';'
    +try_kw key_end
    bcs .block_next
.block_done:
    dec nesting
    lda #stmt_assign
    rts

parse_named_statement:
    lda #0
    sta qualified_statement
    jsr name
    jsr peek
    cmp #'.'
    beq .qualified
    cmp #'['
    beq .indirect_jump
    cmp #'^'
    bne +
.indirect_jump:
    jmp .indirect
+   cmp #':'
    beq +
    jmp .call
+
    jsr select_local_assignment
    bcs +
    stx destination
    sta expression_type
    cpy #var_pointer
    beq .pointer
    lda #stmt_assign
    jmp .target
+
    jsr lookup_assignment_variable
    bcs .result
    cpx #$80
    bcs .borrowed_string
    sta expression_type
    lda for_controls
    and slot_bits,x
    beq +
    jmp syntax
+
    stx destination
    lda var_kinds,x
    and #(var_array|var_string|var_pointer)
    beq +
    cmp #var_pointer
    beq .pointer
    cmp #(var_array|var_string)
    beq .string
    jmp syntax
.borrowed_string:
    stx destination
.string:
    jmp parse_string_assignment
.pointer:
    jmp parse_pointer_assignment
+
    lda #stmt_assign
    beq .target
.qualified:
    jsr select_record_field
    bcs +
    jmp record_store_statement
+
    jsr qualified_tail
    jsr peek
    cmp #':'
    beq .qualified_store
    inc qualified_statement
    bne .call
.qualified_store:
    jsr qualified_variable_type
    bcc +
    jmp syntax
+
    sta expression_type
    jsr qualified_variable_id
    stx destination
    lda #stmt_assign
    beq .target
.result:
    lda nesting
    beq +
.bad:
    jmp syntax
+
    lda body_type
    cmp #type_procedure
    beq .bad
    jsr lookup_routine
    bcs .bad
    lda lookup_index
    cmp active_body
    bne .bad
    lda body_type
    sta expression_type
    lda #stmt_result
.target:
    ldx expression_type
    cpx #type_boolean
    beq .boolean
    jsr add_statement
    lda destination
    sta statement_target,x
    txa
    pha
    +punctuation ':'
    +punctuation '='
    jsr parse_expression
    jmp .save
.boolean:
    sta boolean_target_kind
    +punctuation ':'
    +punctuation '='
    jmp parse_boolean_assignment
.call:
    lda qualified_statement
    bne .invoke
    lda ident
    cmp #'e'
    bne .invoke
    jsr unshadowed_exit
    bcs .invoke
    jmp parse_exit
.invoke:
    lda #type_procedure
    sta expression_type
.indirect:
    pha
    lda #stmt_call
    jsr add_statement
    pla
    tay
    txa
    pha
    cpy #'^'
    beq .pointer_store
    cpy #'['
    bne .procedure
    jsr array_store_term
    jmp .save
.pointer_store:
    jsr pointer_store_term
    jmp .save
.procedure:
    jsr procedure_term
.save:
    pla
    tax
    lda term_count
    sta statement_end,x
    lda statement_kind,x
    rts

!zone parse_if
parse_if:
    jsr enter_nesting
    jsr parse_condition
    txa
    pha
    +kw key_then
    jsr parse_statement
    +try_kw key_else
    bcs .finish
    lda #0
    jsr add_condition_jump
    txa
    tay
    pla
    tax
    tya
    pha
    lda statement_count
    jsr patch_condition_chain
    jsr parse_statement
.finish:
    pla
    tax
    lda statement_count
    jsr patch_condition_chain
    dec nesting
    lda #stmt_assign
    rts

!zone parse_loop
parse_while:
    ldx #0
    beq parse_loop
parse_repeat:
    ldx #1
parse_loop:
    lda loop_pending
    pha                          ; restore the enclosing loop after patching
    lda #0
    sta loop_pending
    jsr enter_nesting
    cpx #0
    bne .repeat
    lda statement_count
    pha                          ; first predicate, for continue and the back edge
    jsr parse_condition
    txa
    pha
    +kw key_do
    jsr parse_statement
    lda #stmt_jump
    jsr add_statement
    txa
    tay
    pla
    tax
    pla
    sta statement_target,y
    pha
    lda statement_count
    jsr patch_condition_chain
    pla
    jmp .finish
.repeat:
    lda statement_count
    pha
.next:
    jsr parse_statement
    +try_kw key_until
    bcc .test
    +punctuation ';'
    +try_kw key_until
    bcs .next
.test:
    lda statement_count
    pha                          ; continue goes to the entire trailing condition
    jsr parse_condition
    pla
    sta condition_kind
    pla
    jsr patch_condition_chain
    lda condition_kind
.finish:
    jsr patch_loop_jumps
    pla
    sta loop_pending
    dec nesting
    lda #stmt_assign
    rts

; Each pending jump links to the previous index plus one. Zero ends the
; list. The kind byte marks a continue edge while it is pending.
!zone try_loop_word
; Match a standalone loop statement and return its pending-edge tag in A.
; Keep explicit calls, assignments and qualified names on the named path.
try_loop_word:
    jsr read_char
    ora #$20
    ldx #key_break-keywords
    cmp #'b'
    beq .match
    ldx #key_continue-keywords
    cmp #'c'
    bne .absent
.match:
    jsr match_word_at_cursor
    bcs .return
    jsr peek
    cmp #'('
    beq .named
    cmp #':'
    beq .named
    cmp #'.'
    beq .named
    cpx #key_continue-keywords+1 ; X is past the matched spelling
    lda #0
    ror                          ; bit 7 tags a continue edge, carry clears
.return:
    rts
.named:
    jmp rewind_keyword
.absent:
    sec
    rts

!zone parse_loop_jump
parse_loop_jump:
    ldx loop_pending
    cpx #loop_outside
    beq .outside
    ora #stmt_jump
    jsr add_statement
    lda loop_pending
    sta statement_target,x
    inx
    stx loop_pending
    lda #stmt_assign
    rts
.outside:
    jsr rewind_keyword
    jmp syntax

!zone patch_loop_jumps
patch_loop_jumps:
    tay                          ; condition index
    ldx loop_pending
    beq .done
.next:
    dex
    lda statement_target,x
    pha
    lda statement_kind,x
    and #stmt_continue
    bne .continue
    lda statement_count
    bne .store
.continue:
    lda #stmt_jump
    sta statement_kind,x
    tya
.store:
    sta statement_target,x
    pla
    tax
    bne .next
.done:
    rts

!zone parse_expression
parse_expression:
    jsr peek
    cmp #'-'
    beq .subtract
    cmp #'+'
    beq .add
    lda #0
.next:
    jsr parse_product
    cmp #'-'
    beq .subtract
    cmp #'+'
    bne .done
.add:
    lda #0
    beq .operator
.subtract:
    lda #term_subtract
.operator:
    pha
    jsr bump
    pla
    jmp .next
.done:
    rts

add_statement:
    ldx statement_count
    cpx #max_statements
    bcc +
    jmp compiler_window_limit
+   sta statement_kind,x
    lda term_count
    sta statement_first,x
    inc statement_count
    rts

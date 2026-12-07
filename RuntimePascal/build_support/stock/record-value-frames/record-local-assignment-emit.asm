; Restore a by-value formal's positive index before the existing frame store.
!zone record_value_emit_local_assignment
record_value_emit_local_assignment:
    ldx #type_byte
    and #local_word_tag
    beq +
    inx
+   stx emit_type
!ifdef emit_ordinal_local_expression_entry {
    jsr emit_ordinal_local_expression_entry
} else {
    jsr emit_statement_expression
}
    ldx emit_stmt
    lda #2
    sta argument_stack
    lda statement_target,x
    and #$ff-local_word_tag
    cmp #local_stack_tag|record_argument_target
    bcc .local
    and #$1f
.local:
    jmp emit_frame_store

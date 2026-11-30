!zone classify_result_write
classify_result_write:
    lda statement_kind,x
    bne .done
    lda statement_target,x
    and #$ff-local_word_tag
    cmp verified_leaf
    beq .complete
    lda #stmt_assign
.done:
!ifdef native_string_signature_rows {
    cmp #stmt_result
    beq .complete
}
!ifdef stmt_record_field_write {
    cmp #stmt_record_field_write
    bne .other
    lda statement_target,x
    sec
    sbc verified_leaf
    bcc .uncovered
    cmp statement_mid,x
    bcc .complete
    beq .complete
.uncovered:
    lda #stmt_call
.other:
}
    rts
.complete:
    lda #stmt_saved_result
    rts

!if stmt_assign <> 0 { !error "Record result flow assumes zero is assignment" }

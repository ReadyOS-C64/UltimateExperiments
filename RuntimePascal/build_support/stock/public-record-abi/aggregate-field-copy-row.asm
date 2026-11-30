; Re-evaluating a row suffix can borrow the ordinary Record-copy rows
; through a nested value actual. Preserve both enclosing endpoints.
!zone append_record_field_copy_row
append_record_field_copy_row:
    lda expression_type
    pha
    lda subscript_promotion
    pha
    ldx #record_copy_scratch_last-copy_side
.save:
    lda copy_side,x
    pha
    dex
    bpl .save
    ldx copy_side
    lda copy_index,x
    sta cursor
    lda copy_index_page,x
    sta source_read+2
    lda copy_owner,x
    sta array_reference_id
    jsr enter_expression
    jsr append_aggregate_row_handle
    dec expression_depth
    ldx #0
.restore:
    pla
    sta copy_side,x
    inx
    cpx #record_copy_scratch_last-copy_side+1
    bne .restore
    pla
    sta subscript_promotion
    pla
    sta expression_type
    rts

; Called with X naming the new copy statement. Only hidden result
; operands occupy the eight result selectors.
!zone mark_record_field_write
mark_record_field_write:
    !if local_stack_tag+max_routine_locals > record_result_leaf_tag | pointer_record_parameter_tag+parameter_kind_slots > record_result_leaf_tag | max_vars > record_result_leaf_tag {
        !error "Record copy owners overlap the hidden result slots"
    }
    lda copy_owner
    sta statement_target,x
    and #$f8
    cmp #record_result_leaf_tag
    bne .done
    lda #stmt_record_field_write
    sta statement_kind,x
    lda copy_bound
    lsr
    sta statement_mid,x
.done:
    rts

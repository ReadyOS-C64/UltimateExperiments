!zone match_saved_pointer_value_impl
match_saved_pointer_value_impl:
    cmp #pointer_result_record
    beq .nominal
    jsr private_pointer_pointee
    bcs .done
    jsr match_pointer_type
!ifdef readyos_saved_results {
    jmp prepare_saved_pointer
} else {
    clc
}
.done:
    rts
.nominal:
    ldx active_body
    jsr record_result_identity
    jsr check_record_type_id
!ifdef readyos_saved_results {
    jmp prepare_saved_pointer
} else {
    clc
    rts
}

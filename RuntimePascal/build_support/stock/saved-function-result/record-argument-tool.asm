!zone parse_retained_record_argument
parse_retained_record_argument_impl:
    jsr lookup_public_saved_pointer_type
    bcs .ordinary
    cmp #pointer_result_record
    bne .ordinary
    jsr match_saved_pointer_value
!ifdef readyos_saved_results {
    jmp append_saved_pointer_argument
.ordinary:
    jmp parse_record_argument_named
} else {
    jsr append_saved_pointer_argument
    clc
    rts
.ordinary:
    sec
    rts
}

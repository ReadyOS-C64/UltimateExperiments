; A public result word already carries the owner expected by a borrowed
; formal. The ordinary route still captures an owned, DLL-relative word.
!zone parse_retained_scalar_argument
parse_retained_scalar_argument_impl:
    jsr lookup_public_saved_pointer_type
    bcs .ordinary
    jsr private_pointer_pointee
    bcs .ordinary
    jsr match_pointer_type
    jsr append_saved_pointer_argument
    jmp single_term_argument
.ordinary:
!ifdef standalone_saved_results {
    jsr lookup_public_pointer_result
    bcc .call
    jmp parse_owned_argument_fallback
.call:
    jmp public_pointer_argument
} else {
    jsr lookup_public_pointer_result
    jmp parse_owned_argument_resolved
}

append_saved_pointer_argument_impl:
    jsr mark_saved_result
    lda #local_result_id
    jmp append_variable_term

!if parse_retained_scalar_argument_impl <> parse_retained_scalar_argument | append_saved_pointer_argument_impl <> append_saved_pointer_argument {
    !error "saved scalar argument entries moved"
}

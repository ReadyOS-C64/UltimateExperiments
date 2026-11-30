!zone asm_check_raw_return
asm_check_raw_return:
    lda abi_return_kind
!ifdef native_string_signature_rows {
    !if typed_bounded_string_result <> (typed_record_value_result|2) {
        !error "Record and bounded-string return kinds must differ by bit one"
    }
    and #$fd
}
    cmp #typed_record_value_result
    bne .ordinary
    jmp abi_call_error
.ordinary:
    lda emit_local_count
    rts

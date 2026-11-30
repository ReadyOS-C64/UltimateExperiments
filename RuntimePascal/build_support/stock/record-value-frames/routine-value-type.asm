; Reuse the variable declaration's bound checker and named alias resolver.
; A bounded string returns its storage kind and the capacity in array_span.
; The caller classifies the kind against its ABI and owns signature storage.
!zone read_routine_value_type
read_routine_value_type:
!ifdef native_fixed_array_signatures {
    ldx #key_array-keywords
    jsr match_word
    bcs .string_or_named
    jmp read_fixed_array_type
.string_or_named:
    jmp read_routine_string_or_named
} else {
    ldx #key_string-keywords
    jsr match_word
!if hosted {
    bcs .named
    jmp read_bounded_string_type
.named:
    jmp pointer_named_kind
} else {
    bcs pointer_named_kind
    jmp read_bounded_string_type
}
}

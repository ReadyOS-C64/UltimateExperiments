; Frame string shapes use $20. A pooled value uses the same capacity
; marker with the pool page index in that shape's low nibble.
    cpx #string_pool_page_four_shape
    bne +
    ldx #array_reference|array_element_address
+
    pha
    txa
    eor #(array_reference xor (>string_concat_buffer))
    tax
    pla
    jmp string_value_span

; Enter only after the frame dispatcher checks for a live pool.
!if * <> string_pool_prepare_character { !error "Pool character entry moved" }
    stx wide_array_bound_hi      ; keep the bound marker, including address intent
    lda wide_array_mode
    and #$0f
    ora #array_reference
    tax
    lda wide_array_base
    ldy wide_array_bound
    jsr string_pool_resolve
    bcs +
    jmp string_pool_character
+   jmp string_range_error

; A is a checked, nonzero character index and ptr is its pooled header.
!if * <> string_pool_capture_scalar { !error "Pool scalar capture entry moved" }
    ldx last_error
    bne +
    clc
    adc ptr
    ldx ptr+1
    rts
+   jmp string_range_error

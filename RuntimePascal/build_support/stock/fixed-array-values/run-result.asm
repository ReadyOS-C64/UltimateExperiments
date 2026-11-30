; A/X/Y supply the same inclusive element span and width as an actual.
; Return the zeroed cell's raw CPU address for the caller's checkpoint.
reserve_array_result:
    jsr require_array_value_extent
    bcs +
    jmp array_value_reserve_result
+   rts

; The caller pushes destination shape and bound, then source shape and
; bound. Exactly the same operation implements a producer writing its
; hidden result and a caller committing it. At least one side must be
; pooled. Keep both descriptors on the stack for the generated cleanup.
!zone copy_array_result
copy_array_result:
    jsr require_array_value_extent
    bcs .done
    lda #15+array_value_run_stack_bias
    sta array_value_frame_min
    ldy #5+array_value_run_stack_bias
    jsr resolve_array_value_descriptor
    bcs .done
    lda array_value_source_bound
    sta .source_bound+1
    lda string_right_address
    sta .source_low+1
    lda string_right_address+1
    sta .source_page+1
    lda string_right_upper_page
    sta .source_upper+1
    ldy #9+array_value_run_stack_bias
    jsr resolve_array_value_descriptor
    bcs .done
    lda array_value_source_bound
.source_bound:
    ldy #0
    cmp #array_value_bound_tag
    bcs .pool_destination
    cpy #array_value_bound_tag
    bcc .bad
    cmp #frame_array_bound
    beq .consider_swap
    bne .normal
.pool_destination:
    cpy #frame_array_bound
    bne .normal
.consider_swap:
    lda array_value_width
    beq .normal
    lda string_right_address
    sta .swap_low+1
    lda string_right_address+1
    sta .swap_page+1
    jsr .copy
    bcs .done
.swap_low:
    lda #0
    sta string_right_address
.swap_page:
    lda #0
    sta string_right_address+1
    lda array_value_extent_low
    ldx array_value_extent_high
    jmp swap_linear_array_value_words
.normal:
    jmp .copy
.bad:
    jmp array_value_range
.done:
    rts
.copy:
    lda string_right_address
    sta string_left_address
    lda string_right_address+1
    sta string_left_address+1
    lda string_right_upper_page
    sta string_left_upper_page
.source_low:
    lda #0
    sta string_right_address
.source_page:
    lda #0
    sta string_right_address+1
.source_upper:
    lda #0
    sta string_right_upper_page
    lda array_value_extent_low
    ldx array_value_extent_high
    jmp array_value_copy

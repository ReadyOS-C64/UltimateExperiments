; Only one atomic mixed field can be open. The enclosing nominal
; Record and Record-array positions are held by their own readers.
!zone prepare_mixed_initializer
prepare_mixed_initializer:
    jsr aggregate_record_field_width
    bcs .done
    adc array_initializer_cursor
    sta aggregate_initializer_endpoint
    lda array_initializer_cursor+1
    adc #0
    sta aggregate_initializer_endpoint+1
    ldx #3
-   lda array_lower,x
    sta aggregate_initializer_bounds,x
    dex
    bpl -
    lda declared_type
    sta aggregate_initializer_type
    jsr apply_mixed_field_dimensions
    sta declared_type
.done:
    rts

finish_mixed_initializer:
    ldx #3
-   lda aggregate_initializer_bounds,x
    sta array_lower,x
    dex
    bpl -
    lda aggregate_initializer_type
    sta declared_type
    lda aggregate_initializer_endpoint
    sta array_initializer_cursor
    lda aggregate_initializer_endpoint+1
    sta array_initializer_cursor+1
    clc
    rts

aggregate_initializer_bounds:   !fill 4,0
aggregate_initializer_type:     !byte 0
aggregate_initializer_endpoint: !word 0

; The scanner needs its signed origin, rather than the schema's lower bound.
; Keep the packed offset and return the original owner in X.
!zone select_mixed_record_field
select_mixed_record_field:
    tay
    ldx array_reference_id
    jsr validate_arena_record_owner
    bcs .unsupported
    tya
    jsr load_record_aggregate_shape
    lda #0
    sec
    sbc rs_aggregate_lower
    sta array_lower
    lda #0
    sbc rs_aggregate_lower+1
    sta array_lower+1
    ldx array_reference_id
apply_mixed_field_dimensions:
    lda rs_aggregate_span
    sta array_span
    lda #0
    sta array_span+1
    lda rs_aggregate_kind
    sta record_selected_aggregate
    cmp #aggregate_word_array_field
    lda #type_byte
    adc #0                       ; 1 or 2, with carry clear
.unsupported:
    rts

; Mark only the selected string field. Its Record owner is not a string.
!zone mark_owned_record_field_mode
mark_owned_record_field_mode:
    lda record_selected_aggregate
    cmp #aggregate_string_field
    beq .string
    rts
.string:
    jmp mark_string_index_shape

!ifdef ordinal_step_parse_bridge {
    !if * > ordinal_step_parse_bridge {
        !error "Aggregate initializer overlaps the ordinal expression trampoline"
    }
}
!fill record_frame_bound_entry-*,0
    ldx record_selected_aggregate
    cpx #aggregate_string_field
    bne +
    ora #frame_record_index_string
+   sta value+1
    sty value
    jsr array_literal_argument
    jmp selected_record_index_origin

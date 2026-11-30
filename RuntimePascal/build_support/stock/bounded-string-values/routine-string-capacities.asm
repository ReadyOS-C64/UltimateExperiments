; The caller runs this only during Parse. A zero entry denotes an ordinary
; type. Formal indices are source positions, independent of stack slots.
!if max_args <> 3 { !error "bounded string headers require three formal slots" }
header_string_capacity = parameter_kind_scratch+2
header_string_result = header_string_capacity+max_args
!if header_string_result >= declaration_names_count {
    !error "bounded string capacities overlap the routine's name count"
}

!zone routine_string_capacities
clear_routine_string_capacities:
    ldx #max_args
    lda #0
-   sta header_string_capacity,x
    dex
    bpl -
    rts

; A is a normalized raw type from read_routine_value_type. These two paths
; preserve it for the eventual ABI classifier. A string[N] alias follows
; the same path as an inline bounded string.
capture_routine_string_parameters:
    cmp #(var_array|var_string|type_byte)
    bne .ordinary
    ldx parameter_grouped
    lda array_span
-   sta header_string_capacity,x
    inx
    cpx declaration_names_count
    bcc -
    lda #(var_array|var_string|type_byte)
.ordinary:
    rts

!zone capture_routine_string_result
capture_routine_string_result:
    cmp #(var_array|var_string|type_byte)
    bne .ordinary
    ldx array_span
    stx header_string_result
.ordinary:
    rts

; A stored row can follow an interface across implementation headers.
; The caller owns the row and gives its CPU address in ptr.
!ifndef native_string_header_stock {
copy_routine_string_capacities:
    ldy #max_args
-   lda header_string_capacity,y
    sta (ptr),y
    dey
    bpl -
    rts

; Z set only when all logical formals and the result have equal capacities.
compare_routine_string_capacities:
    ldy #max_args
-   lda header_string_capacity,y
    cmp (ptr),y
    bne .different
    dey
    bpl -
    lda #0
.different:
    rts
}

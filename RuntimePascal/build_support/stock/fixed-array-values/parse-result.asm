; The active routine's result lane was selected by the managed result
; statement dispatcher. Place the caller's hidden words before the
; source words so the same Run copy can serve both directions.
!ifdef native_fixed_array_compiler {
!zone dispatch_fixed_array_result_write
dispatch_fixed_array_result_write:
    ldx active_body
    lda #max_args
    jsr fixed_array_actual_lane
    ldy #1
    jsr fixed_array_expected_byte
    beq .string
    jsr parse_fixed_array_result_write
    clc
    rts
.string:
    jmp copy_bounded_string_result
}
parse_fixed_array_result_write:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    lda #0
    ; Bit seven selects frame locals in the shared parameter emitter.
    ldx #(bounded_result_destination & $7f)
    jsr reference_parameter_argument
    lda #0
    ldx #(bounded_result_destination & $7f)+1
    jsr reference_parameter_argument
    jsr parse_fixed_array_descriptor
    lda #term_fixed_array_result_copy
    jmp seal_fixed_array_span

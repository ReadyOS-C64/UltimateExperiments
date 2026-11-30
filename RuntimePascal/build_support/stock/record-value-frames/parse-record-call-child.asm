; Give the typed call its own source location and original import key.
!ifndef record_result_call_child { record_result_call_child = * }
!if * <> record_result_call_child { !error "Record call child moved" }
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
!ifndef record_result_call_row { record_result_call_row = * }
!if * <> record_result_call_row { !error "Record call row moved" }
    ldx #0
    jsr parse_record_call_by_row
    ldx #0
    jmp save_term

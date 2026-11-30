; Give a field its own one-element descriptor, including a word that
; straddles the two arena pages.
record_field_shape:
    jsr prepare_wide_array_mode
    ldx array_reference_id
    lda array_base_by_var,x
    clc
    adc record_offset
    sta value
    bcc +
    inc value+1
+   jsr array_literal_argument
    jsr record_zero_argument
record_zero_argument:
    lda #0
    sta value
    sta value+1
    jmp array_literal_argument


record_read_operand:
    jsr require_operand_type
    ldx array_reference_id
    ora #$80|record_access_signature|2*4
    jmp array_call

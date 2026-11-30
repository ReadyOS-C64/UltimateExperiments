; Compile a private array to a slice of the owning DLL's aggregate page.
; Bounds use the word constant evaluator. The stored origin is negated
; so a read or write can normalize the subscript with a word addition.
array_base_by_var = statement_count+1
array_span_by_var = array_base_by_var+max_vars
array_origin_lo = array_span_by_var+max_vars
array_origin_hi = array_origin_lo+max_vars
array_init_present = array_origin_hi+max_vars

!zone declare_array
declare_named_aggregate:
    tay
    lda public_variable
    ora variable_storage
    bne .bad_storage
    tya
    and #signature_type_mask|var_string|var_pointer
    sta declared_type
    jmp allocate_aggregate
.bad_storage:
    jmp syntax

read_fixed_array_type:
    +punctuation '['
    jsr word_bound
    jsr peek
    cmp #']'
    beq .count_bound
    lda value
    sta array_lower
    lda value+1
    sta array_lower+1
    +punctuation '.'
    ; The range delimiter must be two adjacent dots.
    jsr read_char
    cmp #'.'
    beq +
    jmp syntax
+   jsr bump
    jsr word_bound
    lda value
    sec
    sbc array_lower
    sta array_span
    lda value+1
    sbc array_lower+1
    bcs .span_high
.invalid_range:
    jmp limit
.count_bound:
    lda value
    sec
    sbc #1
    sta array_span
    lda value+1
    sbc #0
    ldx #0
    stx array_lower
    stx array_lower+1
.span_high:
    cmp #2
    bcs .invalid_range
    sta array_span+1
    +punctuation ']'
    +kw key_of
    jsr read_array_item
    cmp #type_word
    bne +
    ldx array_span+1
    bne .invalid_range
+   sta declared_type
    lda #0
    sec
    sbc array_lower
    sta array_lower
    lda #0
    sbc array_lower+1
    sta array_lower+1
    lda declared_type
    ora #var_array
    rts

read_bounded_string_type:
    +punctuation '['
    jsr word_bound
    lda value+1
    bne .limit
    lda value
    beq .limit
    sta array_span
    lda #0
    sta array_span+1
    sta array_lower
    sta array_lower+1
    +punctuation ']'
    lda #(var_array|var_string|type_byte)
    rts
.limit:
    jmp limit

!source "src/arrayinit.asm"

!zone array_store_term
array_store_term:
    lda current_term
    pha
    jsr reserve_term
    jsr record_term_source
    jsr lookup_parameter
    bcs +
    jsr array_parameter_type
    bcs .bad
    pha
    txa
    ora #$80
    tax
    pla
    bne .store
+
    jsr lookup_variable
    bcs .bad
    lda var_kinds,x
    cmp #var_record_array|type_byte
    beq .strided
    and #var_array|var_pointer
    cmp #var_array
    bne .bad
    lda var_kinds,x
    and #signature_type_mask
.store:
array_store_resolved:
    ora #3*4
    jsr array_call
    bne .save                   ; array_call returns term_external
.strided:
    lda #$80
    jsr record_array_access
.save:
    ldx #0
    jmp save_term
.bad:
invalid_array_operand:
    jmp syntax

; Lower a subscript to the normal DLL import machinery. The packed shape,
; zero-based index, and optional value are ordinary expression arguments.
; Keep the key and origin on the stack across nested subscripts and calls.
record_access_signature = $40
!zone array_call
array_call:
    cpx #$80
    bcs .wide
    ldy array_base_hi,x
    bpl .signature
.wide:
    ora #$80                     ; extended descriptor on the parser stack
.signature:
    sta actual_signature
    stx array_reference_id
    and #array_address_signature
    beq .lookup_gate
    lda #17                      ; an element address returns a word via ReadXW
    bne .key
.lookup_gate:
    lda actual_signature
    and #signature_type_mask+4
    clc
    adc #11                      ; ReadB/ReadW => 12/13
    cmp #16
    bcc +
    sbc #2                       ; WriteB/WriteW => 14/15
+   bit actual_signature
    bpl +
    clc
    adc #4
+ 
.key:
    asl
    asl
    asl
    tay
    jsr reserve_array_key
    tax
    tya
    pha
    txa
    pha
    lda expression_type
    pha
    lda subscript_promotion
    pha
    lda actual_signature
    pha
    jsr enter_expression
    ldx array_reference_id
    bmi .parameter_shape
    bit actual_signature
    bvs .record_shape
    lda array_base_by_var,x
    sta value
    lda actual_signature
    bmi .wide_shape
    lda array_span_by_var,x
    sta value+1
    jmp .append_shape
.wide_shape:
    jsr prepare_wide_array_mode
    jsr array_literal_argument
    ldx array_reference_id
    lda array_span_by_var,x
    sta value
    lda array_span_hi,x
    sta value+1
.append_shape:
    jsr array_literal_argument
    jmp .subscript
.record_shape:
    jsr record_field_shape
    jmp .index_complete
.parameter_shape:
    jsr array_parameter_shape
.subscript:
    jsr parse_array_subscript
.index_complete:
    lda #0
    sta subscript_promotion
    pla
    pha
    and #$7f-array_address_signature-record_access_signature
    cmp #3*4
    bcc .read_done
    and #signature_type_mask
    jsr parse_array_value
    jmp .finish
.read_done:
    pla
    pha
    bpl .finish
    jsr record_zero_argument
.finish:
    pla
    bpl +
    and #array_address_signature|signature_type_mask
    cmp #array_address_signature
    bcc .wide_signature
    lda #type_word
.wide_signature:
    ora #4*4
+
    sta actual_signature
    lsr
    lsr
    ldx current_term
    jsr set_term_arity
    pla
    sta subscript_promotion
    pla
    sta expression_type
    dec expression_depth
    jmp finish_reserved_call

!zone parse_array_subscript
parse_array_subscript:
    ldx array_reference_id
    lda #0
    tay
    cpx #$80
    bcs .origin                 ; borrowed arrays are zero-based
    lda array_origin_hi,x
    ldy array_origin_lo,x
.origin:
    pha
    tya
    pha
    lda #1
    sta subscript_promotion
    lda #type_word
    sta expression_type
    +punctuation '['
    lda term_count
    pha
    jsr parse_expression
    +punctuation ']'
    pla
    tay
    pla
    sta value
    pla
    sta value+1
    ora value
    beq .index_end
    tya
    pha
    jsr array_literal
    pla
    tay
.index_end:
    lda term_count
    sta argument_end,y
    rts

; Typed array and pointer writes pass a byte expression in a word slot.
parse_array_value:
    sta expression_type
    +punctuation ':'
    +punctuation '='
    lda term_count
    pha
    jsr parse_expression
    pla
    tay
finish_array_argument:
    lda term_count
    sta argument_end,y
    ldx expression_type
    dex                          ; type_byte = 1
    bne +
    lda term_flags,y
    ora #argument_byte
    sta term_flags,y
+   rts

; Set the name aside before recursive argument parsing replaces it.
qualified_call:
    lda #0
qualified_typed_call:
    sta qualified_expected
    jsr reserve_call_key
    tax
    tya
    pha
    txa
    pha
    lda qualified_expected
    jsr call_arguments
finish_reserved_call:
    pla
    sta value
    pla
    sta value+1
seal_reserved_call:
    lda value
    sta call_key_type+1
    lda value+1
    sta call_key_type+2
store_call_signature:
    ldx #call_key_size-1
    lda actual_signature
call_key_type:
    sta call_names,x
    lda #term_external
    rts
qualified_expected: !byte 0

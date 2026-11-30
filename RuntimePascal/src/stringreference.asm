lookup_assignment_variable:
    jsr lookup_parameter
    bcs .variable
    jsr lookup_string_parameter
    bcs .invalid_parameter
    rts
.variable:
    jmp lookup_variable
.invalid_parameter:
    jmp syntax_at_name

; The ordinary index modes bypass this dispatch in the wide gate.
!zone dispatch_wide_operation
dispatch_wide_operation:
    cpx #array_pointer_capture
    bne +
    jmp capture_pointer_owner
+
    txa
    and #$7e-array_pointer_borrowed
    cmp #array_pointer_read
    bne +
    jmp access_near_pointer
+ 
    txa
    and #array_string_reference_copy
    cmp #array_string_reference_copy
    beq .operate
    txa
    and #$f0
    cmp #array_string_reference_compare|array_reference
    beq .operate
    txa
    and #$3e
    cmp #array_string_copy_mode
    beq .write
    cmp #array_string_compare_mode
    bcc .reference
    bne .write
    bit wide_array_mode
    bmi .range
    bpl .operate
.write:
    bit wide_array_mode
    bpl .range
.operate:
    jmp operate_string_pair
.reference:
    bit wide_array_mode
    bpl +
    ldy last_error
    bne .range
+   jsr array_reference_mode
    bcs .done
    jmp read_wide_index
.range:
    jmp string_range_error
.done:
    rts

!zone check_string_capacity
check_string_capacity:
    ; The address resolver checks that this marker agrees with the shape.
    stx .marker
    cpx #0
    beq .valid
    cpx #string_reference_bound
    bne .invalid
.valid:
    clc
    rts
.invalid:
    sec
    rts
.marker: !byte 0
string_pair_bound_marker = .marker

; Borrowed destinations use the copy shape with an optional append phase
; in the capacity word. Normalize the phase before resolving the shape.
!zone prepare_string_destination
prepare_string_destination:
    ldy wide_array_mode
    sty string_pair_operation
    cpx #string_reference_bound+1
    bcc check_string_capacity
    cpy #array_string_reference_copy|array_reference
    bcc .invalid
    cpx #array_string_concat_first
    beq .append
    cpx #array_string_concat_next
    beq .append
    cpx #array_string_concat_last
    bne .invalid
.append:
    stx string_pair_operation
    ldx #string_reference_bound
    bne check_string_capacity
.invalid:
    sec
    rts
string_pair_operation: !byte 0

; A and Y are the logical base and capacity. X is the base page
; or the captured shape. Resolve each owner independently.
!zone resolve_string_address
resolve_string_address:
    sty .capacity
    pha
    cpx #2
    bcc .owned
    lda string_pair_bound_marker
    beq .bad
    txa
    and #$f0
    cmp #array_reference
    bne .bad
    txa
    and #$0e
    lsr
    bpl .owner
.owned:
    lda string_pair_bound_marker
    bne .bad
    lda wide_array_slot
.owner:
    sta .slot
    txa
    and #1
    tax
    pla
    pha
    clc
    adc .capacity
    bcc .page
    cpx #1
    bcs .bad
.page:
    lda #>array_data_ram
    cpx #0
    beq +
    lda #>array_upper_ram
+   ora .slot
    tax
    pla
    clc
    rts
.bad:
    pla
    sec
    rts
.capacity: !byte 0
.slot: !byte 0

; Resolve the owner from the shape first. The capacity marker then
; selects one-based indexing, or a header read when bit 6 is set.
!zone classify_wide_bound
classify_wide_bound:
    cpx #string_reference_bound
    bne .store
    tay
    lda wide_array_mode
    and #(array_reference|array_capture)
    cmp #array_reference
    bne .restore
    lda wide_array_mode
    and #$81
    bit wide_array_mode
    bvc .character
    bmi .restore
    bpl .header
.character:
    ora #array_string_mode
.header:
    sta wide_array_mode
    ldx #0
.restore:
    tya
.store:
    stx wide_array_bound_hi
    rts

; The character source uses the same copy path as a one-byte string.
!zone prepare_string_source
prepare_string_source:
    ldy #0
    sty string_character_operation
    cpx #string_character_bound
    beq .character
    jsr check_string_capacity
    bcs .done
    sta string_right_capacity
    ldy #12                      ; include the prepare_string_source return
    jsr read_word_arg
    ldy string_right_capacity
    jmp resolve_string_address
.character:
    bit wide_array_mode
    bpl .invalid
    ldy last_error
    bne .invalid
    cmp #array_string_copy
    beq .mode
    cmp #array_string_concat_first
    bcc .invalid
    cmp #array_string_concat_last+1
    bcs .invalid
    lsr
    bcs .invalid
    asl
.mode:
    sta string_character_operation
    ldy #12
    jsr read_word_arg
    cpx #0
    bne .invalid
    sta string_character_buffer+1
    lda #1
    sta string_character_buffer
    sta string_right_capacity
    lda #<string_character_buffer
    ldx #>string_character_buffer
    clc
.done:
    rts
.invalid:
    sec
    rts
string_character_operation: !byte 0

use_call_signature:
    jsr use_reference_signature
    jmp use_boolean_signature

use_reference_signature:
    pha
    and #signature_array_mask
    cmp #signature_pointer
    beq .pointer
    cmp #signature_pointer|signature_pointer_word
    beq .pointer
    cmp #(signature_array|signature_string)
    beq .string
    and #signature_array
    beq +
    lda #object_array_abi
    bne .version
.string:
    lda #object_string_reference
    bne .version
.pointer:
    lda #object_pointer_argument
.version:
    jsr require_control_version
+   pla
    rts

parameter_operand:
    jsr pointer_parameter_type
    bcs +
    jmp pointer_parameter_operand
+
    jsr array_parameter_type
    bcs .scalar
    jsr require_operand_type
    pha
    txa
    ora #$80
    tax
    pla
    ora #2*4
    jmp array_call
.scalar:
    lda #type_word
    jsr require_operand_type
    stx value
    lda #0
    sta value+1
    lda #term_parameter
    rts

reference_parameter_type:
    jsr pointer_parameter_type
    bcc +
    jmp array_parameter_type
+   rts

!zone pointer_call_arguments
pointer_call_arguments:
    tax
    jsr enter_expression
    lda expression_type
    pha
    txa
    pha
    lda #type_word
    sta expression_type
    +punctuation '('
    pla
    pha
    and #signature_arity_mask
    lsr
    lsr
    tax
    dex
    beq .pointer
.scalar:
    txa
    pha
    jsr argument_expression
    +punctuation ','
    pla
    tax
    dex
    bne .scalar
.pointer:
    pla
    pha
    jsr signature_pointee
    sta expression_type
    jsr pointer_call_argument
    jmp finish_typed_arguments

check_owned_comparison:
    lda pointer_comparison
    cmp #$82
    beq .invalid
    cmp #$80
    bne .done
    inc pointer_comparison
.done:
    rts
.invalid:
    jmp pointer_syntax

; Bind a shape to the importing slot for the duration of a call.
!zone array_reference_mode
array_reference_mode:
    cmp #array_capture
    beq .capture
    and #array_reference|array_capture
    cmp #array_reference
    bne .invalid
    lda wide_array_mode
    and #$0e
    lsr
    sta wide_array_slot
    clc
    rts
.capture:
    lda wide_array_mode
    bmi .invalid
    and #$41
    ora #array_reference
    sta wide_array_mode
    lda wide_array_slot
    asl
    ora wide_array_mode
    tax
    lda wide_array_base
    sec
    rts
.invalid:
    lda #err_array_range
    sec
    jmp runtime_value_error

!zone check_array_publish_impl
check_array_publish_impl:
    lda magic+2
    cmp #object_array_initial
    bcc .done
    cmp #object_array_slice
    bcc .narrow
    cmp #object_array_abi
    bcc .wide
    jsr decode_array_image
    bcs .bad
    lda array_image_length
    ora array_image_length+1
    beq .valid
    clc
    lda array_image_start
    adc array_image_length
    tay
    lda array_image_start+1
    adc array_image_length+1
    beq .narrow
    cmp #1
    bne .wide
    cpy #0
    beq .narrow
.wide:
    lda pending_heap_providers
    bmi .valid
    bpl .bad
.narrow:
    lda pending_providers
    and #provider_array
    beq .bad
.valid:
    clc
.done:
    rts
.bad:
    sec
    rts

; The parser attaches a write mask only to the shape word of a reference.
!zone emit_reference_parameter
emit_reference_parameter:
    lda expression_stack
    sta argument_stack
    lda term_low,x
    jsr load_parameter
    lda term_high,x
    beq .advance
    jsr emit_reference_mask
.advance:
    jmp advance_term

; Add a mode to X while preserving the base in A.
emit_reference_mask:
    pha
    lda #$48                     ; PHA / TXA / ORA #mask / TAX / PLA
    jsr put
    lda #$8a
    jsr put
    lda #$09
    jsr put
    pla
    jsr put
    jmp finish_high

; Preserve legacy objects when no live interface uses an array.
!zone select_array_object
select_array_object:
    lda #0
    sta .version
    lda array_init_present
    beq .bodies
    jsr select_array_initial
    bcc .bodies
    sta .version
.bodies:
    ldx body_count
    dex
.body:
    lda body_marks,x
    beq .next_body
    lda body_types,x
    and #signature_array
    bne .typed
.next_body:
    dex
    bpl .body
    ldx m_imports
    beq .legacy
    ldy #16
.import:
    lda emitter_imports,y
    and #signature_array
    bne .typed
    tya
    clc
    adc #17
    tay
    dex
    bne .import
.legacy:
    lda .version
    rts
.typed:
    lda .version
normalize_array_object:
    cmp #object_array_slice
    bcs .ready
    tax
    lda #0
    sta array_init_offset
    cpx #0
    bne .prefix
    sta array_init_length
    sta array_image_length
    sta array_image_length+1
    ldx has_initializer
    bne .prefix
    jsr clear_initial_work
.prefix:
    lda array_image_length+1
    asl
    sta array_init_high
.ready:
    lda #object_array_abi
    rts
.version: !byte 0

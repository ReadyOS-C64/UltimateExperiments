!zone check_call_signature
check_call_signature:
    cmp actual_signature
    beq .matched
    tay
    and #signature_type_mask
    cmp #type_byte
    bne .bad
    lda subscript_promotion
    beq .bad
    tya
    clc
    adc #type_word-type_byte
    cmp actual_signature
    bne .bad
    sty actual_signature
    jsr mark_widened_operand
    sec                          ; the external key needs its natural signature
    rts
.matched:
    clc
    rts
.bad:
    ; Nested arguments may have changed the scanner position.
    ldx current_term
    lda term_source_lo,x
    sta cursor
    jsr term_page_of_x
    ora #>source
    sta source_read+2
    jmp syntax

; A qualified call can still name an unavailable DLL in dead code.
; Resolve a published byte signature when a subscript can promote it.
!zone qualified_subscript_call
qualified_subscript_call:
    jsr qualified_signature
    bcs .default
    tay
    and #(signature_array|signature_pointer|boolean_type_flag)
    bne .typed
    lda subscript_promotion
    beq .default
    tya
    and #signature_type_mask
    cmp #type_byte
    bne .default
.typed:
    tya
    jmp typed_call_operand
.default:
    jmp qualified_call


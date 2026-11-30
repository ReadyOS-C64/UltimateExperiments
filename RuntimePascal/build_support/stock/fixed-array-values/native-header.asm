; Y carries the raw type reader kind. Classify fixed arrays separately
; while retaining the normal two-word byte/word formal kinds in Parse.
!zone capture_managed_formals
capture_managed_formals:
    tya
    beq .reset
    cmp #var_array|var_string|type_byte
    beq .string
    ldx parameter_grouped
    jsr save_managed_array_lane
    bcs .done                  ; return the unclassified kind on rejection
    pha
    lda declaration_names_count
    asl
    asl
    sta .end+1
    lda parameter_grouped
    asl
    asl
    adc #4                     ; the second ASL left carry clear
    tax
    bne .check
.copy:
    lda header_fixed_array_shapes-4,x
    sta header_fixed_array_shapes,x
    inx
.check:
.end:
    cpx #0
    bcc .copy
    inc header_typed
    pla
    and #signature_type_mask
    clc
    adc #typed_argument_byte_array-type_byte+$80 ; separate ABI kinds from raw pointer types
.done:
    rts
.string:
    inc header_typed
    ldx parameter_grouped
    lda array_span
-   sta header_string_capacity,x
    inx
    cpx declaration_names_count
    bcc -
    lda #typed_argument_string|$80
    rts
.reset:
    ldx #15
-   sta header_fixed_array_shapes,x
    dex
    bpl -
    ldx #max_args
-   sta header_string_capacity,x
    dex
    bpl -
    rts

!zone capture_managed_result
capture_managed_result:
    tya
    cmp #var_array|var_string|type_byte
    beq .string
    ldx #max_args
    jsr save_managed_array_lane
    bcs .done
    bcc .typed
.string:
    lda array_span
    sta header_string_capacity+max_args
.typed:
    inc header_typed
    lda #typed_bounded_string_result
.done:
    rts

; X is the destination logical lane. The bounds reader has left the
; unsigned span and negated lower bound. Preserve the compiler pointer
; and return the original kind with the capture's carry status.
!zone save_managed_array_lane
save_managed_array_lane:
    sta .kind+1
    lda ptr
    pha
    lda ptr+1
    pha
    txa
    asl
    asl
    ora #<header_fixed_array_shapes
    sta ptr
    lda #>header_fixed_array_shapes
    sta ptr+1
.kind:
    lda #0
    jsr capture_fixed_array_shape
    pla
    sta ptr+1
    pla
    sta ptr
    lda .kind+1
    rts

!if (<header_fixed_array_shapes & 15) <> 0 { !error "Array header lanes must be 16-byte aligned" }
fixed_array_capture_shape_only = 1
!source "fixed-array-capture-shape.asm"

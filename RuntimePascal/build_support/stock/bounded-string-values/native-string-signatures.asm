; These rows are writable RAM under the KERNAL. The low wrapper switches
; the mapping for the duration of this leaf operation.
* = bounded_signature_ram

!zone save_string_signature
save_string_signature:
    !if * <> banked_save_bounded_signature { !error "bounded signature save moved" }
    lda ident
    bmi .saved
    stx .restore_x+1
    sty .restore_y+1
    txa
    asl
    asl
    ora #max_args
    tay
    ldx #max_args
-   lda header_string_capacity,x
    sta bounded_signature_rows,y
    dey
    dex
    bpl -
    jsr request_bounded_publisher
.restore_x:
!ifdef native_fixed_array_signatures {
    saved_managed_signature_owner = *+1
}
    ldx #0
.restore_y:
    ldy #0
    lda ident
.saved:
    rts

!zone compare_string_signature
check_string_signature:
    !if * <> banked_check_bounded_signature { !error "bounded signature compare moved" }
    lda lookup_index
    asl
    asl
    ora #max_args
    tay
    ldx #max_args
-   lda header_string_capacity,x
    cmp bounded_signature_rows,y
    bne bounded_signature_mismatch
    dey
    dex
    bpl -
!ifdef native_fixed_array_signatures {
    jmp compare_fixed_array_signature
} else {
    lda #0
    rts
}
bounded_signature_mismatch:
    lda #1
    rts

capture_string_formals:
    !if * <> banked_capture_bounded_formals { !error "bounded formal capture moved" }
!ifdef native_fixed_array_signatures {
    jmp capture_managed_formals
!ifdef native_fixed_array_actuals {
    !if * <> banked_fixed_array_origin { !error "Fixed-array origin entry moved" }
    jmp fixed_array_origin_entry
}
    !fill banked_capture_bounded_result-*,0
} else {
    inc header_typed
    ldx parameter_grouped
    lda array_span
-   sta header_string_capacity,x
    inx
    cpx declaration_names_count
    bcc -
    lda #(var_array|var_string|type_byte)
    rts
}

capture_string_result:
    !if * <> banked_capture_bounded_result { !error "bounded result capture moved" }
!ifdef native_fixed_array_signatures {
    jmp capture_managed_result
} else {
    inc header_typed
    lda array_span
    sta header_string_capacity+max_args
    lda #typed_bounded_string_result
    rts
}
    !fill banked_read_bounded_signature-*,0

; X identifies a routine or alias. Y identifies one formal or the result.
; The selected byte is returned in A. X is preserved, Y is scratch.
read_string_signature:
    !if * <> banked_read_bounded_signature { !error "bounded signature read moved" }
    sty .position+1
    txa
    asl
    asl
.position:
    ora #0
    tay
    lda bounded_signature_rows,y
    rts

; X is the stored owner and Y is the remaining descriptor byte after
; the formal has been consumed. Physical argument words are independent.
!zone read_string_actual_capacity
read_string_actual_capacity:
    !if * <> banked_read_string_actual_capacity { !error "bounded actual capacity read moved" }
    lda header_low,x
    and #$f0
    beq .select
    lda header_high,x
    and #$0f
    beq .pair
    lda #2
    bne .remaining
.pair:
    lda #1
.remaining:
    cpy #$10
    bcc .last
    sbc #1
.last:
    cpy #0
    beq .select
    sbc #1
.select:
    bmi .absent
    tay
    jmp read_string_signature
.absent:
    lda #0
    rts

    !if * <> banked_install_bounded_veneer { !error "bounded actual veneer installer moved" }
    jmp copy_bounded_actual_veneer
!if hosted {
    !if * <> banked_needs_bounded_schema { !error "bounded schema selection moved" }
    jmp needs_bounded_schema
}
    !fill banked_set_bounded_call_arity-*,0
    jmp set_bounded_call_arity
    !if * <> banked_save_bounded_import { !error "Bounded import save entry moved" }
    jmp save_bounded_import
    !if * <> banked_count_extended_import { !error "Extended import count entry moved" }
    nop
    nop

    !if >save_string_signature <> >(*-1) { !error "bounded signature entries cross a banking page" }

* = bounded_string_parse_ram
    jmp count_extended_import
!source "native-bounded-actual.asm"
!if * > bounded_string_parse_ram+$100 { !error "bounded string Parse crosses its banked page" }

* = bounded_string_emit_ram
request_bounded_publisher:
!ifdef native_fixed_array_signatures {
    ldx saved_managed_signature_owner
    jsr save_fixed_array_signature
    bne .request
}
    lda header_string_capacity
    ora header_string_capacity+1
    ora header_string_capacity+2
    ora header_string_capacity+max_args
    beq .done
.request:
    inc bounded_signature_pending
.done:
    rts
!source "native-bounded-emit.asm"
!if * > bounded_string_emit_ram+$200 { !error "bounded string Emit crosses its banked pages" }

* = bounded_result_parse_ram
!source "native-bounded-result.asm"
!if * > copy_bounded_emit_veneer { !error "Bounded result parser crosses the Emit checkout" }

* = copy_bounded_emit_veneer
    ; The standalone installer retains the caller's CPU port in Y.
    ldx #bounded_emit_veneer_bytes-1
-   lda bounded_emit_veneer_stock,x
    sta bounded_emit_veneer,x
    dex
    bpl -
    rts
bounded_emit_veneer_stock:
!zone bounded_emit_port
    +bounded_port_veneer bounded_emit_veneer,0
!if *-bounded_emit_veneer_stock <> emit_bounded_entry-bounded_emit_veneer {
    !error "Bounded call dispatch moved"
}
!pseudopc emit_bounded_entry {
    lda term_kind,x
    cmp #term_bounded_external    ; also covers the dedicated bounded terms
    bcs .bounded
    cmp #term_local
    bne .ordinary
    lda term_flags,x
    and #term_has_bounded_actual
    beq .ordinary
.bounded:
    jmp bounded_emit_veneer
.ordinary:
    jsr emit_arguments
    jmp emit_call_target
}
bounded_emit_veneer_bytes = *-bounded_emit_veneer_stock
!if bounded_emit_veneer+bounded_emit_veneer_bytes > state_bodies {
    !error "The Pascal Emit veneer crosses the body flags"
}
!if * > bounded_result_parse_ram+$200 { !error "bounded result Parse crosses its banked pages" }

* = bounded_assignment_ram
!source "native-bounded-assignment.asm"
!source "native-bounded-sequence.asm"

; The typed argument loop has counted all explicit words. Keep the
; external arity and tag its checkpoint without using a string flag.
!zone set_bounded_call_arity
set_bounded_call_arity:
    lda compile_arg_words-1,y
    and #record_argument_ordinal-1
    ldx current_term
    tay
    lda term_flags,x
    and #term_has_bounded_actual
    beq .ordinary
    tya
    ora #term_bounded_external
    bne .tag
.ordinary:
    tya
    cmp #term_arity_mask+1
    bcc .arity
    ora #$80
.tag:
    sta term_kind,x
.arity:
    jmp set_term_arity

!zone count_extended_import
count_extended_import:
    lda qualified_import_wire
    jsr .present
    bcs .found
    lda qualified_import_wire+1
    jsr .present
.found:
    lda #0
    rol
    rts
.present:
    pha
    and #15
    cmp #record_pointer_nibble
    bcs +
    pla
    lsr
    lsr
    lsr
    lsr
    cmp #pointer_result_word
    beq .scalar
    cmp #record_pointer_nibble
    rts
+   pla
    rts
.scalar:
    clc
    rts

; The compiler's body rows use a two-word string reference kind. The
; capacity row keeps the value semantics and restores the wire nibble.
!zone save_bounded_import
save_bounded_import:
    stx .alias+1
    txa
    clc
    adc #max_bodies
    tax
    jsr save_string_signature
!ifdef native_fixed_array_actuals {
    jsr fixed_array_import_entry
} else {
    lda qualified_import_wire
    ldy header_string_capacity
    beq +
    and #$f8
+   ldy header_string_capacity+1
    beq +
    and #$8f
+   sta qualified_import_wire
    ldy header_string_capacity+2
    beq .restore
    lda qualified_import_wire+1
    and #$f8
    sta qualified_import_wire+1
.restore:
}
.alias:
    ldx #0
    rts

!source "native-bounded-consumer.asm"

!ifdef native_fixed_array_signatures {
    !source "fixed-array-row-address.asm"
    !source "fixed-array-row-access.asm"
    !source "fixed-array-native-header.asm"
}
end_bounded_signature_worker:
!if * > bounded_publisher_ram { !error "Pascal bounded compiler crosses its publisher" }

; The signed Record Parse checkout borrows Run's string comparator slot.
* = string_compare_ram

!ifndef native_string_signature_rows {
!if * <> reset_bounded_routine_header { !error "string header reset moved" }
    jmp reset_string_header
!if * <> read_bounded_routine_parameters { !error "string formal reader moved" }
    jmp read_string_formals
!if * <> read_bounded_routine_result { !error "string result reader moved" }
    jmp read_string_result
!if * <> finish_bounded_routine_header { !error "string header guard moved" }
    jmp finish_string_header

!source "routine-string-capacities.asm"

reset_string_header:
    jsr clear_routine_string_capacities
    jmp reset_record_parameters

read_string_formals:
    jsr read_routine_value_type
    jsr capture_routine_string_parameters
    jmp provisional_string_kind

read_string_result:
    jsr read_routine_value_type
    jsr capture_routine_string_result
provisional_string_kind:
    cmp #(var_array|var_string|type_byte)
    bne +
    ; Only the header walker observes this scalar kind. Reject the
    ; captured capacity before declaration or publication continues.
    lda #type_word
+   rts

!zone finish_string_header
finish_string_header:
    lda #';'
    jsr expect_char
    ldx #max_args
-   lda header_string_capacity,x
    bne .pending
    dex
    bpl -
    rts
.pending:
    jmp syntax
} else {

!zone bounded_header
bounded_string_type = var_array|var_string|type_byte
reset_string_header:
!ifdef native_fixed_array_signatures {
    ldy #0                      ; zero requests a reset through the formal gate
    lda #<banked_capture_bounded_formals
    jsr call_banked_signature
    jmp reset_record_parameters
    !fill read_bounded_routine_parameters-*,0

read_string_formals:
    jsr read_routine_value_type
    ldx #<banked_capture_bounded_formals
    bne .capture
.named_routine_type:
    jmp pointer_named_kind
    !fill read_bounded_routine_result-*,0
read_string_result:
    jsr read_routine_value_type
    ldx #<banked_capture_bounded_result
.capture:
    tay
    txa
    jmp call_banked_signature

    !if * <> read_routine_string_or_named { !error "Routine string and alias reader moved" }
    ldx #key_string-keywords
    jsr match_word
    bcs .named_routine_type
    jmp read_bounded_string_type
} else {
    ldx #max_args
    lda #0
-   sta parameter_kind_scratch+2,x
    dex
    bpl -
    jmp reset_record_parameters

read_string_formals:
    jsr read_routine_value_type
    cmp #bounded_string_type
    bne .ordinary
    lda #<banked_capture_bounded_formals
    bne .capture
read_string_result:
    jsr read_routine_value_type
    cmp #bounded_string_type
    bne .ordinary
    lda #<banked_capture_bounded_result
.capture:
    jmp call_banked_signature
.ordinary:
    rts
}
    !fill finish_bounded_routine_header-*,0

finish_string_header:
    lda #';'
    jmp expect_char

save_string_signature_gate:
    lda #<banked_save_bounded_signature
    bne call_banked_signature

compare_string_signatures:
    jsr compare_record_parameters
    bne .different
check_string_signature_gate:
    lda #<banked_check_bounded_signature
call_banked_signature:
    sta .call+1
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
.call:
    jsr banked_save_bounded_signature
    sta .result+1
    pla
    sta $01
    plp
.result:
    lda #0
.different:
    rts

finish_string_program:
    lda #0
    !if bounded_signature_pending <> *-1 { !error "bounded signature flag moved" }
    jmp peek
    !fill 5,0

    !ifndef readyos_string_header_stock {
        !if * <> parse_bounded_program { !error "bounded program entry moved" }
        ; The checkout also clears the flag restored by the exchange.
        lda #<banked_install_bounded_veneer
        jsr bank_bounded_signature_call
        jmp parse_loaded
    } else {
        !if * <> bounded_actual_entry { !error "bounded actual entry moved" }
        lda #<banked_install_bounded_veneer
        jsr bank_bounded_signature_call
        jmp bounded_actual_veneer
    }

    !if reset_string_header <> reset_bounded_routine_header { !error "string header reset moved" }
    !if read_string_formals <> read_bounded_routine_parameters { !error "string formal reader moved" }
    !if read_string_result <> read_bounded_routine_result { !error "string result reader moved" }
    !if finish_string_header <> finish_bounded_routine_header { !error "string header guard moved" }
    !if save_string_signature_gate <> save_bounded_signature { !error "bounded signature save gate moved" }
    !if call_banked_signature <> bank_bounded_signature_call { !error "bounded signature bank gate moved" }
    !if check_string_signature_gate <> check_bounded_signature { !error "bounded signature compare gate moved" }
    !if compare_string_signatures <> compare_bounded_signatures { !error "signature comparison moved" }
    !if finish_string_program <> finish_bounded_program { !error "signature program guard moved" }
}

!ifdef readyos_string_header_stock {
    !fill readyos_comparator_pending-*,0
    !byte provider_array
}
!if * > heap_state { !error "string header worker crosses the heap state" }

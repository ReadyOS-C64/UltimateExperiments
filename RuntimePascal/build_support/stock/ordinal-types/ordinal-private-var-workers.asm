; Y is the descriptor of the named ordinal type. Keep the ordinary
; one-word mutable reference kind and retain the source descriptor.
!zone read_private_ordinal_formal
read_private_ordinal_formal:
    ldx declaration_names_count
    tya
.next:
    dex
    sta ordinal_header_refs,x
    cpx parameter_grouped
    bne .next
    bit header_by_value
    bmi .value
    lda ordinal_buffer,y
    cmp #ordinal_word_range
    beq .word
    lda #typed_argument_var_byte
    bne .done
.word:
    lda #typed_argument_var_word
    bne .done
.value:
    lda #typed_argument_word
.done:
    clc
    rts

; Generate derives absolute argument slots from physical arity. Until
; checked ordinal lanes have a wide-formal map, keep them single-word.
!zone guard_private_ordinal_header
guard_private_ordinal_header:
    lda header_descriptor
    jsr .kind
    bcs .bad
    lda header_descriptor
    lsr
    lsr
    lsr
    lsr
    jsr .kind
    bcs .bad
    lda header_descriptor+1
    jsr .kind
    bcs .bad
    lda #0
    rts
.bad:
    lda #err_syntax
    sec
    rts
.kind:
    and #$0f
    cmp #typed_argument_byte_array
    bcc .narrow
    cmp #typed_argument_var_word
    bcc .wide
    cmp #typed_argument_limit   ; Record-value argument spans are separately packed.
    rts
.wide:
    sec
.narrow:
    rts

; The native typed call still has the raw marker saved immediately
; above the compiler_argument_word return. The caller passes it in A.
; The shifted descriptor queue counts logical names even when an
; earlier string or array occupied two physical words.
!zone private_ordinal_reference_lane
private_ordinal_reference_lane:
    sec
    sbc #typed_body_marker
    bcc .ordinary
    lsr
    lsr
    cmp #max_bodies
    bcs .ordinary
    tax
    asl
    asl
    sta .body+1
    lda header_low,x
    ldy header_high,x
    jsr .arity
    pha
    ldx expression_depth
    lda compile_arg_low-1,x
    ldy compile_arg_high-1,x
    jsr .arity
    sta .remaining+1
    pla
    sec
.remaining:
    sbc #0
    sec
    sbc #1
    cmp #max_args
    bcs .ordinary
.body:
    adc #0                     ; the comparison leaves carry clear
    tax
    lda ordinal_callable_rows,x
    rts
.ordinary:
    lda #0
    rts
.arity:
    tax
    tya
    and #$0f
    bne .three
    txa
    beq .none
    cmp #$10
    bcs .two
    lda #1
    rts
.two:
    lda #2
    rts
.three:
    lda #3
.none:
    rts

; Descriptor refs distinguish an ordinal var from an ordinary scalar
; var. Read the already-scanned lvalue through the normal name order.
; A is the required ref, X returns the original native object index.
; On success A is the native forwarding, frame or unit route.
!zone check_private_ordinal_reference
check_private_ordinal_reference:
    pha
    jsr lookup_parameter
    bcs .local
    lda parameter_kinds,x
    cmp #typed_argument_var_word
    bcc .nonordinal
    lda #1
    sta .access+1
    jsr select_private_ordinal_formal
    jmp .compare
.local:
    jsr lookup_routine_local
    bcs .unit
    and #ordinal_local_storage
    beq .nonordinal
    lda #2
    sta .access+1
    lda routine_local_record_first,x
    jmp .compare
.unit:
    jsr lookup_unit_variable
    bcs .nonordinal
    lda for_controls
    and slot_bits,x
    bne .nonordinal
    lda #3
    sta .access+1
    lda ordinal_var_refs,x
    jmp .compare
.nonordinal:
    lda #0
.compare:
    tay
    stx .native_x+1
    pla
    tax
    jsr match_ordinal_var_descriptors
.native_x:
    ldx #0
.access:
    lda #0
    rts

; lookup_parameter leaves both routes available. X is the physical ABI
; slot and parameter_index is the logical name used by shape rows.
select_private_ordinal_formal:
    lda active_body
    asl
    asl
    ora parameter_index
    tay
    lda ordinal_callable_rows,y
    rts

; Tag only the statement that owns this pointer write. Both statement
; columns already survive the body archive and the widening passes.
!zone tag_private_ordinal_reference_store
tag_private_ordinal_reference_store:
    jsr select_private_ordinal_formal
    beq .ordinary
    tay
    lda ordinal_buffer-1,y
    sta ordinal_public_nominal_actual
    tya
    ldy statement_count
    dey
    sta statement_target,y
    lda #stmt_call|stmt_word
    sta statement_kind,y
    lda #type_word
    ldy ordinal_public_nominal_actual
    beq .ordinary
    lda #type_byte
.ordinary:
    clc
    rts

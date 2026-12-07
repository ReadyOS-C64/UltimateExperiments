; RPOVAR Parse entry. All operations return to the checked scope
; before a native parser callback can unwind the compiler stack.
!zone ordinal_private_var_control
ordinal_private_var_control:
    ; One native scope selector keeps the shell boundary fixed. The
    ; formal bridge duplicates A into Y. The other callers supply a mode.
    sta .saved_argument+1
    cpy #$f9
    bne .rhs_mode
    cmp #$f9
    bne .scalar
.rhs_mode:
    cpy #$f8
    bne .argument
    cmp #type_word+1
    bcc .rhs
.argument:
    tya
.saved_argument:
    cmp #0
    beq .formal
    lda .saved_argument+1
    cpy #0
    beq .actual
    lda #err_syntax
    sec
    rts

; A is the named ordinal descriptor. This retains the native single
; word slot and returns the scalar or mutable-reference signature kind.
.formal:
    cmp #0
    beq .nominal_read
    cmp #$fe                    ; a descriptor cannot start on the last two arena bytes
    bcs .header
    jsr .open_data
    tay
    jsr read_private_ordinal_formal
    jmp .close_data
.nominal_read:
    jsr .open_data
    jsr read_private_nominal_var
    jmp .close_data
.header:
    jsr .open_data
    jsr record_private_ordinal_header
    jmp .close_data

; A is the native saved call marker. The normal parser has already read
; the prospective lvalue. Return the continuation pointer and slot.
.actual:
    jsr .open_data
    jsr resolve_private_ordinal_actual
    jmp .close_data

.scalar:
    jmp prepare_private_ordinal_scalar

.rhs:
    lda array_reference_id
    bpl .rhs_default
    lda actual_signature
    and #array_scalar_reference
    beq .rhs_default
    jsr .open_data
    jsr tag_private_ordinal_reference_store
    jsr .close_data
    cmp #0
    beq .rhs_default
    clc
    rts
.rhs_default:
    lda .saved_argument+1
    clc
    rts

.open_data:
    pha
    lda $01
    sta .port+1
    and #$fc
    sta $01
    pla
    rts
.close_data:
    pha
.port:
    lda #0
    sta $01
    pla
    rts

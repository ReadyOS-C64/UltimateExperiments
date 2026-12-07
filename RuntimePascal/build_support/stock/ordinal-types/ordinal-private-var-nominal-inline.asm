; The caller already holds a checked compiler loan and a recoverable
; Parse stack. Read a formal without checking out another coordinator.
!zone read_scoped_nominal_ordinal_name
read_scoped_nominal_ordinal_name:
    jsr name
    jsr lookup_parameter
    bcs .local
    jsr select_ordinal_formal
    beq .missing
    tay
    lda ordinal_buffer-1,y
    beq .missing
    pha
    lda parameter_kinds,x
    cmp #typed_argument_var_word
    bcs .reference
    stx value
    lda #0
    sta value+1
    ldy #term_parameter
    pla
    clc
    rts
.reference:
    lda $01
    pha
    ora #$05
    sta $01
    lda #array_scalar_reference|type_byte
    jsr mark_pointer_parameter
    jsr implicit_pointer_operand
    tay
    pla
    sta $01
    pla
    clc
    rts
.local:
    jmp read_nominal_ordinal_local_name
.missing:
    sec
    rts

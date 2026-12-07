; A nominal read carries the enum owner separately from its physical
; operand. Mutable formals use the ordinary scalar pointer read.
!zone read_private_nominal_var
read_private_nominal_var:
    ldx parameter_index
    lda parameter_slots,x
    tax
    jsr select_private_ordinal_formal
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
    ora #$05                   ; the native call-key allocator can use DMA
    sta $01
    lda parse_sp
    pha
    ; The fixed scalar read appends native terms without parsing nested
    ; expressions. If it hits a term limit, recover this local frame.
    tsx
    dex
    dex
    stx parse_sp
    jsr .append
    tay
    pla
    sta parse_sp
    pla
    ldx last_error
    bne .fault
    clc
    rts
.append:
    ldx parameter_index
    lda parameter_slots,x
    tax
    lda #array_scalar_reference|type_byte
    jsr mark_pointer_parameter
    jmp implicit_pointer_operand
.fault:
    txa
.missing:
    sec
    rts

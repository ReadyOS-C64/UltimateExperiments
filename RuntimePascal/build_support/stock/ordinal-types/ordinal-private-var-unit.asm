; X is the unit slot whose canonical descriptor just matched the formal.
; Capture it without consulting the ordinary scalar address parser.
!zone capture_private_ordinal_unit
capture_private_ordinal_unit:
    stx .slot+1
    lda $01
    ora #$05
    sta $01
    lda parse_sp
    pha
    tsx
    dex
    dex
    stx parse_sp
    lda #<.unit_term
    ldy #>.unit_term
    ldx #array_var_capture
    jsr capture_pointer_argument
    pla
    sta parse_sp
    lda last_error
    bne .fault
    lda #3
    clc
    rts
.fault:
    sec
    rts
.unit_term:
.slot:
    ldx #0
    stx value
    lda #var_address_marker
    sta value+1
    lda #term_variable
    jmp save_array_operand

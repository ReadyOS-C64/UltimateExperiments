; A mutable nominal formal emits a pointer call's arguments. Reserve
; its parent before reading the expression, as the native term parser does.
!zone parse_private_nominal_ordinal_value
parse_private_nominal_ordinal_value:
    lda current_term
    pha
    jsr reserve_term
    jsr read_nominal_ordinal_name
    bcs .bad
    cmp ordinal_assignment_owner
    bne .bad
    tya
    ldx #0
    jmp save_term
.bad:
    jmp syntax_at_name

; Comparison and Case lookahead need the owner without emitting a read.
!zone read_private_nominal_ordinal_root
read_private_nominal_ordinal_root:
    jsr name
    jsr lookup_parameter
    bcs .ordinary
    jsr select_ordinal_formal
    beq .missing
    tay
    lda ordinal_buffer-1,y
    beq .missing
    clc
    rts
.ordinary:
    jmp read_nominal_ordinal_local_name
.missing:
    sec
    rts

; Read a decimal, hexadecimal, or binary magnitude at word width.
!zone scan_ordinal_literal
scan_ordinal_literal:
    ldx #type_word
    stx literal_type
    cmp #'$'
    beq .prefixed
    cmp #'%'
    beq .prefixed
    cmp #'0'
    bcc .miss
    cmp #'9'+1
    bcs .miss
    jsr number
    clc
    rts
.prefixed:
    jsr prefixed_number
    clc
    rts
.miss:
    sec
    rts

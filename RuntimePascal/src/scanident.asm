!zone parser_is_name
is_name:
    jsr is_letter
    bcs .done
    cmp #'_'
    beq .done
    cmp #'9'+1
    bcs .no
    cmp #'0'
.done:
    rts
.no:
    clc
    rts
    !byte $ea                    ; keep the next resident entry at its previous address

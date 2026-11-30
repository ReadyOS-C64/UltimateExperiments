parse_with_saved_result:
    ldx #0
    jsr saved_result_swap
    jsr parse
    php
    pha
    ldx #0
    beq return_saved_result
emit_with_saved_result:
    ldx #7                        ; Emit's DMA descriptor
    jsr saved_result_swap
    jsr emit_candidate_with_result
    php
    pha
    ldx #7
return_saved_result:
    jsr saved_result_swap
    pla
    plp
    rts

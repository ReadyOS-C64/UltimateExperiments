; Y selects the checked scalar byte offset within the near-state page.
!zone store_near_pointer
store_near_pointer:
    sty wide_array_base
    ldy #8
    jsr read_word_arg
    ldy wide_array_base
    sta near_vars,y
    lda wide_array_mode
    lsr
    bcc .done
    txa
    sta near_vars+1,y
.done:
    rts

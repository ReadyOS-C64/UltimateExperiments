record_constant_term_source:
    ldx current_term
    lda cursor
    sta term_source_lo,x
    lda source_read+2
    eor #>source
    bpl term_store_page

record_term_source:
    ldx current_term
    lda name_source
    sta term_source_lo,x
    lda name_source+1
term_store_page:
    asl
    asl
    asl
    jmp set_term_page_bits

; These Parse routines run in RAM beneath I/O. The ReadyOS modal gate
; first checks out its own controller, so expose DMA without changing
; the KERNAL mapping. Preserve carry and the operation's A result.
!zone call_extended_ordinal_parse
call_extended_ordinal_parse:
    tay
    lda $01
    pha
    ora #$05                    ; compact entry already exposes KERNAL RAM
    sta $01
    txa
    bpl .term
    tya
    jsr ordinal_compiler_scoped
    jmp .restore
.term:
    lda #0
    sta last_error
ordinal_map_term_operand = *+1
    jsr term
.restore:
    tax
    pla
    sta $01
    txa
    rts

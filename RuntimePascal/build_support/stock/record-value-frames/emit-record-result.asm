!zone emit_pascal_record_result
emit_pascal_record_result:
    ldx emit_stmt
    lda statement_end,x
    sta expr_end
    lda statement_first,x
    tax
    lda term_kind,x
    cmp #term_record_argument_span
    beq .record
    ldx emit_stmt
    lda statement_kind,x
    cmp #stmt_saved_result
    beq .saved
    jmp emit_statement_expression
.saved:
    jmp emit_saved_result_store
.record:
    lda #0
    sta outer_stack
    lda term_high,x
    cmp #record_call_snapshot
    bcs .normalized              ; a nested call snapshot guards its own site
    jsr emit_pascal_record_guard
    lda term_high,x
    bpl .frame
.normalized:
    lda #$ff                     ; the checked packed snapshot extends bytes
    bne .widths
.frame:
    lda term_products,x
.widths:
    sta .mask
    jsr emit_record_snapshot
    sta emitted_args
    sta .words
    asl
    adc #3
    sta .destination
    sbc #3                       ; with carry clear, recover twice the count minus one
    sta .source_top
    lda emit_arity
    asl
    adc .destination             ; the frame, JSR address, then caller area
    sta .destination
    sta .destination_high
    ldx #0
.copy:
    lda .copy_code,x
    jsr put
    inx
    cpx #.copy_end-.copy_code
    bne .copy
    lda #type_procedure
    sta emit_type
    jmp emit_call_cleanup

.copy_code:
    !byte $ba,$8a,$18,$69        ; TSX / TXA / CLC / ADC #last index
.source_top: !byte 0
    !byte $aa,$a9                ; TAX / LDA #width bits
.mask: !byte 0
    !byte $85,aux,$a0            ; STA aux / LDY #word count
.words: !byte 0
.leaf:
    !byte $bd,$01,$01,$9d        ; copy low byte first
.destination: !byte 0,1
    !byte $ca,$46,aux,$a9,0      ; DEX / LSR aux / LDA #0
    !byte $90,3,$bd,$01,$01      ; read the high byte for word leaves
    !byte $9d
.destination_high: !byte 0,1
    !byte $ca,$88,$d0,.leaf-.copy_end
.copy_end:


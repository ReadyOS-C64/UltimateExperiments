; The destination's two gate words are below the contiguous call result.
; Duplicate them, then pass either the flattened frame span or its packed
; Record descriptor to the ordinary Array.WriteXB gate.
!zone emit_record_assignment_operand
emit_record_assignment_operand:
    pha
    jsr emit_record_call_snapshot
    stx .next_term+1
    sta .words+1
    sty .cursor+1
    asl
    adc #4                       ; the bounded word count clears carry in ASL
    sta .left+1
    ldx #array_reference
    ldy #5                       ; first byte of the raw span after duplicating the left
    pla
    cmp #record_assignment_frame
    bcs .frame
    ldx #frame_reference_tag
    ldy .left+1                  ; first leaf low byte, at the old end of the span
    lda #object_frame_record_copy
    bne .shape
.frame:
    lda #object_frame_array_copy
.shape:
    stx .source_tag+1
    sty .right+1
    jsr require_control_version
.cursor:
    ldy #0
    ldx #0
.write:
    lda .arguments,x
    jsr put
    inx
    cpx #.end-.arguments
    bne .write
.next_term:
    ldx #0
.words:
    lda #0
    clc
    adc #3                       ; copied left words and one source reference
    sec
    rts

.arguments:
    !byte $ba,$8a,$18            ; TSX / TXA / CLC
.left:
    !byte $69,0,$aa,$a0,4        ; ADC #saved-left offset / TAX / LDY #4
.duplicate:
    !byte $bd,0,1,$48,$ca,$88    ; LDA $0100,X / PHA / DEX / DEY
    !byte $d0,.duplicate-.continued
.continued:
    !byte $ba,$8a,$18            ; TSX / TXA / CLC
.right:
    !byte $69,0,$48              ; ADC #source offset / PHA
.source_tag:
    !byte $a9,0,$48              ; LDA #shape / PHA
.end:

; The visible veneer saves P, A and the port, in that order. The
; caller's stacked return selects a signed native route.
!zone compact_ordinal_worker
compact_ordinal_worker:
    stx .input_x+1
    sty .input_y+1
    tsx
    lda $0104,x
    sta .site_lo+1
    lda $0105,x
    sta .site_hi+1
    lda $0102,x
    sta .input_a+1
    lda $0103,x
    ora #4
    sta .input_p+1
    ldy #compact_ordinal_route_count-1
.scan:
    lda compact_ordinal_sites_lo,y
.site_lo:
    cmp #0
    bne .next
    lda compact_ordinal_sites_hi,y
.site_hi:
    cmp #0
    beq .select
.next:
    dey
    bpl .scan
    lda parse_sp
    pha
    lda #err_syntax
    bne .aborted
.select:
    lda #0
    cpy #compact_ordinal_variable_tail
    beq .tail
    cpy #compact_ordinal_constant_tail
    bne .save_tail
.tail:
    lda #1
.save_tail:
    sta $0102,x                 ; the incoming A already lives in .input_a
    tya
    beq .counted
    dey
    tya
    asl
    sty .triple+1
    clc
.triple:
    adc #0
    ldy #>ordinal_parse_worker_ram
    bne .route
.counted:
    lda .input_a+1
    ldy #>ordinal_loop_ram
.route:
    sta .target+1
    sty .target+2

    ; A real native abort returns to a distinct frame. A successful
    ; worker may legitimately return carry set.
    lda parse_sp
    pha
    lda #>(.aborted-1)
    pha
    lda #<(.aborted-1)
    pha
    tsx
    stx parse_sp
    jsr .invoke
    sta .output_a+1
    php
    pla
    sta .output_p+1
    pla                         ; discard the synthetic abort return
    pla
    pla
    sta parse_sp
    pla
    sta .return_port+1
    pla
    sta .return_tail+1
    pla
    and #4
    sta .entry_i+1
.return_tail:
    lda #0
    beq .resume
    pla                         ; the original site was a native tail jump
    pla
.resume:
.output_p:
    lda #0
    and #$fb
.entry_i:
    ora #0
    pha
.output_a:
    lda #0
    pha
.return_port:
    lda #0
    jmp compact_ordinal_return
.invoke:
.input_p:
    lda #0
    pha
.input_a:
    lda #0
.input_x:
    ldx #0
.input_y:
    ldy #0
    plp
.target:
    jmp ordinal_parse_worker_ram
.aborted:
    tay
    pla
    sta parse_sp
    tax
    pla
    sta .return_port+1
    pla
    pla
    sta .abort_p+1
    txs
    ; Use the same visible return, with native fail as its destination.
    lda #>(fail-1)
    pha
    lda #<(fail-1)
    pha
.abort_p:
    lda #0
    pha
    tya
    pha
    jmp .return_port

!macro compact_ordinal_native_type_handoff {
compact_ordinal_native_type:
    ; Qualification may exchange live overlays through REU or open a
    ; disk file. Exit the banked scope before its ordinary native route.
    pla                         ; discard .invoke's return and abort return
    pla
    pla
    pla
    pla
    sta parse_sp
    pla
    tax                         ; original processor port
    pla                         ; type declaration always has a JSR caller
    pla
    tay                         ; original processor status
    lda #>(finish_named_declaration-1)
    pha
    lda #<(finish_named_declaration-1)
    pha
    lda #>(read_qualified_type_declaration-1)
    pha
    lda #<(read_qualified_type_declaration-1)
    pha
    tya
    pha
    pha                         ; read_type_declaration obtains A from the scanner
    txa
    jmp compact_ordinal_return
}

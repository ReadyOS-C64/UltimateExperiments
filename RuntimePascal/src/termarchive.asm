; The regular Parse attempt writes no archive. Once a shared table fills
; in a later body, reuse both CPU record windows for each routine.
!zone paged_parse
paged_parse:
    ldx active_body
    cpx #max_bodies
    bcs .limit
    lda state_bodies,x
    bne .limit
    lda body_start,x
    cmp #$ff                    ; before routines, only synthetic bodies are defined
    beq .limit
    ora body_stmts,x
    beq .limit
    lda #0
    sta source_diagnostic
    sta error_at
    sta error_at+1
    lda #$80
    bit term_paging
    bvc +
    sta source_paging_hint
+
    sta term_paging
    jmp restart_parse
.limit:
    lda #err_limit
    sec
    rts

archive_body_records:
    ldx statement_count
    beq .save
    lda #0
.clear_modes:
    dex
    sta branch_mode,x
    bne .clear_modes
.save:
    ldx active_body
    ldy #$90
    lda term_count
    jsr transfer_body_records
    lda #0
    sta term_count
    sta statement_count
    rts

; Keep the emitter's output cursor and routine index across the restore.
restore_body_records:
    tya
    pha
    txa
    pha
    lda body_stmt_end,x
    sta statement_count
    lda body_end,x
    ldy #$91
    jsr transfer_body_records
    lda m_relocs
    asl
    sta paged_reloc_start
    pla
    tax
    pla
    tay
    rts

; A is the term count, X the body, Y the command. The REU address
; runs continuously across initialized term, statement, and branch lanes.
; Non-autoload transfers leave the REU cursor advanced and length at one.
; Keep IRQs masked through the batch so the descriptor stays owned here.
!zone transfer_body_records
transfer_body_records:
    sty .command+1
    php
    sei
    pha
    jsr body_archive_setup
    lda $df00
    lda #0
    sta $df09
    sta $df0a
    sta $df08
    sta $df04                   ; slot starts on a page boundary
    lda dma_reu+1
    sta $df05
    lda dma_reu+2
    sta $df06
    pla
    ldx #0
    ldy #9
    jsr .lanes
    lda statement_count
    ldx #9
    ldy #15
    jsr .lanes
    plp
    rts
.lanes:
    cmp #0
    beq .done
    sty .end+1
    tay
.next:
    lda .cpu_lo,x
    sta $df02
    lda .cpu_hi,x
    sta $df03
    sty $df07
.command:
    lda #0
    sta $df01
    inx
.end:
    cpx #0
    bne .next
.done:
    rts
.cpu_lo:
    !byte <term_low,<term_high,<term_kind,<argument_end,<term_next
    !byte <term_flags,<term_products,<term_source_lo,<term_attributes
    !byte <statement_kind,<statement_first,<statement_mid,<statement_end,<statement_target,<branch_mode
.cpu_hi:
    !byte >term_low,>term_high,>term_kind,>argument_end,>term_next
    !byte >term_flags,>term_products,>term_source_lo,>term_attributes
    !byte >statement_kind,>statement_first,>statement_mid,>statement_end,>statement_target,>branch_mode

!zone body_archive_setup
body_archive_setup:
    lda .pages,x
!if hosted {
    jmp source_reu_setup
} else {
    jsr source_reu_setup
    cpx #body_archive_bank0_slots
    bcc +
    inc dma_reu+2
+   rts
}
.pages:
!for .slot, 0, body_archive_bank0_slots-1 {
    !byte >(body_archive_reu+.slot*body_archive_stride)
}
!if hosted = 0 {
    !for .slot, 0, max_bodies-body_archive_bank0_slots-1 {
        !byte >(body_archive_bank1_reu+.slot*body_archive_stride)
    }
}

restart_parse:
    lda #0
    sta last_error
    jmp parse

; Relax and resolve jumps while this routine's statement addresses are live.
; The next global Emit pass reconstructs the same import and relocation order.
!zone finish_paged_body
finish_paged_body:
    ldx body_index
    lda state_bodies,x
    bne .done
    tya
    pha
    jsr relax_branches
    bcc .fixups
    lda #$80
    sta paged_branch_changed
    jsr save_branch_modes
.fixups:
    ldx paged_reloc_start
.next:
    txa
    lsr
    cmp m_relocs
    beq .restored_cursor
    lda reloc_work+1,x
    cmp #rel_jump
    beq .first
    cmp #rel_jump|rel_second_page
    bne .advance
    lda #>object_extension
    bne .page
.first:
    lda #>object
.page:
    sta .target+2
    sta .low+2
    sta .high+2
    stx .reloc_index
    ldy reloc_work,x
.target:
    ldx object,y
    jsr branch_destination
    pha
    tya
    ldx .reloc_index
    ldy reloc_work,x
.low:
    sta object,y
    pla
.high:
    sta object+1,y
.advance:
    inx
    inx
    bne .next
.restored_cursor:
    pla
    tay
.done:
    rts
.reloc_index: !byte 0

save_branch_modes:
    ldx body_index
    jsr body_archive_setup
    lda body_end,x
    ldy #9
    jsr advance_archive_lanes
    lda statement_count
    ldy #5
    jsr advance_archive_lanes
    lda #<branch_mode
    sta dma_c64
    lda #>branch_mode
    sta dma_c64+1
    lda statement_count
    sta dma_len
    lda #$90
    jmp dma

; Advance to the branch modes only when a branch has widened.
!zone advance_archive_lanes
advance_archive_lanes:
    sta .length+1
    lda dma_reu
.next:
    clc
.length:
    adc #0
    bcc +
    inc dma_reu+1
+   dey
    bne .next
    sta dma_reu
    rts

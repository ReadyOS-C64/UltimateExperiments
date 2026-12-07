; The parent term's spare columns preserve its context over nested
; native parsing. save_term replaces those columns after this returns.
!zone parse_scoped_ordinal_step
parse_scoped_ordinal_step:
    cmp #1
    bne +
    jmp .nominal
+
    cmp #2
    bne +
    jmp .complete
+
    jsr .recognize
    bcc .prepare
    jmp parse_ordinal_ord
.prepare:
    pha
    jsr lookup_external
    bcc .external
    jsr probe_ordinal_step_shape
    ldx current_term
    sta term_low,x
    lda #0
    cpy #0
    bne .ordinary_width
    tay
    lda term_low,x
    beq .context
    tay
    lda ordinal_buffer-1,y
    cmp ordinal_step_pending_root
    bne .invalid
    jsr ordinal_scalar_width
    tay
    bne .width
.context:
    lda #1
    sta term_attributes,x
    lda ordinal_step_pending_root
    sta term_low,x              ; canonical enum when only its root is known
    ldy expression_type
    bne .width
.ordinary_width:
    lda ordinal_step_pending_root
    bne .invalid
.width:
    tya
    jsr require_operand_type
    ldx current_term
    pha
    lda expression_type
    sta term_next,x
    pla
    sta expression_type
    lda ordinal_assignment_owner
    sta term_products,x
    lda ordinal_step_pending_root
    sta ordinal_assignment_owner
    ; Finish fallible native setup before changing the mapped call target.
    jsr enter_expression
    jsr bump
    lda ordinal_assignment_owner
    bne .ready
    jsr .stage_scalar
.ready:
    ldx current_term
    lda #0
    sta ordinal_step_pending_root
    pla
    sta term_high,x
    lda #ordinal_step_parse_group
    clc
    rts
.external:
    pla
.miss:
    lda #0                      ; carry with zero is ordinary lookup fallback
    sec
    rts
.invalid:
    jmp syntax_at_name

.complete:
    ldx current_term
    lda term_next,x
    sta expression_type
    lda term_products,x
    sta ordinal_assignment_owner
    lda term_high,x
    sta value+1
    lda term_low,x
    sta value
    lda term_attributes,x
    beq .done
    inx
    lda term_kind,x
    cmp #term_group
    bne .done
    lda term_attributes,x
    bpl .done
    lda term_next,x
    cmp term_count
    bne .done
    lda term_products,x
    bne .done
    lda term_low,x
    beq .done
    sta value
.done:
    ldx current_term
    lda #$80                     ; an ordinary group with a checked step
    sta term_attributes,x
    lda #term_group
    clc
    rts

; Detect a nominal use without consuming its name. The normal operand
; reader makes the term and checks ordinary declared routines first.
.nominal:
    jsr peek
    ora #$20
    cmp #'s'
    beq .probe
    cmp #'p'
    bne .miss
.probe:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr name
    jsr .recognize
    bcs .rewind
    jsr lookup_routine
    bcc .other
    jsr lookup_external
    bcc .other
    lda ordinal_assignment_owner
    sta ordinal_step_pending_root
    clc
    bcc .rewind
.other:
    sec
.rewind:
    pla
    sta source_read+2
    pla
    sta cursor
    bcc +
    jmp .miss
+
    lda #2                       ; native nominal term route
    rts

.recognize:
    lda ident+4
    bne .no_builtin
    ldy #0
    lda ident
    cmp #'s'
    beq .compare
    ldy #4
    cmp #'p'
    bne .no_builtin
.compare:
    sty .direction+1
    ldx #0
-   lda ident,x
    cmp .names,y
    bne .no_builtin
    iny
    inx
    cpx #4
    bcc -
    jsr peek
    cmp #'('
    bne .no_builtin
.direction:
    lda #0
    lsr
    lsr
    clc
    rts
.no_builtin:
    sec
    rts
.names: !text "succpred"

.stage_scalar:
    ldx #step_parse_bridge_bytes-1
-   lda step_parse_bridge_seed,x
    sta ordinal_step_parse_bridge,x
    dex
    bpl -
    lda #<ordinal_step_parse_bridge
    sta ordinal_step_map_term_target
    lda #>ordinal_step_parse_bridge
    sta ordinal_step_map_term_target+1
    rts

; Native lexical failures return locally so the coordinator is always
; restored before control leaves Parse.
!zone ordinal_step_coordinator
ordinal_step_coordinator:
    cpx #$89
    beq emit_scoped_ordinal_step
    cpx #$88
    beq .lexical
    lda #err_reu
    sec
    rts
.lexical:
    cmp #2
    beq +
    ; A native child can reenter Parse with another step nested inside it.
    ; Keep enough stack for that child and the monitor-independent unwind.
    tsx
    cpx #$38
    bcs +
    lda #err_limit
    sec
    rts
+
    sta .argument+1
    lda parse_sp
    pha
    lda $01
    pha
    and #$fc
    sta $01
    tsx
    dex
    dex
    stx parse_sp
.argument:
    lda #0
    jsr parse_scoped_ordinal_step
    tax
    pla
    sta $01
    pla
    sta parse_sp
    txa
    rts

; put and relocation writes can jump to abort_emit. The synthetic
; native frame reports the error only after this scope releases E000.
!zone emit_scoped_ordinal_step
emit_scoped_ordinal_step:
    cmp #$ff                    ; start of an Emit pass, no descriptor
    beq .mount
    sta .descriptor+1
    lda emit_sp
    pha
    lda #>(.failed-1)
    pha
    lda #<(.failed-1)
    pha
    tsx
    stx emit_sp
    ldx emit_ordinal_step_direction
.descriptor:
    lda #0
    jsr emit_ordinal_step
    pla
    pla
    lda #0
    clc
.failed:
    tax
    pla
    sta emit_sp
    txa
    rts
.mount:
    ldx #step_emit_bridge_bytes-1
-   lda step_emit_bridge_seed,x
    sta step_emit_bridge_base,x
    dex
    bpl -
    jsr emit_ordinal_open_data
    lda #0
    ldx #4*max_imports-1
-   sta ordinal_publish_lane_refs+$40,x
    dex
    bpl -
    jsr emit_ordinal_close_data
    clc
    rts

; Relocate the small Ord reader into the checked lexical stock. The
; native child runs after the coordinator has given its CPU loan back.
!zone parse_banked_ordinal_builtin
parse_ordinal_ord:
    jsr lookup_routine
    bcc .done
    lda #0
    jsr .scope
    bcc .builtin
    bne .bad
    rts
.builtin:
    bpl .tail                    ; Ord already returned a complete operand
    lda ordinal_assignment_owner
    beq .numeric
    jsr parse_ordinal_flow_value
    jmp .close
.numeric:
    ; The checkout prepared the shared unwind gate for a full scalar
    ; expression. Its small trampoline restores the ordinary term route.
    jsr ordinal_step_invoke_native_parse
.close:
    jsr finish_ordinal_step_group
    lda #2
    jsr .scope
    bcs .bad
.tail:
    ldx parse_sp
    pha
    lda #1
    sta compact_ordinal_tail_slot,x
    pla
.done:
    rts
.bad:
    jmp abort
.scope:
    ldx #$88
    jmp ordinal_step_map_gateway

parse_step_nominal_route:
    lda #1
    jsr .scope
    bcc .done
    bne .bad
    ldx #$82
    jmp call_extended_ordinal_parse
!if * > $df5b { !error "Native ordinal built-in crosses compact targets", * }

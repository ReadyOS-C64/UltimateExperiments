; All three operations share the signed return site in the visible Parse
; helper. The two endpoint assignments receive the target in X.
!zone parse_checked_for_route
parse_checked_for_route:
    cmp #0
    beq resolve_checked_for_control
    cmp #1
    beq parse_checked_for_endpoint
    txa
    bmi .local
    lda slot_bits,x
    ora for_controls
    sta for_controls
    jmp .activated
.local:
    and #max_routine_locals-1
    tax
    lda slot_bits,x
    ora local_for_controls
    sta local_for_controls
.activated:
    lda #0
    rts
; Ordinary loop controls leave the checked descriptor clear.
!zone resolve_checked_for_control
resolve_checked_for_control:
    ldy #0
    sty ordinal_loop_descriptor
    jsr lookup_routine_local
    bcs .unit
    cmp #type_word+1
    bcc .local
    and #ordinal_local_storage
    beq .invalid
    lda routine_local_record_first,x
    sta ordinal_loop_descriptor
    lda routine_local_types,x
    and #signature_type_mask
.local:
    tay
    lda local_for_controls
    and slot_bits,x
    bne .invalid
    tya
    jsr encode_local_target
    bcc .resolved
.unit:
    jsr lookup_unit_variable
    bcs .invalid
    tay
    lda var_kinds,x
    and #var_array|var_external|var_boolean|var_pointer
    bne .invalid
    lda for_controls
    and slot_bits,x
    bne .invalid
    lda ordinal_var_refs,x
    sta ordinal_loop_descriptor
    tya
.resolved:
    sta expression_type
    sta ordinal_loop_control_type
    clc
    rts
.invalid:
    lda #0
    sec
    rts

; Bind the final value's synthetic near slot to the control's descriptor.
!zone parse_checked_for_endpoint
parse_checked_for_endpoint:
    txa
    ldx statement_count
    cpx #max_statements
    bcs .return
    jsr ordinal_loop_store
    ldy ordinal_loop_descriptor
    lda statement_target,x
    cmp ordinal_loop_control
    beq .prepared
    tax
    tya
    sta ordinal_var_refs,x
    sta variable_source_hi,x    ; the synthetic bound is never external
.prepared:
    ; Install the parser for this statement only. The native bridge
    ; returns the fixed-array rows before calling either expression path.
    lda #<parse_expression
    ldx #>parse_expression
    cpy #0
    beq +
    lda #<parse_ordinal_assignment
    ldx #>parse_ordinal_assignment
+   sta ordinal_loop_endpoint_expression+1
    stx ordinal_loop_endpoint_expression+2
    ldx statement_count
    dex
    clc
.return:
    lda #$80
    rts

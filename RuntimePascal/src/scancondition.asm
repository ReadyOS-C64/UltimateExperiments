; Scan a comparison operand's prefix before parsing it at full width.
!zone width_prefix
width_prefix:
    jsr peek
.width_operand:
    cmp #'('
    bne +
    inc width_groups
    ldx width_groups
    cpx #max_expression_depth+1
    bcc .skip_prefix
    rts                         ; the full parser reports excessive nesting
+
    cmp #'+'
    beq .skip_prefix
    cmp #'-'
    bne .done
.skip_prefix:
    jsr bump
    jsr peek
    jmp .width_operand
.done:
    rts

; Return the current token for scalar lookup. If the left starts with
; a literal, advance to the right only when it is the entire operand.
; Carry set keeps the default width for a compound literal expression.
!zone literal_condition_left
literal_condition_left:
    cmp #literal_quote
    beq .character
    cmp #'$'
    beq .prefixed
    cmp #'%'
    beq .prefixed
    cmp #'0'
    bcc .try_name
    cmp #'9'+1
    bcs .try_name
    lda #type_word
    sta literal_type
    jsr number
    jmp .close
.prefixed:
    ldx #type_word
    stx literal_type
    jsr prefixed_number
    jmp .close
.character:
    jsr character_number
    jmp .close
.try_name:
    jsr consume_constant_prefix
    bcs .leading
.close:
    jsr peek
    ldx width_groups
    beq .relation
    cmp #')'
    bne .done
    dec width_groups
    jsr bump
    jmp .close
.relation:
    cmp #'='
    beq .right
    cmp #'<'
    beq .right
    cmp #'>'
    bne .done
.right:
    jsr read_relation
    lda #0
    sta width_groups
    jsr width_prefix
.leading:
    clc
    rts
.done:
    sec
    rts


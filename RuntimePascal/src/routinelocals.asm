!zone lookup_variable
lookup_variable:
    lda routine_local_count
    beq lookup_unit_variable
    jsr lookup_routine_local
    bcs lookup_unit_variable
    sec
    rts
lookup_unit_variable:
    ldx #0
.next:
    cpx declared_var_count
    beq .missing
    txa
    asl
    asl
    asl
    tay
    stx variable_id
    ldx #0
.compare:
    lda ident,x
    cmp var_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx variable_id
    lda var_kinds,x
    jsr variable_type_from_kind
    clc
    rts
.skip:
    ldx variable_id
    inx
    bne .next
.missing:
    sec
    rts

variable_id: !byte 0

; Report the local ordinal in X and its declared type in A.
!zone lookup_routine_local
lookup_routine_local:
    ldx #0
.next:
    cpx routine_local_count
    beq .missing
    stx scan_offset
    txa
    asl
    asl
    asl
    tay
    ldx #0
.compare:
    lda ident,x
    cmp routine_local_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne .compare
    ldx scan_offset
    lda routine_local_types,x
    clc
    rts
.skip:
    ldx scan_offset
    inx
    bne .next
.missing:
    sec
    rts

routine_local_operand:
    tay
    and #var_pointer
    bne .pointer
    tya
    jsr require_operand_type
stack_local_term:
    txa
    ora #local_stack_tag
    sta value
    lda #0
    sta value+1
    lda #term_parameter
    rts
.pointer:
    tya
    jsr encode_frame_pointer
    jsr require_operand_type
    jmp pointer_operand

select_local_assignment:
    jsr lookup_routine_local
    bcs .done
    tay
    lda local_for_controls
    and slot_bits,x
    beq +
    jmp syntax_at_name
+   tya
    and #var_pointer
    beq .scalar
    txa
    ora #local_stack_tag|local_word_tag
    tax
    tya
    and #signature_type_mask
    ldy #var_pointer
    clc
    rts
.scalar:
    tya
encode_local_target:
    tay
    txa
    ora #local_stack_tag
    cpy #type_word
    bne +
    ora #local_word_tag
+   tax
    tya
    clc
.done:
    rts

!zone declare_routine_locals
declare_routine_locals:
    +try_kw key_var
    bcc .group
    ldx active_body
    lda routine_local_count
    sta body_local_counts,x
    rts
.bad_name:
    jmp syntax_at_name
.limit:
    jmp limit
.group:
    lda routine_local_count
    sta local_group_first
.name:
    jsr name
    jsr lookup_routine
    bcs +
    lda lookup_index
    cmp active_body
    beq .bad_name
+
    jsr lookup_parameter
    bcc .bad_name
    jsr lookup_routine_local
    bcc .bad_name
    lda routine_local_count
    cmp #max_routine_locals
    bcs .limit
    asl
    asl
    asl
    tay
    ldx #0
-   lda ident,x
    sta routine_local_names,y
    iny
    inx
    cpx #8
    bne -
    inc routine_local_count
    jsr peek
    cmp #','
    bne .type
    jsr bump
    jmp .name
.type:
    +punctuation ':'
    jsr pointer_named_kind
    tay
    and #var_array
    bne .bad_name
    tya
    sta local_group_type
    cmp #type_boolean
    bne +
    lda #var_boolean|type_byte
+   sta declared_type
    jsr parse_initializer
    +punctuation ';'
    lda variable_initialized
    bne +
    sta value
    sta value+1
+   lda active_body
    asl
    asl
    asl
    asl
    sta .base+1
    ldx local_group_first
.commit:
    lda local_group_type
    sta routine_local_types,x
    txa
    asl
.base:
    ora #0
    tay
    lda value
    sta body_local_initials,y
    lda value+1
    sta body_local_initials+1,y
    inx
    cpx routine_local_count
    bne .commit
    jsr declaration_separator
    cmp #':'
    beq .next_group
    cmp #','
    beq .next_group
    jmp declare_routine_locals
.next_group:
    jmp .group

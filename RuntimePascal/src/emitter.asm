; Emit function bodies in interface order. A byte returns in A, a word in
; A/X (little endian). The left operand stays on the stack across each call.
!zone emit_overlay
emit_canonical:
    tsx
    stx emit_sp
    lda assembly_source
    beq +
    jmp emit_assembly
+
    ; Reclaim the metadata tail from Parse without touching its exports.
    lda #0
    ldx #<imports
-   sta meta,x
    inx
    bne -
    jsr mark_public_roots
    lda has_initializer
    beq +
    jsr prune_initializers
+
    ldx statement_count
    beq emit_pass
    lda #0
-   dex
    sta branch_mode,x
    bne -
emit_pass:
    lda #object_version
    sta magic+2
    lda #0
    sta m_relocs
    sta paged_branch_changed
    sta m_imports
    sta m_entry_pages
    sta emit_arithmetic_version
    sta emit_control_abi
    sta expression_stack
    sta outer_stack
    sta body_index
    sta export_offset
    ldy #0
    sty code_page
    lda #>object
    sta put_byte+2
.body:
    ldx body_index
    lda body_marks,x
    bne +
    jmp next_body
+   tya
    sta body_entries,x
    lda code_page
    sta body_entry_pages,x
    cpx m_exports
    bcs .interface_done
    ldx export_offset
    tya
    sta exports+9,x
    lda exports+8,x
    jsr use_call_signature
    lda code_page
    beq +
    ldx body_index
    lda slot_bits,x
    ora m_entry_pages
    sta m_entry_pages
+
    lda export_offset
    clc
    adc #10
    sta export_offset
.interface_done:
    ldx body_index
    lda body_local_counts,x
    sta emit_local_count
    lda body_types,x
    jsr use_reference_signature
    pha
    and #signature_type_mask
    sta emit_type
    pla
    and #signature_arity_mask
    lsr
    lsr
    clc
    adc emit_local_count
    sta emit_arity
    lda body_types,x
    and #signature_type_mask
    sta result_type
    cmp #type_procedure
    bne +
    jsr use_procedures
+   ldx body_index
    lda state_bodies,x
    beq .statements
    jsr emit_state_export
    jmp .return
.statements:
    bit term_paging
    bpl +
    jsr restore_body_records
+
    jsr emit_routine_enter
    ldx body_index
    jsr emit_body_statements
.return:
    ldx body_index
    tya
    sta body_return,x
    lda code_page
    sta body_return_page,x
    jsr emit_routine_return
    bit term_paging
    bpl +
    jsr finish_paged_body
+
    jmp next_body

; A is the first term index and expr_end is the index after the last term.
emit_expression:
    sta emit_term_index
    lda outer_stack
    sta expression_stack
    lda emit_term_index
    tax
    lda term_flags,x
    bmi .leading_minus
    lda term_products,x
    bne .load
    lda term_kind,x
    bne .load
    jsr fold_literals
    lda #$a9
    jsr put
    lda folded_sum
    jsr put
    lda emit_type
    cmp #type_word
    bne .more
    lda #$a2
    jsr put
    lda folded_sum+1
    jsr put
    jmp .more
.leading_minus:
    lda #$a9                     ; LDA #0 / optional LDX #0
    jsr put
    lda #0
    jsr put
    lda emit_type
    cmp #type_word
    bne .operand
    lda #$a2
    jsr put
    lda #0
    jsr put
    jmp .operand
.load:
    jsr load_operand
.more:
    cpx expr_end
    bne +
    rts
+
.operand:
    lda term_flags,x
    and #term_subtract
    sta operand_sign
    lda term_products,x
    bne .complex_operand
    lda term_kind,x
    beq .literals
    cmp #term_parameter
    beq .parameter_add
    cmp #term_variable
    bne .complex_operand
    lda term_flags,x
    lsr
    bcs .complex_operand
    stx term_offset
    lda term_low,x
    tax
    lda var_kinds,x
    ldx term_offset
    and #var_reu|var_external
    bne .complex_operand
    jsr arithmetic_near
    jsr advance_term
    jmp .more
.parameter_add:
    jsr arithmetic_parameter
    jsr advance_term
    jmp .more
.literals:
    jsr fold_literals
    lda #$18                     ; CLC / ADC #low
    jsr put
    lda #$69
    jsr put
    lda folded_sum
    jsr put
    lda emit_type
    cmp #type_word
    bne .more
    jsr save_low
    lda #$69
    jsr put
    lda folded_sum+1
    jsr put
    jsr finish_high
    jmp .more
.complex_operand:
    lda operand_sign
    pha                          ; nested argument emission uses the same temporary
    lda emit_type                ; byte/word result occupies one/two bytes
    clc
    adc outer_stack
    sta expression_stack
    lda #$48                     ; PHA
    jsr put
    lda emit_type
    cmp #type_word
    bne +
    lda #$8a                     ; TXA / PHA
    jsr put
    lda #$48
    jsr put
+   jsr load_operand
    pla
    sta operand_sign
    lda outer_stack
    sta expression_stack
    lda #$8d                     ; STA local low
    jsr local_operand
    lda emit_type
    cmp #type_word
    bne +
    lda #$8e                     ; STX local high
    jsr local_high
    lda #$68                     ; PLA / TAX
    jsr put
    lda #$aa
    jsr put
+   lda #$68                     ; PLA, then add or subtract local low
    jsr put
    jsr emit_operand_carry
    lda #$6d                     ; ADC or SBC local low
    ora operand_sign
    jsr local_operand
    lda emit_type
    cmp #type_word
    beq +
    jmp .more
+
    jsr save_low
    lda #$6d
    ora operand_sign
    jsr local_high
    jsr finish_high
    jmp .more
next_body:
    inc body_index
    lda body_index
    cmp body_count
    beq .finish
    jmp .body
.finish:
    sty scratch_offset
    bit term_paging
    bpl .shared_branches
    asl paged_branch_changed
    bcs .reemit
    bcc .serialize
.shared_branches:
    jsr relax_branches
    bcc .serialize
.reemit:
    jmp emit_pass
.serialize:
    jsr select_control_object
    jsr finalize_candidate
.fixups:
    ; Local fixups carry source IDs until every output address is known.
    ldx #0
.next:
    txa
    lsr
    cmp m_relocs
    beq .done
    lda reloc_work+1,x
    and #rel_second_page
    beq +
    lda #>object_extension
    bne .page
+   lda #>object
.page:
    sta fixup_read+2
    sta fixup_low+2
    sta fixup_high+2
    ldy reloc_work,x
    lda reloc_work+1,x
    and #$ff-rel_second_page
    beq .scratch
    cmp #rel_jump
    beq .jump
    cmp #rel_local_call
    bne .advance
    jsr fixup_id
    lda body_entry_pages,x
    pha
    lda body_entries,x
    jmp .store
.jump:
    bit term_paging
    bmi .advance                 ; the paged body resolved its own local targets
    jsr fixup_id
    jsr branch_destination
    pha
    tya
    jmp .store
.scratch:
    jsr fixup_id
    txa
    clc
    adc scratch_offset
    tay
    lda scratch_page
    adc #0
    pha
    tya
.store:
    ldx term_offset
    ldy reloc_work,x
fixup_low:
    sta object,y
    pla
fixup_high:
    sta object+1,y
.advance:
    inx
    inx
    jmp .next
.done:
    clc
    rts

fixup_id:
    stx term_offset
fixup_read:
    lda object,y
    tax
    rts

; Fold consecutive literals without moving any effectful operand.
fold_literals:
    lda #0
    sta folded_sum
    sta folded_sum+1
-   lda folded_sum
    clc
    adc term_low,x
    sta folded_sum
    lda folded_sum+1
    adc term_high,x
    sta folded_sum+1
    jsr advance_term
    cpx expr_end
    beq +
    lda term_products,x
    bne +
    lda term_kind,x
    beq -
+   rts

advance_term:
    ldx emit_term_index
    lda term_next,x
    sta emit_term_index
    tax
    rts

use_procedures:
    lda #object_procedure
    sta magic+2
    rts

save_low:
    lda #$48                     ; PHA
    jsr put
    lda #$8a                     ; TXA, preserving carry from low addition
    jmp put

finish_high:
    lda #$aa                     ; TAX
    jsr put
    lda #$68                     ; PLA
    jmp put

load_widened_operand:
    dec emit_type
    jsr load_natural_term
    inc emit_type
    lda #$a2                     ; LDX #0
    jsr put
    lda #0
    jmp put

emit_group_operand:
    lda expr_end
    pha
    lda outer_stack
    pha
    lda expression_stack
    pha
    sta outer_stack
    ldx emit_term_index
    lda term_next,x
    sta expr_end
    txa
    clc
    adc #1                      ; first child follows its group term
    jsr emit_expression
    ; The child finishes at the same index as the group's next sibling.
    pla
    sta expression_stack
    pla
    sta outer_stack
    pla
    sta expr_end
    rts

!zone emit_load_term
load_operand:
    lda term_products,x
    beq load_term
    jmp emit_product

load_term:
    lda term_flags,x
    lsr
    bcc +
    jmp load_widened_operand
+
load_natural_term:
    lda term_kind,x
    cmp #term_group
    bne +
    jmp emit_group_operand
+
    cmp #term_variable
    beq .variable
    cmp #term_parameter
    beq .parameter
    cmp #term_literal
    bne .call
    lda #$a9
    jsr put
    lda term_low,x
    jsr put
    lda emit_type
    cmp #type_word
    bne +
    lda #$a2                     ; LDX #high
    jsr put
    lda term_high,x
    jsr put
+   jmp advance_term
.variable:
    jsr load_variable
    jmp advance_term
.parameter:
    jmp emit_reference_parameter
.call:
    jsr emit_arguments
    lda #$20
    jsr put
    lda term_kind,x
    cmp #term_local
    bne .import
    lda #rel_local_call
    jsr record_operand
    lda term_low,x
    jmp .operand
.import:
    jsr use_special_access
    jsr intern_import
    jsr record_operand
    lda #0
.operand:
    pha
    jsr advance_term
    pla
    jsr put_word
emit_call_cleanup:
    ; TSX leaves a byte result in A. A word result also needs its X saved.
    lda emitted_args
    beq .done
    lda emit_type
    cmp #type_word
    bne .stack
    lda #$a8                     ; TAY
    jsr put
    lda #$8a                     ; TXA
    jsr put
.stack:
    lda #$ba                     ; TSX
    jsr put
    lda emitted_args
    asl
    sta argument_stack
    lda emit_type
    cmp #type_procedure
    bne .increment
    lda argument_stack
    cmp #6
    bcc .increment
    ; A procedure with three or more words can adjust SP through A.
    lda #$8a                     ; TXA / CLC / ADC #bytes / TAX
    jsr put
    lda #$18
    jsr put
    lda #$69
    jsr put
    lda argument_stack
    jsr put
    lda #$aa
    jsr put
    jmp .commit_stack
.increment:
    lda #$e8                     ; INX, two for each word
    jsr put
    dec argument_stack
    bne .increment
.commit_stack:
    lda #$9a                     ; TXS
    jsr put
    lda emit_type
    cmp #type_word
    bne .done
    lda #$aa                     ; TAX
    jsr put
    lda #$98                     ; TYA
    jsr put
.done:
    rts

local_operand:
    jsr put
    lda #0
    jsr record_operand
    lda #0
    beq put_word
local_high:
    jsr put
    lda #0
    jsr record_operand
    lda #1
put_word:
    jsr put
    lda #0
put:
    pha
    lda code_page
    beq .write
    cpy #255
    bne .write
    jmp emit_limit
.write:
    pla
put_byte:
    sta object,y
    iny
    bne +
    inc code_page
    inc put_byte+2
+   rts

record_operand:
    stx term_offset
    pha
    ldx m_relocs
    cpx #max_packed_relocs
    bcc +
    jmp emit_limit
+
    inc m_relocs
    txa
    asl
    tax
    tya
record_operand_low:
    sta reloc_work,x
    lda code_page
    beq +
    pla
    ora #rel_second_page
    bne .save_kind
+   pla
.save_kind:
record_operand_kind:
    sta reloc_work+1,x
    ldx term_offset
    rts

!zone emit_arguments
emit_arguments:
    ldx emit_term_index
    lda term_attributes,x
    and #term_arity_mask
    sta emitted_args
    bne .save
    rts
.save:
    lda expr_end
    pha
    lda emit_type
    pha
    lda outer_stack
    pha
    lda expression_stack
    pha
    sta outer_stack              ; include any spill from the parent expression
    lda emit_term_index
    pha

    inx
    lda #0
    sta .literal_live
    lda emitted_args
.next:
    pha
    lda term_flags,x
    and #argument_byte
    bne .byte_width
    lda #type_word
    bne .width
.byte_width:
    lda #type_byte               ; a byte expression takes the same ABI slot
.width:
    sta emit_type
    lda argument_end,x
    pha
    sta expr_end
    lda term_kind,x
    bne .expression
    txa
    clc
    adc #1
    cmp expr_end
    bne .expression
    lda term_low,x
    jsr .push_literal
    lda emit_type
    cmp #type_byte
    beq .literal_zero
    lda term_high,x
    jmp .literal_high
.literal_zero:
    lda #0
.literal_high:
    jsr .push_literal
    jmp .pushed
.expression:
    txa
    jsr emit_expression
    lda #0
    sta .literal_live
    lda #$48                     ; Push low, then high
    jsr put
    lda emit_type
    cmp #type_byte
    beq .zero_high
    lda #$8a                     ; TXA brings the word's high byte into A
    jsr put
    jmp .push_high
.zero_high:
    lda #0
    jsr .push_literal
    jmp .pushed
.push_high:
    lda #$48
    jsr put
.pushed:
    inc outer_stack
    inc outer_stack
    pla
    tax
    pla
    sec
    sbc #1
    bne .next

    pla
    sta emit_term_index
    tax
    lda term_attributes,x
    and #term_arity_mask
    sta emitted_args
    pla
    sta expression_stack
    pla
    sta outer_stack
    pla
    sta emit_type
    pla
    sta expr_end
    rts

; Consecutive literal bytes can share a load across argument boundaries.
; An expression can change A or emit another call, so it ends the run.
.push_literal:
    cmp .literal_value
    bne .load_literal
    bit .literal_live
    bmi .push_byte
.load_literal:
    sta .literal_value
    lda #$a9
    jsr put
    lda .literal_value
    jsr put
    lda #$ff
    sta .literal_live
.push_byte:
    lda #$48
    jmp put
.literal_live: !byte 0
.literal_value: !byte 0

; A plus the temporary push count identifies the high byte of the word.
; The generated TAX wraps the index before any access to page one.
parameter_stack_offset:
    bmi .frame
    eor #$ff
    sec
    adc emit_arity
    asl
    adc #1
    adc argument_stack
    sta parameter_offset
    rts

.frame:
    and #max_routine_locals-1
    eor #$ff
    sec
    adc emit_local_count
    asl
    sec
    sbc #1
    clc
    adc argument_stack
    sta parameter_offset
    rts

; Combine a parameter directly with A/X. Save A on the stack and X in Y before
; obtaining the stack index. INX/DEX wrap low and high in the stack page.
arithmetic_parameter:
    lda outer_stack
    clc
    adc #1                       ; the initial PHA moves the parameter
    sta argument_stack
    lda term_low,x
    jsr parameter_stack_offset
    jsr save_low                  ; PHA / TXA
    lda #$a8                     ; TAY
    jsr put
    jsr emit_stack_index
    lda #$e8                     ; INX to low byte
    jsr put
    lda #$68                     ; PLA
    jsr put
    jsr emit_operand_carry
    jsr math_stack_operand
    lda #$48                     ; PHA: preserve low result
    jsr put
    lda #$ca                     ; DEX to high byte
    jsr put
    lda #$98                     ; TYA, preserving carry from the low byte
    jsr put
    jsr math_stack_operand
    jmp finish_high

math_stack_operand:
    lda #$7d                     ; ADC or SBC $0100,X
    ora operand_sign
stack_operand:
    jsr put
    lda #0
    jsr put
    lda #1
    jmp put

; At callee entry the last argument is at SP+3 (high), SP+4 (low).
load_parameter:
    jsr parameter_stack_offset
load_stack_word:
    jsr emit_stack_index
    lda #$bc                     ; LDY $0100,X (high)
    jsr stack_operand
    lda #$e8                     ; INX / LDA $0100,X (low)
    jsr put
    lda #$bd
    jsr stack_operand
    lda #$48                     ; PHA / TYA / TAX / PLA
    jsr put
    lda #$98
    jsr put
    jmp finish_high

emit_stack_index:
    lda #$ba                     ; TSX
    jsr put
    lda #$8a                     ; TXA / CLC / ADC #offset / TAX
    jsr put
    lda #$18
    jsr put
    lda #$69
    jsr put
    lda parameter_offset
    jsr put
    lda #$aa                     ; TAX
    jmp put

emit_limit:
    lda #err_limit
abort_emit:
    ldx emit_sp
    txs
    jmp fail

emit_sp = phase_scratch
folded_sum = emit_sp+1
term_offset = folded_sum+2
scratch_offset = term_offset+1
scratch_page = scratch_offset+1
code_page = scratch_page+1
body_index = code_page+1
export_offset = body_index+1
emit_type = export_offset+1
result_type = emit_type+1
expr_end = result_type+1
emit_arity = expr_end+1
emit_term_index = emit_arity+1
expression_stack = emit_term_index+1
argument_stack = expression_stack+1
emitted_args = argument_stack+1
parameter_offset = emitted_args+1
emit_arithmetic_version = parameter_offset+1
operand_sign = emit_arithmetic_version+1
emit_stmt = operand_sign+1
emit_stmt_end = emit_stmt+1
outer_stack = emit_stmt_end+1
emitted_variable = outer_stack+1
variable_saved_x = emitted_variable+1
emit_control_abi = variable_saved_x+1
emit_local_count = emit_control_abi+1
emitter_scratch_end = emit_local_count+1

!source "src/reachability.asm"
!source "src/emitinitials.asm"
!source "src/emitarithmetic.asm"

!source "src/emitvars.asm"

!source "src/emitflow.asm"
!source "src/emitlocals.asm"
!source "src/emitarrayinit.asm"
!source "src/emitpointer.asm"
!source "src/emitmetadata.asm"
emit_pascal_end:
!source "src/asmemit.asm"

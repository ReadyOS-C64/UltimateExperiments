!zone emit_ordinal_step_dispatch
emit_ordinal_step_dispatch:
    lda term_attributes,x
    bmi .step
    jmp emit_group_operand
.step:
    jmp emit_ordinal_step_group

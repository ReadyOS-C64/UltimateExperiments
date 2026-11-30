; Only retained bodies reach these resolvers. Mark the declaration's
; original slot, which stays stable in the ABI and the canonical image.
abi_find_variable:
    lda #<var_names
    ldy #>var_names
    ldx var_count
    jsr abi_match_name
    bcs +
    jmp abi_mark_live_variable
+   rts

!zone asm_prune_initializers
asm_prune_initializers:
    lda has_initializer
    beq .array
    lda #0
    sta has_initializer
    lda abi_live_variables
    jsr apply_live_initializers
.array:
    lda array_init_present
    beq .done
    lda #$91
    jsr asm_transfer_initializer
    ; Each aggregate ends where the following allocation starts. Visit
    ; owners from the end so records, strings and wide arrays share the
    ; same range walk. Declaration offsets remain fixed for live code.
    ldy var_count
.owner:
    dey
    bmi .done
    lda var_kinds,y
    and #var_array|var_external
    cmp #var_array
    bne .owner
    lda array_base_hi,y
    and #1
    sta .first_page+1
    lda slot_bits,y
    bit abi_live_variables
    bne .advance
    ldx array_next
.compare:
    lda array_next+1
.first_page:
    cmp #0
    bne .clear
    txa
    cmp array_base_by_var,y
    beq .advance
.clear:
    cpx #0
    bne +
    dec array_next+1
+   dex
    lda array_next+1
    bne .upper
    sta array_initial_work,x
    beq .compare
.upper:
    lda #0
    sta array_initial_upper,x
    beq .compare
.advance:
    lda array_base_by_var,y
    sta array_next
    lda .first_page+1
    sta array_next+1
    bpl .owner
.done:
    rts

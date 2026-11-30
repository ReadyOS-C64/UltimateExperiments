; Typed frame locals store a private logical handle in one ABI word.
!zone abi_declare_pointer_local
abi_declare_pointer_local:
    jsr asm_step
    jsr abi_read_name
    lda #<abi_scalar_types
    ldy #>abi_scalar_types
    ldx #4                       ; byte, char, word, integer
    jsr abi_match_name
    bcs .bad
    cpx #2
    lda #signature_pointer
    bcc +
    ora #signature_pointer_word
+   ldx emit_local_count
    sta abi_local_types,x
    jsr asm_space
    cmp #'='
    bne .initial
    jsr asm_step
    jsr abi_read_name
    jsr abi_match_nil
    bne .bad
.initial:
    lda #0
    sta asm_number_low
    sta asm_number_high
    ldx emit_local_count
    jmp abi_save_local_initial
.bad:
    jmp abi_bad

!zone abi_assign_pointer
abi_assign_pointer:
    jsr abi_read_name
    jsr abi_find_arg
    bcc .bad
    jsr abi_find_local
    bcs .unit
    lda abi_local_types,x
    and #signature_pointer
    beq .bad
    lda abi_local_types,x
    sta .kind
    txa
    ora #local_stack_tag
    bne .operand
.unit:
    jsr abi_find_owned_name
    jsr abi_owned_pointer_type
    sta .kind
    txa
    tay
    lda var_kinds,x
    and #var_reu|var_external|var_array|var_pointer
    cmp #var_pointer
    bne .bad
    tya
.operand:
    sta .destination
    jsr asm_space
    cmp #','
    beq +
.bad:
    jmp abi_bad_owned
+   jsr asm_step
    jsr asm_space
    cmp #'@'
    bne .nil
    jsr asm_step
    jsr abi_read_name
    jsr abi_address_owned
    cmp .kind
    bne .bad
    lda abi_reference_slot
    and #$20
    bne .checked
    lda abi_owned_address_lo
    ldy abi_owned_address_hi
    jmp .constant
.nil:
    jsr abi_read_name
    jsr abi_match_nil
    bne .bad
    ldy #0
.constant:
    jsr abi_emit_constant_handle
    jmp .store
.checked:
    jsr abi_element_handle
    lda #$e0                     ; CPX #0 / BEQ past STA and STX or the frame store
    jsr asm_put
    lda #0
    jsr asm_put
    lda #$f0
    jsr asm_put
    lda #6
    bit .destination
    bpl +
    lda #18
+   jsr asm_put
.store:
    lda .destination
    bmi .frame
    clc
    adc #1
    ldy #type_word
    sty emit_type
    ldy scratch_offset
    jsr store_variable
    sty scratch_offset
    rts
.frame:
    and #max_routine_locals-1
    sta abi_store_id
    lda #type_word
    jmp abi_store_local_value
; The swapped tool's REU image is immutable. The Pascal frame lane
; is idle during assembly emission.
.destination = body_local_initials+$10
.kind = .destination+1

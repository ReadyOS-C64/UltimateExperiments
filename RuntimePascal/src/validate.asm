; Verify canonical offsets before installing a live generation. Candidate
; pages are adjacent in either object scratch or spare execution RAM.
!zone validate_object
validate_object:
    lda #>object
    sta object_code_page
validate_code_at:
    lda magic
    cmp #'R'
    beq +
    sec
    rts
+
    lda magic+1
    cmp #'P'
    beq +
    sec
    rts
+
    lda magic+2
    cmp #6
    bcc .header_bad
    cmp #object_latest+1
    bcs .header_bad
    lda #0
    sta image_page
    +extended_object
    beq .extended
    lda m_size
    cmp #5
    bcs .size
    cmp #3
    bcc .header_bad
    ldy magic+2
    cpy #object_procedure
    bcs .size
.header_bad:
    sec
    rts
.extended:
    inc image_page
    lda m_size
.size:
    ldx image_page
    ldy magic+2
    cpy #object_array_initial
    bcc +
    jsr array_payload_start
    bcs .bad
+
    sec
    sbc #3
    sta last_rts
    txa
    sbc #0
    bcc .bad
    sta last_rts+1
    ldy #0
    lda object_code_page
    clc
    adc last_rts+1
    sta ptr+1
    lda last_rts
    sta ptr
    lda (ptr),y
    cmp #$60
    bne .bad
    iny
    lda (ptr),y
    iny
    ora (ptr),y
    bne .bad
    jsr load_relocations
    bcs .bad
    jsr validate_exports
    bcc .start
.bad:
    sec
    rts
.start:
    ldx #0
    stx next_operand+1
    stx next_operand
.next:
    cpx relocation_end
    bne +
    clc
    rts
+   lda reloc_work+1,x
    asl
    asl                          ; relocation bit 6 becomes the page
    lda #0
    rol
    sta operand_page
    ; Compare the complete operand offset with the preceding end.
    ; reserve_operand also bounds its end by the last RTS before any read.
    lda reloc_work,x
    sta ptr
    cmp next_operand
    lda operand_page
    sbc next_operand+1
    bcc .bad
    lda operand_page
    clc
    adc object_code_page
    sta ptr+1
    lda reloc_work+1,x
    and #$ff-rel_second_page
    cmp #rel_image_word
    bcc +
    jmp .image_relocation
+   ; Legacy records all have an opcode before their operand.
    lda ptr
    ora operand_page
    beq .bad
    lda ptr+1
    sec
    sbc #1
    sta .read_opcode+2
    lda #2
    jsr reserve_operand
    bcs .bad
    ldy ptr
.read_opcode:
    lda object-1,y
    sta opcode
    ldy #0
    lda (ptr),y
    sta canonical_low
    iny
    lda (ptr),y
    sta canonical_high
    lda reloc_work+1,x
    and #$ff-rel_second_page
    bne +
    jmp .scratch
+
    cmp #rel_local_call
    beq .call
    cmp #rel_jump
    bne +
    jmp .jump
+
    tay
    lda canonical_high
    beq +
    jmp .invalid
+
    tya
    cmp #rel_near_var
    bne +
    jmp .near_var
+
    cmp #rel_word_inc
    bne +
    jmp .word_inc
+
    cmp #rel_multiply
    bcc .ordinary
    cmp #rel_stack_guard
    beq .stack
    cmp #rel_modulo+1
    bcc +
    jmp .invalid
+
    cmp #rel_multiply
    beq .multiply
    lda #object_division
    bne .arithmetic
.multiply:
    lda #object_multiply
    bne .arithmetic
.stack:
    lda #object_routine_locals
.arithmetic:
    cmp magic+2
    bcc +
    bne .invalid
+
    lda canonical_low
    bne .invalid
    lda opcode
    cmp #$20
    beq .early_advance
    bne .invalid
.ordinary:
    cmp #rel_far_read
    bcc .import
    cmp #rel_far_word_inc+1
    bcs .invalid
    cmp #rel_far_byte_inc
    bcc .far_jump
    lda magic+2
    cmp #object_far_increment
    bcc .invalid
.far_jump:
    jmp .far_var
.import:
    cmp m_imports
    bcc +
    bne .invalid
+   lda canonical_low
    bne .invalid
    lda opcode
    cmp #$20
    bne .invalid
    beq .early_advance
.call:
    lda opcode
    cmp #$20
    bne .invalid
    jsr check_entry_target
    bcs .invalid
    lda canonical_low
    ora canonical_high
    beq .early_advance
    jsr target_predecessor
    cmp #$60
    beq .early_advance
    bne .invalid
.jump:
    lda opcode
    cmp #$4c
    bne .invalid
    jsr check_target
    bcc .early_advance
    lda canonical_high
    cmp last_rts+1
    bne .invalid
    lda canonical_low
    cmp last_rts
    beq .early_advance
.invalid:
    sec
    rts
.early_advance:
    jmp .advance
.scratch:
    lda canonical_low
    sec
    sbc last_rts
    tay
    lda canonical_high
    sbc last_rts+1
    bne .invalid
    dey
    cpy #2
    bcs .invalid
    lda opcode
    cmp #$8d                     ; STA abs
    beq .middle_advance
    cmp #$8e                     ; STX abs
    beq .middle_advance
    cmp #$6d                     ; ADC abs
    beq .middle_advance
    cmp #$ed                     ; SBC abs
    beq .check_subtraction
    cmp #$cd                     ; CMP abs
    beq .middle_advance
    cmp #$ec                     ; CPX abs
    beq .middle_advance
    bne .invalid
.near_var:
    lda canonical_low
    cmp #state_width
    bcs .invalid
    lda magic+2
    cmp #object_raw_near
    bcs .middle_advance
    ldy opcode
    tya
    and #$df                     ; LDA / STA and LDX / STX absolute
    cmp #$8d
    beq .middle_advance
    cmp #$8e
    beq .middle_advance
    tya
    cmp #$6d                     ; ADC abs
    beq .middle_advance
    cmp #$ed                     ; SBC abs
    beq .check_subtraction
    cmp #$ee                     ; INC abs
    beq .middle_advance
    cmp #$cd                     ; CMP abs
    beq .check_counted
    cmp #$ec                     ; CPX abs
    bne .invalid
.check_counted:
    lda magic+2
    cmp #object_counted
    bcc .invalid
.middle_advance:
    jmp .advance
.check_subtraction:
    lda magic+2
    cmp #object_subtraction
    bcs .middle_advance
    bcc .late_bad
.word_inc:
    lda magic+2
    cmp #7
    bcc .late_bad
    lda opcode
    cmp #$ee
    bne .late_bad
    jsr check_state_slot
    bcs .late_bad
    lda #7
    jsr reserve_operand
    bcs .late_bad
    ldy #2
    lda (ptr),y
    cmp #$d0
    bne .late_bad
    iny
    lda (ptr),y
    cmp #3
    bne .late_bad
    iny
    lda (ptr),y
    cmp #$ee
    bne .late_bad
    iny
    lda (ptr),y
    iny
    ora (ptr),y
    beq .advance
    bne .late_bad
.far_var:
    lda operand_page
    bne +
    lda ptr
    cmp #3
    bcc .late_bad
+   jsr check_state_slot
    bcs .late_bad
    lda opcode
    cmp #$20
    bne .late_bad
    ; Far accesses also verify the two bytes of the preceding LDY.
    lda ptr
    sec
    sbc #3
    sta aux
    lda ptr+1
    sbc #0
    sta aux+1
    ldy #1
    lda (aux),y
    bne .late_bad
    dey
    lda (aux),y
    cmp #$a0
    beq .advance
.late_bad:
    sec
    rts
.advance:
    inx
    inx
    jmp .next

.image_relocation:
    tay
    lda magic+2
    cmp #object_image_relocation
    bcc .late_bad
    cpy #rel_image_word
    beq .image_word
    cpy #rel_image_high
    bne .late_bad
    lda #1
    jsr reserve_operand
    bcs .late_bad
    ldy #0
    lda (ptr),y
    cmp last_rts+1
    bcc .advance
    beq .advance
    bne .late_bad
.image_word:
    lda #2
    jsr reserve_operand
    bcs .late_bad
    ldy #0
    lda (ptr),y
    sta canonical_low
    iny
    lda (ptr),y
    sta canonical_high
    jsr check_entry_target
    bcc .advance
    bcs .late_bad

; Reserve the operand bytes up to, and excluding, the final RTS.
reserve_operand:
    clc
    adc ptr
    sta next_operand
    lda operand_page
    adc #0
    sta next_operand+1
    cmp last_rts+1
    bne +
    lda last_rts
    cmp next_operand
    bcc .past
.fits:
    clc
    rts
+   bcc .fits
.past:
    sec
    rts

check_state_slot:
    lda canonical_low
    cmp #state_width
    bcs .done
    lsr
.done:
    rts

; Carry clear if the target is before the final RTS.
check_target:
    lda canonical_high
    cmp last_rts+1
    bne +
    lda canonical_low
    cmp last_rts
+   rts

!zone check_entry_target
check_entry_target:
    jsr check_target
    bcc .done
    bne .done
    lda magic+2
    cmp #object_procedure
    bcc .bad
    clc
.done:
    rts
.bad:
    sec
    rts

target_predecessor:
    lda canonical_low
    sec
    sbc #1
    sta ptr
    lda canonical_high
    sbc #0
    clc
    adc object_code_page
    sta ptr+1
    ldy #0
    lda (ptr),y
    rts

!zone validate_exports
validate_exports:
    lda m_exports
    beq .bad_count
    cmp #max_exports+1
    bcc .count_ok
.bad_count:
    sec
    rts
.count_ok:
    sta export_checks
    lda #0
    ldy image_page
    beq +
    lda m_entry_pages
+   sta export_pages
    lda #0
    sta next_entry
    sta next_entry+1
    tax
.next:
    lda exports,x
    beq .bad_signature
    lda exports+8,x
    jsr validate_export_signature
    bcs .bad_signature
    and #signature_type_mask
    cmp #type_byte
    beq +
    cmp #type_word
    beq +
    cmp #type_procedure
    bne .bad_signature
    lda magic+2
    cmp #object_procedure
    bcs +
.bad_signature:
    sec
    rts
+   lda exports+9,x
    sta canonical_low
    lsr export_pages
    lda #0
    rol
    sta canonical_high
    jsr check_target
    bcc .ordered
    bne .bad
    lda exports+8,x
    and #signature_type_mask
    cmp #type_procedure
    bne .bad
.ordered:
    lda canonical_high
    cmp next_entry+1
    bcc .bad
    bne +
    lda canonical_low
    cmp next_entry
    bcc .bad
+   cpx #0
    bne .boundary
    lda canonical_low
    ora canonical_high
    bne .bad
    beq .record
.boundary:
    jsr target_predecessor
    cmp #$60
    bne .bad
.record:
    lda canonical_low
    clc
    adc #1
    sta next_entry
    lda canonical_high
    adc #0
    sta next_entry+1
    txa
    clc
    adc #10
    tax
    dec export_checks
    beq +
    jmp .next
+   lda export_pages
    bne .bad
    clc
    rts
.bad:
    sec
    rts

; Bit 7 distinguishes a Boolean result from a byte. The array bits
; still describe a final array reference occupying two ABI words.
!zone validate_export_signature
validate_export_signature:
    tay
    and #boolean_type_flag
    beq .array
    cpy #signature_boolean_setter
    beq .boolean_setter
    lda magic+2
    cmp #object_boolean
    bcc .bad
    tya
    and #signature_type_mask
    cmp #type_byte
    bne .bad
    beq .array
.boolean_setter:
    lda magic+2
    cmp #object_boolean_state
    bcc .bad
    lda exports,x
    bpl .bad
    lda exports+1,x
    bpl .bad
    lda exports+2,x
    bmi .bad
    bpl .valid
.array:
    tya
    and #$ff-boolean_type_flag
    cmp #16
    bcc .valid
    and #signature_array|signature_pointer
    cmp #signature_pointer
    bne .aggregate
    tya
    and #signature_arity_mask
    beq .bad
    lda magic+2
    cmp #object_pointer_argument
    bcc .bad
    bcs .valid
.aggregate:
    lda magic+2
    cmp #object_array_abi
    bcc .bad
    tya
    and #$28
    cmp #signature_array|8
    bne .bad
    tya
    and #signature_string
    beq .valid
    tya
    and #signature_array_word
    bne .bad
    lda magic+2
    cmp #object_string_reference
    bcc .bad
.valid:
    tya
    clc
    rts
.bad:
    sec
    rts

image_page = validation_work
object_code_page = image_page+1
last_rts = object_code_page+1
next_operand = last_rts+2
operand_page = next_operand+2
opcode = operand_page+1
canonical_low = opcode+1
canonical_high = canonical_low+1
export_checks = canonical_high+1
export_pages = export_checks+1
next_entry = export_pages+1
validation_work_end = next_entry+2

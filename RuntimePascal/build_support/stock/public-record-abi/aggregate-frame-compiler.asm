; The bounded Parse veneer owns the CPU port and any syntax unwind.
* = record_frame_compiler_ram
!zone compile_frame_record_field
    cmp #bounded_parse_frame_record_read
    bcs .frame
    jmp record_arena_compiler_ram
.frame:
    ldx array_reference_id       ; The scoped Parse dispatch used X for the stack pointer.
    cmp #bounded_parse_frame_record_subscript
    bne .access
    bit actual_signature
    bvs .field
    jmp named_index_arguments
.field:
    jmp append_checked_frame_record_index
.access:
    cmp #bounded_parse_frame_record_store
    lda literal_type
    bcs .store
    cpx #local_stack_tag
    bcc .read
    ldy record_selected_aggregate
    bne .read
    jsr require_operand_type
    jmp stack_local_term
.read:
    jmp record_read_operand
.store:
    ldy record_selected_aggregate
    bne .store_indexed
    jmp compile_scalar_frame_record_store
.store_indexed:
    jmp record_store_statement

!ifdef transfer_record_publisher_bank {
; Parse borrows the warm standalone publisher's RAM beneath KERNAL.
!if * <> transfer_record_publisher_bank { !error "Publisher loan entry moved" }
    pha
    lda #>record_publisher_backup_reu
    jsr source_reu_setup
    inc dma_reu+2
    lda #>bounded_publisher_ram
    sta dma_c64+1
    lda #3
    sta dma_len+1
    pla
    jmp dma
}

!if * > asm_bounded_gate_rows { !error "Frame Record compiler overlaps the signature rows" }

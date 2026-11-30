!zone signed_worker
signed_worker:
!pseudopc asm_signed_worker_ram {
    jmp .lookup
    jmp .arguments
.found:
    lda externs+1,y
    rts
.lookup:
    ldy #(max_imports-1)*8
.next:
    cpy asm_implicit_floor
    bcc .ordinary
    txa
    cmp externs,y
    beq .found
    tya
    sec
    sbc #8
    tay
    bpl .next
.ordinary:
    txa
    cmp #typed_body_marker
    bcs .raw
    lsr
    bcs .raw
    lsr
    bcs .raw
    tay
    dey
    bmi .raw
    lda intern_key
    cmp #$60                    ; the discarded-body counting writer
    beq .staged
    lda asm_pass
    bne .raw                    ; sizing already interned the live signed aliases
.staged:
    lda asm_signed_valid,y
    beq .raw
    stx asm_staged_gate
    lda intern_key
    cmp #$60
    beq .discarded
    jsr .descriptor
    pha
    txa
    pha
    lda asm_implicit_floor
    lsr
    lsr
    lsr
    cmp extern_count
    beq .limit
    tax
    dex
    pla
    sta header_high+max_bodies,x
    pla
    sta header_low+max_bodies,x
    lda asm_signed_roots_low,y
    sta asm_record_rows+max_bodies,x
    lda asm_signed_roots_high,y
    sta asm_record_rows+2*max_bodies+max_imports,x
    txa
    asl
    asl
    asl
    sta asm_implicit_floor
    tay
    lda asm_staged_gate
    sta externs,y
    txa
    asl
    asl
    adc #typed_body_marker+4*max_bodies
    sta externs+1,y
    rts
.discarded:
    lda #asm_discarded_marker
    rts
.raw:
    txa
    rts
.limit:
    ldy #err_limit
    jmp asm_abi_error_at_import

!ifdef asm_value_worker_ram {
    !if hosted = 0 {
        ; Graph qualification happens after the declaration is closed.
        !fill qualified_declaration_open-*,0
        !byte 0
    }
}

; Read the signed registry descriptor and return the staged root index.
.descriptor:
    lda asm_staged_gate
    jsr compile_gate_descriptor
    pha
    txa
    cmp #$c0
    bcc .result
!ifdef public_record_result_abi {
    cmp #typed_record_value_result*16
    bcs .result
}
    and #15
    ora #pointer_result_record*16
.result:
    tax
    lda asm_staged_gate
    lsr
    lsr
    tay
    dey
    pla
    rts

.arguments:
    cmp #asm_discarded_marker
    beq .discarded_arguments
    cmp #typed_body_marker
    bcc .registry
    jsr compile_gate_descriptor
    pha
    lda asm_record_rows,y
    sta abi_record_roots
    lda asm_record_rows+max_bodies+max_imports,y
    jmp .last_root
.registry:
    jmp compile_gate_descriptor
.discarded_arguments:
    jsr .descriptor
    pha
    lda asm_signed_roots_low,y
    sta abi_record_roots
    lda asm_signed_roots_high,y
.last_root:
!ifdef native_assembly_record_results {
    sta asm_call_result_roots
}
    asl
    asl
    asl
    asl
    sta abi_third_root
    pla
    rts

    !if * > asm_signed_worker_ram+$100 { !error "signed lookup exceeds its Parse helper page" }
}
signed_worker_end:

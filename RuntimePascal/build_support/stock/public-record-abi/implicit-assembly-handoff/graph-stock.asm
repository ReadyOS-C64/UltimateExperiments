!source "discover-signed-gates.asm"

!fill asm_graph_find_routine-*,0
!zone asm_graph_find_routine
    lda #<exports
    sta ptr
    lda #>exports
    sta ptr+1
    lda #10
    sta macro_graph_stride
    ldx #0
.next:
    cpx body_count
    beq .missing
    cpx m_exports
    bne .compare_name
    txa
    asl
    asl
    asl
    clc
    adc #<private_names
    sta ptr
    lda #>private_names
    adc #0
    sta ptr+1
    lda #8
    sta macro_graph_stride
.compare_name:
    stx macro_graph_id
    ldy #0
-   lda (ptr),y
    cmp macro_name,y
    bne .advance
    iny
    cpy #8
    bne -
    ldx macro_graph_id
    clc
    rts
.advance:
    lda ptr
    clc
    adc macro_graph_stride
    sta ptr
    bcc +
    inc ptr+1
+   ldx macro_graph_id
    inx
    bne .next
.missing:
    sec
    rts



!fill macro_graph_scan_addresses-*,0
!zone macro_graph_scan_addresses
    jsr macro_read
.scan:
    cmp #0
    beq .line_end
    cmp #13
    beq .line_end
    cmp #10
    beq .line_end
    cmp #';'
    beq .line_end
    cmp #39
    beq .character
    cmp #'&'
    bne .step
    jsr macro_step
    jsr macro_read_name
    jsr asm_graph_find_routine
    bcs .bad
    lda slot_bits,x
    ldx macro_body
    ora macro_graph_addresses,x
    sta macro_graph_addresses,x
    jmp macro_graph_scan_addresses
.character:
    jsr macro_step
    cmp #0
    beq .line_end
    cmp #13
    beq .line_end
    cmp #10
    beq .line_end
    jsr macro_step
    cmp #39
    bne .scan
.step:
    jsr macro_step
    jmp .scan
.line_end:
    jmp macro_skip_line
.bad:
    jmp macro_syntax

!fill macro_graph_word_directive-*,0
!zone macro_graph_word_directive
    ldx #0
    lda macro_name
    cmp #'b'
    beq .match
    ldx #8
.match:
    ldy #0
-   lda macro_name,y
    cmp .names,x
    bne .check
    inx
    iny
    cpy #8
    bne -
    cpx #8
    beq .skip
    jmp macro_graph_scan_addresses
.check:
    ldx macro_body
    lda body_types,x
    bne .skip
    jmp macro_syntax
.skip:
    jmp macro_skip_line
.names: !text "byte",0,0,0,0,"word",0,0,0,0

!fill macro_graph_keep-*,0
!zone macro_graph_keep
    ldx #7
-   lda macro_name,x
    cmp macro_graph_keep_name,x
    bne .done
    dex
    bpl -
    jsr macro_read_name
    jsr asm_graph_find_routine
    bcc +
    jmp macro_syntax
+   lda slot_bits,x
    ora macro_graph_roots
    sta macro_graph_roots
    jmp macro_finish_line
.done:
    jmp macro_skip_line


; Keep the first occurrence of each gate. Expanded source offsets
; use the same virtual pages as the native error map.
!fill asm_graph_note_source-*,0
    lda macro_line_start
    sta asm_external_site_low,x
    lda macro_line_start+1
    eor #>source
    sta asm_external_site_high,x
    inc asm_external_gate_count
    sec
    rts

!fill macro_graph_close-*,0
!zone macro_graph_close
    ldx m_exports
    lda slot_bits,x
    sec
    sbc #1
    ora macro_graph_roots
    sta macro_graph_roots
.repeat:
    sta macro_graph_stride
    ldx #0
.next:
    lda slot_bits,x
    and macro_graph_roots
    beq .skip
    lda macro_graph_addresses,x
    ora body_calls,x
    ora macro_graph_roots
    sta macro_graph_roots
.skip:
    inx
    cpx body_count
    bcc .next
    lda macro_graph_roots
    cmp macro_graph_stride
    bne .repeat
    rts

!ifdef asm_graph_qualify {
    !fill asm_graph_qualify_gates-*,0
    !source "qualify-graph.asm"
}
!ifdef asm_graph_qualify_readyos {
    !fill asm_graph_stage_qualifier-*,0
    !source "native-qualifier-seal.asm"
    !source "readyos-qualifier-bootstrap.asm"
}

!ifdef asm_signed_aliases {
    ; The Layout loan remains active while the auxiliary pages return.
    !fill asm_graph_return_tail-*,0
    lda #>(asm_macro_library_reu+asm_graph_end-asm_graph_ram)
    ldy #>asm_graph_end
    jsr macro_page_dma
    !ifndef asm_value_worker_ram {
        inc dma_len+1
    }
    lda #$91
    jmp dma
}
!fill macro_graph_call_name-*,0
!text "call","prep","keep",0,0,0,0
!ifdef asm_signed_aliases {
    !fill asm_graph_end-*,0
    !source "signed-lookup-worker.asm"
    !ifndef asm_value_worker_ram {
        !fill asm_graph_field_seed-*,0
        !source "borrowed-field-worker.asm"
    }
    !fill asm_graph_packet_end-2-*,0
}
!if * <> asm_graph_packet_end-2 { !error "graph packet must leave room for both seal bytes" }

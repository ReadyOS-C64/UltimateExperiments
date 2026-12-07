; Install the bounded worker below KERNAL while the Macro overlay
; remains resident. The boot archive holds the decoded worker.
* = asm_owned_ram+$100
!zone asm_bounded_checkout
!ifdef stock_cache_enabled {
    asm_bound_checkout_ram = asm_bounded_worker_ram
    asm_value_head_pages = >(asm_value_packet_end-asm_value_packet_ram)
    asm_bound_packet_pages = >(asm_bounded_stock_end-asm_bound_checkout_ram)
!if (<asm_bound_checkout_ram) | (<asm_bounded_stock_end) {
    !error "decoded bounded stock must occupy whole pages"
}
!if hosted {
    !if stock_rpavh_pages <> asm_value_head_pages+asm_bound_packet_pages {
        !error "ReadyOS bounded stock differs from its linked archive span"
    }
    lda #stock_rpavh_page+asm_value_head_pages
} else {
    !if stock_rpavs_pages <> asm_value_head_pages+asm_bound_packet_pages {
        !error "standalone bounded stock differs from its linked archive span"
    }
    lda #stock_rpavs_page+asm_value_head_pages
}
    jsr source_reu_setup
    lda stock_cache_bank
    sta dma_reu+2
    lda #>asm_bound_checkout_ram
    sta dma_c64+1
    lda #asm_bound_packet_pages
    sta dma_len+1
    lda #$91
    jsr dma
} else {
    asm_bound_checkout_ram = asm_bounded_stock_stage
    lda #<asm_bounded_stock_stage
    sta .write+1
    lda #>asm_bounded_stock_stage
    sta .write+2
.read:
    jsr $ffcf
.write:
    sta asm_bounded_stock_stage
    jsr $ffb7
    tay
    inc .write+1
    bne .status
    inc .write+2
    lda .write+2
    cmp #>asm_bounded_stock_end
    beq .extent
.status:
    tya
    beq .read
    bne .io
.extent:
    cpy #$40
    bne .io
    jsr .close
}
    php
    sei
    lda $01
    pha
    and #$fd
    sta $01
    lda asm_bounded_stock_end-2
    cmp #<asm_bounded_stock_seal
    bne .damaged
    lda asm_bounded_stock_end-1
    cmp #>asm_bounded_stock_seal
    bne .damaged
    lda #<asm_bound_checkout_ram
    sta dma_c64
    lda #>asm_bound_checkout_ram
    sta dma_c64+1
    ldx #>asm_bounded_stock_end
    jsr checksum_through_page
    bne .damaged
!ifndef stock_cache_enabled {
    jsr unpack_staged_block
}
    pla
    sta $01
    plp
!ifdef asm_constant_lookup_ram {
    ldy #asm_constant_lookup_bytes-1
-   lda asm_constant_lookup_wire,y
    sta asm_constant_lookup_ram,y
    dey
    bpl -
    !ifdef asm_banked_constant_lookup {
        ldy #asm_constant_gate_bytes-1
-       lda asm_constant_gate_wire,y
        sta asm_constant_lookup_gate,y
        dey
        bpl -
    }
}
    pla
    sta record_import_field_floor
    jmp asm_graph_return_tail
.damaged:
    pla
    sta $01
    plp
    lda #err_reu
    bne .fail
!ifndef stock_cache_enabled {
.io:
    jsr .close
    lda #err_source_io
}
.fail:
    tax
    pla
    sta record_import_field_floor
    txa
    jmp asm_graph_abort
!ifndef stock_cache_enabled {
.close:
    jsr $ffcc
    lda #lf_source
    jmp $ffc3
}

!ifdef asm_constant_lookup_ram {
    !fill asm_constant_lookup_wire-*,0
    !pseudopc asm_constant_lookup_ram {
        !zone asm_constant_lookup
        ldy #0
.row:
        tya
        lsr
        lsr
        lsr
        cmp declaration_count
        bcs .miss
        ldx #0
.compare:
        lda asm_name,x
        cmp declaration_names,y
        bne .skip
        iny
        inx
        cpx #8
        bne .compare
        tya
        lsr
        lsr
        lsr
        tax
        dex
        lda declaration_types,x
        asl
        beq .constant
.miss:
        sec
        rts
.constant:
        ror
        rts
.skip:
        tya
        ora #7
        tay
        iny
        bne .row
        sec
        rts
        asm_constant_lookup_bytes = *-asm_constant_lookup_ram
        !ifdef asm_banked_constant_lookup {
            !if * > asm_bounded_stock_end {
                !error "Assembly constant lookup crosses the bounded worker's RAM loan"
            }
        } else {
            !if asm_constant_lookup_ram < asm_opcode_ram+asm_opcode_size | * > asm_macro_map_ram {
                !error "Assembly constant lookup crosses live opcode or macro code"
            }
        }
    }
    !ifdef asm_banked_constant_lookup {
asm_constant_gate_wire:
        !pseudopc asm_constant_lookup_gate {
            dec $01
            jsr asm_constant_lookup_ram
            inc $01
            rts
            asm_constant_gate_bytes = *-asm_constant_lookup_gate
            !if asm_constant_lookup_gate < asm_opcode_ram+asm_opcode_size | * <> asm_macro_map_ram {
                !error "Assembly constant gate crosses live opcode or macro code"
            }
        }
    }
}
!if * > asm_value_packet_end-2 { !error "Assembly worker installer exceeds its checked page" }

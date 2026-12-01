; Checked 64 KiB REU leases for independent applications.
!source "applib/rp_app.inc"

!ifndef rp_reu_slots { rp_reu_slots = 16 }
!if (rp_reu_slots < 1) | (rp_reu_slots > 32) { !error "REU slot count must be 1 to 32" }

rp_reu_no_device = 1
rp_reu_bad_context = 2
rp_reu_bad_slot = 3
rp_reu_full = 4
rp_reu_not_claimed = 5
rp_reu_bad_span = 6

rp_reu_free_bank = $ff
rp_reu_exec = $df01
rp_reu_first_register = $df02
rp_reu_irq_mask = $df09
rp_reu_address_control = $df0a
rp_reu_stash_command = $90
rp_reu_fetch_command = $91

!macro rp_reu_lock {
    php
    sei
    cld
    jsr rp_reu_lock_port
}

rp_reu_lock_port:
    lda $00
    sta rp_reu_saved_ddr
    lda $01
    sta rp_reu_saved_port
    +rp_app_map
    rts

!zone reu_init
rp_reu_init:
    +rp_reu_lock
    !if rp_app_hosted {
        jsr rp_reu_verify_host
    } else {
        lda rp_reu_initialized
        bne .ready
        jsr rp_reu_probe
    }
    bcs .error
.ready:
    lda #1
    sta rp_reu_initialized
    lda #0
    jmp rp_reu_success
.error:
    jmp rp_reu_failure

; A is the logical slot. Claim is idempotent and returns its bank in A.
!zone reu_claim
rp_reu_claim:
    tax
    +rp_reu_lock
    jsr rp_reu_check_slot
    bcs .error
    cmp #rp_reu_free_bank
    bne .done
    !if rp_app_hosted {
        jsr rp_reu_claim_host
    } else {
        jsr rp_reu_claim_local
    }
    bcs .error
    ldx rp_reu_slot
    sta rp_reu_slot_banks,x
.done:
    jmp rp_reu_success
.error:
    jmp rp_reu_failure

!zone reu_release
rp_reu_release:
    tax
    +rp_reu_lock
    jsr rp_reu_check_owned
    bcs .error
    !if rp_app_hosted {
        jsr rp_reu_release_host
        bcs .error
    }
    ldx rp_reu_slot
    lda #rp_reu_free_bank
    sta rp_reu_slot_banks,x
    lda #0
    jmp rp_reu_success
.error:
    jmp rp_reu_failure

; A is the logical slot. No hardware registers are touched by this lookup.
!zone reu_bank
rp_reu_bank:
    tax
    jmp rp_reu_check_owned

!zone reu_transfer
rp_reu_fetch:
    ldy #rp_reu_fetch_command
    bne rp_reu_transfer
rp_reu_stash:
    ldy #rp_reu_stash_command
rp_reu_transfer:
    tax
    +rp_reu_lock
    sty rp_reu_command
    jsr rp_reu_check_owned
    bcc .owned
.error:
    jmp rp_reu_failure
.owned:
    sta rp_reu_dma_bank
    lda #0
    sta rp_reu_base_page
    jmp .span
!if rp_app_hosted {
rp_reu_tail_fetch:
    ldy #rp_reu_fetch_command
    bne rp_reu_tail_transfer
rp_reu_tail_stash:
    ldy #rp_reu_stash_command
rp_reu_tail_transfer:
    +rp_reu_lock
    sty rp_reu_command
    jsr rp_reu_context
    bcs .error
    lda rp_reu_snapshot_bank
    sta rp_reu_dma_bank
    lda #>rp_os_snapshot_tail
    sta rp_reu_base_page
}
.span:
    lda rp_reu_length
    ora rp_reu_length+1
    beq .span_error

    ; Check inclusive last byte so a transfer may end exactly at $ffff.
    lda rp_reu_length
    sec
    sbc #1
    sta rp_reu_span
    lda rp_reu_length+1
    sbc #0
    sta rp_reu_span+1
    lda rp_reu_offset
    clc
    adc rp_reu_span
    lda rp_reu_offset+1
    adc rp_reu_span+1
    bcs .span_error
    adc rp_reu_base_page
    bcs .span_error

    ; CPU addresses cover screen and app RAM, through the BASIC shadow.
    ; Keep the return stack, I/O, and the hosted resident shim out of reach.
    lda rp_reu_addr+1
    cmp #2
    bcc .span_error
    lda rp_reu_addr
    clc
    adc rp_reu_span
    lda rp_reu_addr+1
    adc rp_reu_span+1
    bcs .span_error
    !if rp_app_hosted {
        cmp #>rp_os_app_end
    } else {
        cmp #$d0
    }
    bcs .span_error

    lda rp_reu_addr
    sta rp_reu_dma_addr
    lda rp_reu_addr+1
    sta rp_reu_dma_addr+1
    lda rp_reu_offset
    sta rp_reu_dma_offset
    lda rp_reu_offset+1
    clc
    adc rp_reu_base_page
    sta rp_reu_dma_offset+1
    lda rp_reu_length
    sta rp_reu_dma_length
    lda rp_reu_length+1
    sta rp_reu_dma_length+1
    lda rp_reu_command
    jsr rp_reu_dma
    lda #0
    jmp rp_reu_success
.span_error:
    lda #rp_reu_bad_span
    jmp rp_reu_failure

!zone reu_check_slot
rp_reu_check_owned:
    jsr rp_reu_check_slot
    bcs .done
    cmp #rp_reu_free_bank
    bne .valid
    lda #rp_reu_not_claimed
    sec
.done:
    rts
rp_reu_check_slot:
    cpx #rp_reu_slots
    bcs .invalid
    jsr rp_reu_context
    bcs .done
    stx rp_reu_slot
    lda rp_reu_slot_banks,x
.valid:
    clc
    rts
.invalid:
    lda #rp_reu_bad_slot
    sec
    rts
rp_reu_context:
    lda rp_reu_initialized
    beq .context
    !if rp_app_hosted {
        lda rp_os_token
        cmp rp_reu_token
        bne .context
    }
    clc
    rts
.context:
    lda #rp_reu_bad_context
    sec
    rts

rp_reu_success:
    tax
    jsr rp_reu_unlock
    txa
    plp
    clc
    rts
rp_reu_failure:
    tax
    jsr rp_reu_unlock
    txa
    plp
    sec
    rts
rp_reu_unlock:
    lda rp_reu_saved_port
    sta $01
    lda rp_reu_saved_ddr
    sta $00
    rts

rp_reu_dma:
    pha
    ldx #6
-
    lda rp_reu_dma_addr,x
    sta rp_reu_first_register,x
    dex
    bpl -
    lda #0
    sta rp_reu_irq_mask
    sta rp_reu_address_control
    pla
    sta rp_reu_exec
    rts

; Internal single-block operations share the active bank and offset. X is
; the byte count, and the block starts at rp_reu_scratch.
rp_reu_read_scratch:
    lda #rp_reu_fetch_command
    bne rp_reu_dma_scratch
rp_reu_write_scratch:
    lda #rp_reu_stash_command
rp_reu_dma_scratch:
    pha
    lda #<rp_reu_scratch
    sta rp_reu_dma_addr
    lda #>rp_reu_scratch
    sta rp_reu_dma_addr+1
    stx rp_reu_dma_length
    lda #0
    sta rp_reu_dma_length+1
    pla
    jmp rp_reu_dma

!if rp_app_hosted {
    !source "applib/rp_reu_readyos.asm"
} else {
    !source "applib/rp_reu_standalone.asm"
}

rp_reu_addr: !word 0
rp_reu_offset: !word 0
rp_reu_length: !word 0

rp_reu_dma_addr: !word 0
rp_reu_dma_offset: !word 0
rp_reu_dma_bank: !byte 0
rp_reu_dma_length: !word 0

rp_reu_saved_ddr: !byte 0
rp_reu_saved_port: !byte 0
rp_reu_initialized: !byte 0
rp_reu_slot: !byte 0
rp_reu_command: !byte 0
rp_reu_base_page: !byte 0
rp_reu_span: !word 0
rp_reu_slot_banks: !fill rp_reu_slots,rp_reu_free_bank

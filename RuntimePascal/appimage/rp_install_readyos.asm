; Optional ReadyOS Precog 0.5 snapshot installer for rp_appimage.asm.
; A selects an existing launcher token, or use the catalog filename entry.
; REU input requires an app-owned staging bank. A CPU-input build defines
; rp_image_installer before the writer and uses a separate control buffer.
; A free bank receives the new snapshot before the token moves to it.

!source "applib/rp_app.inc"
!source "appimage/rp_install_layout.inc"

!ifdef rp_image_cpu_object {
    !if (<rp_image_control_buffer) | (rp_image_control_buffer = rp_image_buffer) | (rp_image_control_buffer = rp_image_cpu_object) | (rp_image_control_buffer = rp_image_cpu_object+$100) { !error "Installer control buffer must be a separate page" }
} else {
    rp_image_control_buffer = rp_image_buffer
}

rp_image_token_status = $b840
rp_image_bank_snapshot = 1
rp_image_resource_owned = 6
rp_image_bank_owned = 3
rp_image_record_size = 16
rp_image_record_count = 64
rp_image_token_valid = 1
rp_image_token_resumable = 7

!macro rp_image_return_on_dma_failure {
    bcc +
    rts
+
}

; The table base may have a nonzero low byte.
!macro rp_image_index_control .table, .index {
    lda .index
    clc
    adc #<.table
    sta rp_image_control_offset
    lda #>.table
    adc #0
    sta rp_image_control_offset+1
}

!zone rp_image_install
rp_image_install:
    php
    ldy #0
    beq .enter

; An existing catalog filename selects its slot. A new name appends a
; session-local catalog row after the image has been staged successfully.
rp_image_install_named:
    php
    ldy #1
.enter:
    sei
    cld
    sty .named
    sta rp_image_target_token
    lda #0
    sta rp_image_new_slot
    jsr rp_image_validate_extent
    bcs .failed
    lda rp_image_format
    bne .slot_error
    jsr rp_image_probe_reu
    bcs .failed
    jsr rp_image_check_catalog
    bcs .failed
    jsr rp_image_check_owner
    bcs .failed
    lda .named
    beq .replace
    jsr rp_image_find_slot
    bcs .failed
    lda rp_image_new_slot
    bne .first_install
.replace:
    jsr rp_image_check_target
    jmp .checked
.first_install:
    jsr rp_image_prepare_new_target
.checked:
    bcs .failed
    jsr rp_image_find_snapshot
    bcs .failed
    jsr rp_image_zero_snapshot
    bne .rollback_bank
    jsr rp_image_stage_snapshot
    bcs .rollback_bank
    jsr rp_image_commit_snapshot
    bcs .rollback_bank
    lda rp_image_new_slot
    bne .complete
    lda rp_image_old_bank
    jsr rp_image_type_address
    jsr rp_image_store_control_byte
.complete:
    lda #0
    plp
    clc
    rts
.rollback_bank:
    pha
    lda rp_image_new_bank
    jsr rp_image_type_address
    jsr rp_image_store_control_byte
    pla
    bne .failed
.slot_error:
    lda #rp_image_err_slot
.failed:
    plp
    sec
    rts
.named: !byte 0

!zone rp_image_find_slot
.unknown:
    lda #rp_image_err_slot
    sec
    rts
rp_image_find_slot:
    jsr rp_image_validate_filename
    bcs .unknown
    lda rp_image_drive
    cmp #12
    bcs .unknown
    ldx rp_image_name_length
    cpx #rp_image_slot_filename_size
    bcs .unknown
-   dex
    lda rp_image_name,x
    and #$7f
    sta rp_image_name,x
    cpx #0
    bne -
    jsr rp_image_read_settings
    +rp_image_return_on_dma_failure
    lda #$ff
    sta .matched_index
    lda #<rp_image_slot_filenames
    sta rp_image_control_offset
    lda #>rp_image_slot_filenames
    sta rp_image_control_offset+1
    lda #0
    sta .index
.entry:
    lda #rp_image_slot_filename_size
    jsr rp_image_read_control
    bcs .done
    ldx rp_image_name_length
    lda rp_image_control_buffer,x
    bne .next
.compare:
    dex
    lda rp_image_control_buffer,x
    and #$7f
    cmp #'a'
    bcc +
    cmp #'z'+1
    bcs +
    and #$df
+   cmp rp_image_name,x
    bne .next
    cpx #0
    bne .compare
    lda .matched_index
    bpl .unknown
    lda .index
    sta .matched_index
.next:
    lda rp_image_control_offset
    clc
    adc #rp_image_slot_filename_size
    sta rp_image_control_offset
    bcc +
    inc rp_image_control_offset+1
+   inc .index
    lda .index
    cmp rp_image_catalog_used
    bcc .entry
    ldx .matched_index
    bmi .append
    cpx rp_image_owner
    beq .ambiguous_name
    stx rp_image_target_owner
    jsr rp_image_read_record
    bcs .done
    lda rp_image_record
    sta rp_image_target_token
    beq .unbound
    +rp_image_index_control rp_os_token_apps, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    bcs .done
    lda rp_image_control_buffer
    cmp rp_image_target_owner
    bne .ambiguous_name
    clc
.done:
    rts
.unbound:
    lda #rp_image_slot_unbound
    sta rp_image_new_slot
    clc
    rts
.append:
    lda rp_image_catalog_used
    sta rp_image_target_owner
    jsr rp_image_check_catalog_room
    bcs .done
    lda #rp_image_slot_append
    sta rp_image_new_slot
    jmp rp_image_read_record
.ambiguous_name:
    jmp .unknown
.index: !byte 0
.matched_index: !byte 0

!zone rp_image_check_owner
rp_image_check_owner:
    +rp_image_index_control rp_os_token_apps, rp_os_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #rp_image_record_count
    bcs .slot
    sta rp_image_owner
    rts
.slot:
    lda #rp_image_err_slot
    sec
    rts

!zone rp_image_check_target
rp_image_check_target:
    lda rp_image_target_token
    beq .slot
    cmp rp_os_token
    bne .token
.slot:
    lda #rp_image_err_slot
    sec
    rts
.token:
    +rp_image_index_control rp_image_token_status, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    sta rp_image_old_status
    and #rp_image_token_valid
    beq .slot
    +rp_image_index_control rp_os_map, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #$ff
    beq .slot
    cmp rp_os_control
    beq .slot
    bcc .slot
    sta rp_image_old_bank
    jsr rp_image_type_address
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #rp_image_bank_snapshot
    bne .slot
    +rp_image_index_control rp_os_token_apps, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #rp_image_record_count
    bcs .late_slot
    cmp rp_image_owner
    beq .late_slot
    sta rp_image_target_owner
    jsr rp_image_read_record
    +rp_image_return_on_dma_failure
    lda rp_image_record
    cmp rp_image_target_token
    bne .late_slot
    lda rp_image_record+1
    cmp rp_image_old_bank
    bne .late_slot
    jmp rp_image_check_source_and_resources
.late_slot:
    jmp .slot

rp_image_read_record:
    lda rp_image_target_owner
    jsr rp_image_app_address
    jsr rp_image_record_address
    lda #rp_image_record_size
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    ldx #rp_image_record_size-1
-   lda rp_image_control_buffer,x
    sta rp_image_record,x
    dex
    bpl -
    rts

!zone rp_image_check_source_and_resources
rp_image_check_source_and_resources:
    lda rp_image_record+5
    bne .resources
!ifndef rp_image_cpu_object {
    lda rp_image_bank
    jsr rp_image_type_address
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #rp_image_bank_owned
    bne .resources
}
    jmp rp_image_check_resources
.resources:
    lda #rp_image_err_resources
    sec
    rts

!zone rp_image_check_catalog
rp_image_check_catalog:
    +rp_check_shim .invalid
    lda #$00
    sta rp_image_control_offset
    lda #$b6
    sta rp_image_control_offset+1
    lda #5
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    ldx #4
.signature:
    lda rp_image_control_buffer,x
    cmp .magic,x
    bne .invalid
    dex
    bpl .signature
    clc
    rts
.invalid:
    lda #rp_image_err_slot
    sec
    rts
.magic: !byte $52,$43,$42,$35,5

!zone rp_image_check_resources
rp_image_check_resources:
    lda #<rp_os_resources
    sta rp_image_control_offset
    lda #>rp_os_resources
    sta rp_image_control_offset+1
    lda #rp_image_record_count
    sta rp_image_records_left
!ifndef rp_image_cpu_object {
    lda #0
    sta rp_image_owned_source
}
.next:
    lda #4
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp rp_image_target_owner
    beq .unsafe
!ifndef rp_image_cpu_object {
    cmp rp_image_owner
    bne .advance
    lda rp_image_control_buffer+2
    cmp #rp_image_resource_owned
    bne .advance
    lda rp_image_control_buffer+3
    cmp rp_image_bank
    bne .advance
    inc rp_image_owned_source
}
.advance:
    lda rp_image_control_offset
    clc
    adc #rp_image_record_size
    sta rp_image_control_offset
    bcc +
    inc rp_image_control_offset+1
+   dec rp_image_records_left
    bne .next
!ifndef rp_image_cpu_object {
    lda rp_image_owned_source
    cmp #1
    bne .unsafe
}
    clc
    rts
.unsafe:
    lda #rp_image_err_resources
    sec
    rts

!zone rp_image_find_snapshot
rp_image_find_snapshot:
    lda rp_os_control
    sta rp_image_new_bank
.next:
    inc rp_image_new_bank
    lda rp_image_new_bank
    cmp #$ff
    beq .full
    jsr rp_image_type_address
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    bne .next
    lda #rp_image_bank_snapshot
    jmp rp_image_store_control_byte
.full:
    lda #rp_image_err_space
    sec
    rts

; Fill the new physical bank, including the app-owned resume tail, before
; storing the payload. Length zero is the REU's explicit 64 KiB transfer.
!zone rp_image_zero_snapshot
rp_image_zero_snapshot:
    lda $df00
    lda #<rp_image_control_buffer
    sta $df02
    lda #>rp_image_control_buffer
    sta $df03
    lda #0
    sta rp_image_control_buffer
    sta $df04
    sta $df05
    sta $df07
    sta $df08
    sta $df09
    lda rp_image_new_bank
    sta $df06
    lda #$80                      ; fixed CPU address, advancing REU address
    sta $df0a
    lda #$90
    sta $df01
    lda $df00
    and #$40
    beq .failed
    lda #0
    rts
.failed:
    lda #rp_image_err_reu
    rts

!zone rp_image_stage_snapshot
rp_image_stage_snapshot:
    jsr rp_image_reset_cursor
    lda #0
    sta rp_image_destination
.next:
!ifdef rp_image_cpu_object {
    jsr rp_image_cpu_page
    tay
} else {
    jsr rp_image_fetch_page
    bcs .done
}
    lda #0
    sta $df04
    lda rp_image_destination
    sta $df05
    lda rp_image_new_bank
    sta $df06
    lda #$90
!ifdef rp_image_cpu_object {
    ldx #0
    jsr rp_image_dma_at
} else {
    jsr rp_image_dma
}
    cmp #1
    bcs .done
    inc rp_image_destination
    jsr rp_image_advance_page
    bne .next
.done:
    rts

!zone rp_image_commit_snapshot
rp_image_commit_snapshot:
    lda rp_image_new_slot
    cmp #rp_image_slot_append
    bne .replace
    jsr rp_image_write_catalog_text
    +rp_image_return_on_dma_failure
    lda #0
    ldx #rp_image_record_size-1
-   sta rp_image_control_buffer,x
    dex
    bpl -
    lda rp_image_drive
    sta rp_image_control_buffer+3
    lda #$ff
    sta rp_image_control_buffer+7
    bne .record
.replace:
    jsr rp_image_load_record
.record:
    lda rp_image_target_token
    sta rp_image_control_buffer
    lda rp_image_new_bank
    sta rp_image_control_buffer+1
    lda rp_image_control_buffer+2
    ora #1                        ; app record mirrors the token loaded flag
    sta rp_image_control_buffer+2
    lda rp_image_size
    sta rp_image_control_buffer+12
    lda rp_image_size+1
    sta rp_image_control_buffer+13
    jsr rp_image_write_record
    bcs .restore_record
    +rp_image_index_control rp_os_map, rp_image_target_token
    lda rp_image_new_bank
    jsr rp_image_store_control_byte
    bcs .restore_mapping
    lda rp_image_new_slot
    beq .publish_token
    lda rp_image_target_owner
    jsr .write_owner
    bcs .restore_owner_if_new
.publish_token:
    lda #rp_image_token_resumable
    jsr .write_status
    bcs .restore_status
    lda rp_image_new_slot
    cmp #rp_image_slot_append
    beq .publish_count
    clc
    rts
.publish_count:
    lda rp_image_catalog_count
    clc
    adc #1
    jsr rp_image_write_catalog_count
    bcc .done
    pha
    lda rp_image_catalog_count
    jsr rp_image_write_catalog_count
    pla
.restore_status:
    pha
    lda rp_image_old_status
    jsr .write_status
    pla
.restore_owner_if_new:
    pha
    lda rp_image_new_slot
    beq +
    lda #$ff
    jsr .write_owner
+   pla
.restore_mapping:
    pha
    +rp_image_index_control rp_os_map, rp_image_target_token
    lda rp_image_old_bank
    jsr rp_image_store_control_byte
    pla
.restore_record:
    pha
    jsr rp_image_load_record
    jsr rp_image_write_record
    pla
    sec
.done:
    rts
.write_status:
    pha
    +rp_image_index_control rp_image_token_status, rp_image_target_token
    pla
    jmp rp_image_store_control_byte
.write_owner:
    pha
    +rp_image_index_control rp_os_token_apps, rp_image_target_token
    pla
    jmp rp_image_store_control_byte

rp_image_load_record:
    ldx #rp_image_record_size-1
-   lda rp_image_record,x
    sta rp_image_control_buffer,x
    dex
    bpl -
    rts

rp_image_write_record:
    jsr rp_image_record_address
    lda #rp_image_record_size
    bne rp_image_write_control

rp_image_record_address:
    lda rp_image_record_offset
    sta rp_image_control_offset
    lda rp_image_record_offset+1
    sta rp_image_control_offset+1
    rts

; A is the catalog's app index in the 16-byte record table.
rp_image_app_address:
    pha
    asl
    asl
    asl
    asl
    sta rp_image_record_offset
    pla
    lsr
    lsr
    lsr
    lsr
    clc
    adc #>rp_os_apps
    sta rp_image_record_offset+1
    rts

; Set a bank-type table address and leave A=0 for releasing a bank.
rp_image_type_address:
    clc
    adc #<rp_os_types
    sta rp_image_control_offset
    lda #>rp_os_types
    adc #0
    sta rp_image_control_offset+1
    lda #0
    rts

rp_image_store_control_byte:
    sta rp_image_control_buffer
    lda #1
rp_image_write_control:
    ldy #$90
    bne rp_image_transfer_control
rp_image_read_control:
    ldy #$91
rp_image_transfer_control:
    sta rp_image_chunk
    lda rp_image_control_offset
    sta $df04
    lda rp_image_control_offset+1
    sta $df05
    lda rp_os_control
    sta $df06
    tya
    ldx #<rp_image_control_buffer
    ldy #>rp_image_control_buffer
    jsr rp_image_dma_at
    cmp #1
    rts

rp_image_target_token: !byte 0
rp_image_owner: !byte 0
rp_image_target_owner: !byte 0
rp_image_old_bank: !byte 0
rp_image_new_bank: !byte 0
rp_image_old_status: !byte 0
!ifndef rp_image_cpu_object {
rp_image_owned_source: !byte 0
}
rp_image_records_left: !byte 0
rp_image_destination: !byte 0
rp_image_control_offset: !word 0
rp_image_record_offset: !word 0
rp_image_record: !fill rp_image_record_size

!source "appimage/rp_install_catalog.asm"

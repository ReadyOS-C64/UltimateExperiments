; ReadyOS Precog 0.5 keeps launcher settings, text, and resume records
; in the global REU bank. Append only after staging a complete snapshot.
rp_image_catalog_settings = $b9d9
rp_image_slot_filenames = $bf00
rp_image_slot_filename_size = 13
rp_image_slot_labels = $e640
rp_image_slot_label_size = 32
rp_image_slot_descriptions = $ee40
rp_image_slot_description_size = 39
rp_image_catalog_files = $f800
rp_image_catalog_dma_info = $fcc0
rp_image_slot_unbound = 1
rp_image_slot_append = 2

!zone rp_image_read_settings
rp_image_read_settings:
    lda #<rp_image_catalog_settings
    sta rp_image_control_offset
    lda #>rp_image_catalog_settings
    sta rp_image_control_offset+1
    lda #5
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    ldx #2
-   lda rp_image_control_buffer,x
    cmp .settings_magic,x
    bne .bad
    dex
    bpl -
    lda rp_image_control_buffer+3
    cmp #2
    bcs .bad
    lda rp_image_control_buffer+4
    sta rp_image_catalog_count
    sec
    sbc rp_image_control_buffer+3
    beq .bad
    cmp #rp_image_record_count+1
    bcs .bad
    cmp rp_image_owner
    beq .bad
    bcc .bad
    sta rp_image_catalog_used
    clc
    rts
.bad:
    lda #rp_image_err_slot
    sec
    rts
.settings_magic: !byte $4c,$53,1

!zone rp_image_check_catalog_room
rp_image_check_catalog_room:
    lda rp_image_catalog_used
    cmp #rp_image_record_count
    bcs .full
    cmp #32                     ; DMA launcher builds have 32 catalog slots.
    bcc .ready
    lda #<rp_image_catalog_dma_info
    sta rp_image_control_offset
    lda #>rp_image_catalog_dma_info
    sta rp_image_control_offset+1
    lda #4
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    ldx #2
-   lda rp_image_control_buffer,x
    cmp .dma_magic,x
    bne .ready
    dex
    bpl -
    lda rp_image_control_buffer+3
    and #1
    beq .ready
.full:
    lda #rp_image_err_catalog_full
    sec
    rts
.ready:
    clc
    rts
.dma_magic: !byte $44,$4d,1

!zone rp_image_prepare_new_target
rp_image_prepare_new_target:
    ; An unloaded catalog entry has no token or physical snapshot.
    lda rp_image_record
    ora rp_image_record+1
    beq .untaken
    lda #rp_image_err_slot
    sec
    rts
.untaken:
    jsr rp_image_check_source_and_resources
    +rp_image_return_on_dma_failure
    lda #0
    sta rp_image_target_token
.next:
    inc rp_image_target_token
    lda rp_image_target_token
    cmp #$ff
    beq .full
    cmp rp_os_token
    beq .next
    +rp_image_index_control rp_image_token_status, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    bne .next
    sta rp_image_old_status
    +rp_image_index_control rp_os_token_apps, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    cmp #$ff
    bne .next
    +rp_image_index_control rp_os_map, rp_image_target_token
    lda #1
    jsr rp_image_read_control
    +rp_image_return_on_dma_failure
    lda rp_image_control_buffer
    sta rp_image_old_bank
    rts
.full:
    lda #rp_image_err_catalog_full
    sec
    rts

!zone rp_image_write_catalog_text
rp_image_write_catalog_text:
    lda #0
    ldx #rp_image_slot_description_size
-   sta rp_image_control_buffer-1,x
    dex
    bne -
    lda #<rp_image_slot_descriptions
    ldy #>rp_image_slot_descriptions
    ldx #rp_image_slot_description_size
    jsr .write_row
    +rp_image_return_on_dma_failure
    ldx rp_image_name_length
-   dex
    lda rp_image_name,x
    sta rp_image_control_buffer,x
    cpx #0
    bne -
    lda #<rp_image_slot_labels
    ldy #>rp_image_slot_labels
    ldx #rp_image_slot_label_size
    jsr .write_row
    +rp_image_return_on_dma_failure
    lda #<rp_image_slot_filenames
    ldy #>rp_image_slot_filenames
    ldx #rp_image_slot_filename_size
    jsr .write_row
    +rp_image_return_on_dma_failure
    lda #<rp_image_catalog_files
    ldy #>rp_image_catalog_files
    ldx #rp_image_slot_filename_size
.write_row:
    sta rp_image_control_offset
    sty rp_image_control_offset+1
    stx .size
    ldx rp_image_target_owner
    beq .ready
-   lda rp_image_control_offset
    clc
    adc .size
    sta rp_image_control_offset
    bcc +
    inc rp_image_control_offset+1
+   dex
    bne -
.ready:
    lda .size
    jmp rp_image_write_control
.size: !byte 0

rp_image_write_catalog_count:
    ldx #<(rp_image_catalog_settings+4)
    stx rp_image_control_offset
    ldx #>(rp_image_catalog_settings+4)
    stx rp_image_control_offset+1
    jmp rp_image_store_control_byte

rp_image_new_slot: !byte 0       ; replacement, unloaded catalog entry, append
rp_image_catalog_count: !byte 0  ; includes the launcher's reserved index
rp_image_catalog_used: !byte 0

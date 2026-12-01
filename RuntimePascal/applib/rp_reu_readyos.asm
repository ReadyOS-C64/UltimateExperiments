; Precog 0.5 schema v5. Verify the live token and register against the
; ReadyOS allocator before using an owned bank. The app snapshot holds its
; logical slot bindings and their resource-record addresses across resume.
rp_os_header = $b600
rp_os_token_status = $b840
rp_os_token_valid = 1
rp_os_type_snapshot = 1
rp_os_type_owned = 3
rp_os_resource_owned = 6
rp_os_record_size = 16
rp_os_record_count = 64

!macro rp_reu_read_indexed .table, .index, .count {
    lda .index
    clc
    adc #<.table
    sta rp_reu_dma_offset
    lda #>.table
    adc #0
    sta rp_reu_dma_offset+1
    ldx #.count
    jsr rp_reu_read_control
}

!zone reu_verify_host
rp_reu_verify_host:
    +rp_check_shim .bad_shim
    lda rp_reu_token
    beq .header
    cmp rp_os_token
    beq .header
.bad_shim:
    jmp .not_ready

.header:
    lda #<rp_os_header
    sta rp_reu_dma_offset
    lda #>rp_os_header
    sta rp_reu_dma_offset+1
    ldx #5
    jsr rp_reu_read_control
    ldx #4
.signature:
    lda rp_reu_scratch,x
    cmp .magic,x
    bne .bad_shim
    dex
    bpl .signature

    +rp_reu_read_indexed rp_os_token_status, rp_os_token, 1
    lda rp_reu_scratch
    and #rp_os_token_valid
    beq .bad_shim
    +rp_reu_read_indexed rp_os_map, rp_os_token, 1
    lda rp_reu_scratch
    cmp rp_os_control
    beq .bad_shim
    bcc .bad_shim
    sta rp_reu_snapshot_bank
    jsr rp_reu_bank_type
    lda rp_reu_scratch
    cmp #rp_os_type_snapshot
    bne .not_ready

    +rp_reu_read_indexed rp_os_token_apps, rp_os_token, 1
    lda rp_reu_scratch
    cmp #rp_os_record_count
    bcs .not_ready
    sta rp_reu_candidate
    asl
    asl
    asl
    asl
    sta rp_reu_dma_offset
    lda rp_reu_candidate
    lsr
    lsr
    lsr
    lsr
    clc
    adc #>rp_os_apps
    sta rp_reu_dma_offset+1
    ldx #2
    jsr rp_reu_read_control
    lda rp_reu_scratch
    cmp rp_os_token
    bne .not_ready
    lda rp_reu_scratch+1
    cmp rp_reu_snapshot_bank
    bne .not_ready
    lda rp_reu_token
    beq .bind
    lda rp_reu_owner
    cmp rp_reu_candidate
    bne .not_ready
.bind:
    lda rp_reu_candidate
    sta rp_reu_owner
    ; A warm app must still own every physical bank recorded in its image.
    ldx #rp_reu_slots-1
.lease:
    stx rp_reu_slot
    lda rp_reu_slot_banks,x
    cmp #rp_reu_free_bank
    beq .next_lease
    jsr rp_reu_validate_host_lease
    bcs .not_ready
    ldx rp_reu_slot
.next_lease:
    dex
    bpl .lease
    lda rp_os_token
    sta rp_reu_token
    clc
    rts
.not_ready:
    lda #0
    sta rp_reu_initialized
    lda #rp_reu_bad_context
    sec
    rts
.magic: !byte $52,$43,$42,$35,5

!zone reu_claim_host
rp_reu_claim_host:
    lda rp_os_control
    sta rp_reu_candidate
.next_bank:
    inc rp_reu_candidate
    lda rp_reu_candidate
    beq .exhausted
    cmp #rp_reu_free_bank
    beq .exhausted
    jsr rp_reu_bank_type
    lda rp_reu_scratch
    bne .next_bank

    lda #<rp_os_resources
    sta rp_reu_dma_offset
    lda #>rp_os_resources
    sta rp_reu_dma_offset+1
    lda #rp_os_record_count
    sta rp_reu_remaining
.next_record:
    ldx #1
    jsr rp_reu_read_control
    lda rp_reu_scratch
    cmp #rp_reu_free_bank
    beq .commit
    clc
    lda rp_reu_dma_offset
    adc #rp_os_record_size
    sta rp_reu_dma_offset
    bcc +
    inc rp_reu_dma_offset+1
+
    dec rp_reu_remaining
    bne .next_record
.exhausted:
    lda #rp_reu_full
    sec
    rts

.commit:
    ldx rp_reu_slot
    lda rp_reu_dma_offset
    sta rp_reu_record_lo,x
    lda rp_reu_dma_offset+1
    sta rp_reu_record_hi,x
    ldx #rp_os_record_size-1
.record_fields:
    lda .record_defaults,x
    sta rp_reu_scratch,x
    dex
    bpl .record_fields
    ldx #3
.tag:
    lda rp_reu_tag,x
    sta rp_reu_scratch+12,x
    dex
    bpl .tag
    lda rp_reu_owner
    sta rp_reu_scratch
    lda rp_reu_candidate
    sta rp_reu_scratch+3
    lda rp_reu_slot
    sta rp_reu_scratch+10
    ldx #rp_os_record_size
    jsr rp_reu_write_control

    lda rp_reu_candidate
    jsr rp_reu_bank_type_address
    lda #rp_os_type_owned
    sta rp_reu_scratch
    ldx #1
    jsr rp_reu_write_control
    lda rp_reu_candidate
    clc
    rts
.record_defaults:
    !byte 0,0,rp_os_resource_owned,0,0,0,$ff,$ff,1,$ff,0,0,0,0,0,0

!zone reu_release_host
rp_reu_release_host:
    jsr rp_reu_validate_host_lease
    bcs .done
    lda #rp_reu_free_bank
    sta rp_reu_scratch
    ldx #1
    jsr rp_reu_write_control
    lda rp_reu_candidate
    jsr rp_reu_bank_type_address
    lda #0
    sta rp_reu_scratch
    ldx #1
    jsr rp_reu_write_control
    clc
.done:
    rts

rp_reu_validate_host_lease:
    sta rp_reu_candidate
    jsr rp_reu_bank_type
    lda rp_reu_scratch
    cmp #rp_os_type_owned
    bne .stale
    ldx rp_reu_slot
    lda rp_reu_record_lo,x
    sta rp_reu_dma_offset
    lda rp_reu_record_hi,x
    sta rp_reu_dma_offset+1
    ldx #11
    jsr rp_reu_read_control
    lda rp_reu_scratch
    cmp rp_reu_owner
    bne .stale
    lda rp_reu_scratch+2
    cmp #rp_os_resource_owned
    bne .stale
    lda rp_reu_scratch+3
    cmp rp_reu_candidate
    bne .stale
    lda rp_reu_scratch+10
    cmp rp_reu_slot
    bne .stale
    clc
    rts
.stale:
    lda #rp_reu_bad_context
    sec
    rts

rp_reu_bank_type:
    jsr rp_reu_bank_type_address
    ldx #1
    jmp rp_reu_read_control
rp_reu_bank_type_address:
    clc
    adc #<rp_os_types
    sta rp_reu_dma_offset
    lda #>rp_os_types
    adc #0
    sta rp_reu_dma_offset+1
    rts

rp_reu_read_control:
    lda rp_os_control
    sta rp_reu_dma_bank
    jmp rp_reu_read_scratch
rp_reu_write_control:
    lda rp_os_control
    sta rp_reu_dma_bank
    jmp rp_reu_write_scratch

rp_reu_token: !byte 0
rp_reu_snapshot_bank: !byte 0
rp_reu_owner: !byte 0
rp_reu_candidate: !byte 0
rp_reu_remaining: !byte 0
rp_reu_record_lo: !fill rp_reu_slots,0
rp_reu_record_hi: !fill rp_reu_slots,0
rp_reu_tag: !text "rpap"
rp_reu_scratch: !fill rp_os_record_size,0

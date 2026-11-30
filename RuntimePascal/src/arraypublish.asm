; The initializer engine lives under BASIC. Preserve carry for validation.
array_payload_start:
    ldy #0
    beq array_image_bank
copy_array_initial:
    ldy #1
array_image_bank:
    lda $01
    pha
    and #$fe
    sta $01
    jsr array_image_action
    tay
    pla
    sta $01
    tya
    rts

; Return the start of the scalar records without disturbing Y.
!zone sparse_initial_start
sparse_initial_start:
    lda initial_count
    cmp #max_vars+1
    bcs .bad_count
    asl
    adc initial_count
    sta .record_bytes
    lda #$ff
    ldx magic+2
    cpx #object_array_initial
    bcc .legacy
    lda #$fe
    cpx #object_array_slice
    bcc .ready
    lda #$fc
    bne .ready
.legacy:
    ldx initial_count
    beq .bad_count
.ready:
    sta initial_record_end
    sec
    sbc .record_bytes
    ldx #0
    stx initial_slot_floor
    clc
    rts
.bad_count:
    sec
    rts
.record_bytes: !byte 0
initial_record_end: !byte 0

clear_wide_array:
    lda pending_heap_providers
    bpl .done
    lda pending_slot
    ora #>array_upper_ram
    ldx #1
    jmp clear_ram_pages
.done:
    rts

check_array_publish:
    ldy #2
    bne array_image_bank


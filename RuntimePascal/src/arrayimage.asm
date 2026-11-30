; A/X is the start of the image in the payload. Carry reports malformed
; lengths or a destination outside the owning DLL's two-page arena.
array_image_action:
    cpy #1
    bcc decode_array_image
    bne +
    jmp copy_array_image
+
    jmp check_array_publish_impl
!zone decode_array_image
decode_array_image:
    lda #0
    sta array_image_start
    sta array_image_start+1
    sta array_image_length+1
    lda array_init_length
    sta array_image_length
    lda magic+2
    cmp #object_array_slice
    bcs .slice
    lda array_image_length
    bne .payload
    inc array_image_length+1     ; v31/32 encode 256 as zero
    bne .payload
.slice:
    lda array_init_high
    cmp #4
    bcs .bad
    lsr
    sta array_image_length+1
    lda #0
    rol
    sta array_image_start+1
    lda array_init_offset
    sta array_image_start
    lda array_image_length
    ora array_image_length+1
    bne .check_extent
    lda magic+2
    cmp #object_array_abi
    bcc .bad
    lda array_image_start
    ora array_image_start+1
    beq .payload
    bne .bad
.check_extent:
    lda array_image_start
    clc
    adc array_image_length
    tay
    lda array_image_start+1
    adc array_image_length+1
    cmp #2
    bcc .payload
    bne .bad
    cpy #0                      ; exclusive end may equal 512
    bne .bad
.payload:
    lda magic+2
    and #1
    eor #1
    tax
    lda m_size
    sec
    sbc array_image_length
    tay
    txa
    sbc array_image_length+1
    bcc .bad
    tax
    tya
    clc
    rts
.bad:
    sec
    rts

!zone copy_array_image
copy_array_image:
    jsr decode_array_image
    bcs .done
    sta ptr
    lda array_image_length
    ora array_image_length+1
    beq .done
    txa
    clc
    adc #>object
    sta ptr+1
    lda array_image_start
    sta aux
    ldx array_image_start+1
    lda #>array_data_ram
    cpx #0
    beq .page
    lda #>array_upper_ram
.page:
    ora pending_slot
    sta aux+1
    ldy #0
.next:
    lda (ptr),y
    sta (aux),y
    inc ptr
    bne +
    inc ptr+1
+   inc aux
    bne .count
    lda #>array_upper_ram
    ora pending_slot
    sta aux+1
.count:
    jsr count_array_image_byte
    bne .next
.done:
    rts

count_array_image_byte:
    lda array_image_length
    bne +
    dec array_image_length+1
+   dec array_image_length
    lda array_image_length
    ora array_image_length+1
    rts

array_image_start: !word 0
array_image_length: !word 0

; The lookahead also scans ordinary character literals, which retain
; their existing rules. Stored strings accept printable bytes only.
!zone read_initializer_character
read_initializer_character:
    jsr read_string_character
    bcs +
    cmp #32
    bcc .invalid
    clc
+   rts
.invalid:
    jmp syntax


; These entries use the existing Array pair scratch. An endpoint's
; upper page is zero for a linear span or the second physical page of
; a checked DLL arena. Endpoints are resolved before this byte copy.
; The pair scratch is exclusive to the active Array operation.
!zone array_value_copy
array_value_copy:
    cpx #2
    bcs array_value_range
    ldy last_error
    bne array_value_range
    sta .last+1
    stx .pages+1
    lda string_right_upper_page
    bne +
    ldx string_right_address+1
    inx
    stx string_right_upper_page
+   lda string_left_upper_page
    bne +
    ldx string_left_address+1
    inx
    stx string_left_upper_page
+
.pages:
    ldx #0
    beq .tail
    ldy #0                       ; the existing loop interprets zero as 256
    jsr .chunk
    ; After 256 bytes the loop points at the final byte. The next byte
    ; is past the first boundary, even when the original start was $xx00.
    inc string_right_address
    bne +
    lda string_right_upper_page
    sta string_right_address+1
+   inc string_left_address
    bne +
    lda string_left_upper_page
    sta string_left_address+1
+   ldx string_right_address+1
    inx
    stx string_right_upper_page
    ldx string_left_address+1
    inx
    stx string_left_upper_page
.tail:
.last:
    ldy #0
    iny
.chunk:
    ldx string_left_upper_page
    jsr copy_string_bytes
    clc
    rts

; Snapshot an already resolved source into a private linear cell before
; evaluating the next actual. Return the cell's address in A/X.
!zone array_value_snapshot
array_value_snapshot:
    sta .extent+1
    stx .high+1
    jsr array_value_reserve
    bcs .done
    sta string_left_address
    stx string_left_address+1
    lda #0
    sta string_left_upper_page
.extent:
    lda #0
.high:
    ldx #0
    jsr array_value_copy
    lda string_value_floor
    ldx string_value_floor_high
.done:
    rts

; The producer wrote to the pool. Check its entire source and the
; recorded Run status before changing the resolved caller destination.
!zone array_value_commit
array_value_commit:
    jsr validate_array_value_source
    bcs .done
    ldy #0
    sty string_right_upper_page
    jmp array_value_copy
.done:
    rts

!zone validate_array_value_source
validate_array_value_source:
    cpx #2
    bcs .bad
    ldy last_error
    bne .bad
    sta .extent+1
    stx .high+1
    lda string_right_address+1
    cmp string_value_floor_high
    bcc .bad
    bne .end
    lda string_right_address
    cmp string_value_floor
    bcc .bad
.end:
    lda string_right_address
    clc
    adc .extent+1
    lda string_right_address+1
    adc .high+1
    bcs .bad
    cmp #>string_character_buffer
    bcs .bad
.extent:
    lda #0
.high:
    ldx #0
    clc
    rts
.bad:
    jmp array_value_range

; Frame words are high-byte first. A private cell may be converted after
; copying from a frame or before its final checked write to a frame.
; The producer and its callees otherwise see the ordinary arena order.
!zone array_value_swap_pool_words
array_value_swap_pool_words:
    tay
    and #1
    beq .bad                       ; an inclusive word extent must be odd
    tya
    jsr validate_array_value_source
    bcs .failed
    jmp swap_linear_array_value_words
.failed:
    rts
.bad:
    jmp array_value_range

; Both endpoints were checked before copying. Convert the validated
; linear destination in place without consulting or moving the pool.
!zone swap_linear_array_value_words
swap_linear_array_value_words:
    pha
    txa
    lsr
    pla
    ror
    tax                            ; inclusive word count, 0..255
    lda string_right_address
    sta ptr
    lda string_right_address+1
    sta ptr+1
    ldy #0
.word:
    lda (ptr),y
    sta .first+1
    iny
    lda (ptr),y
    dey
    sta (ptr),y
    iny
.first:
    lda #0
    sta (ptr),y
    iny
    bne +
    inc ptr+1
+   dex
    cpx #$ff
    bne .word
    clc
    rts

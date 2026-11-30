; Pack four six-bit characters into three bytes. The parser can keep
; all call occurrences without retaining sixteen name bytes
; per occurrence. Signatures and emitted DLL keys keep their ABI.
!zone reserve_call_key
reserve_call_key:
    jsr prepare_call_key_space
    ldx #0
    ldy #0
.group:
    jsr .character
    asl
    asl
    sta call_key_bits
    jsr .character
    pha
    lsr
    lsr
    lsr
    lsr
    ora call_key_bits
    jsr .put
    pla
    asl
    asl
    asl
    asl
    sta call_key_bits
    jsr .character
    pha
    lsr
    lsr
    ora call_key_bits
    jsr .put
    pla
    clc
    ror
    ror
    ror
    and #$c0
    sta call_key_bits
    jsr .character
    ora call_key_bits
    jsr .put
    cpx #16
    bne .group
    ldy call_write+2
    lda call_write+1
    pha
    clc
    adc #call_key_size
    sta call_write+1
    bcc +
    inc call_write+2
+   pla
    rts
.character:
    lda import_name,x
    inx
    cmp #'a'
    bcc +
    and #$1f
+   and #$3f
    rts
.put:
call_write:
    sta call_names,y
    iny
    rts

; Expand into the existing interning interface so calls and state
; accessors are deduplicated against the same full-length key.
!zone unpack_call_key
unpack_call_key:
    sta .get+1
    sty .get+2
    stx .term_offset+1
    ldx #0
    ldy #0
.group:
    jsr .get
    pha
    lsr
    lsr
    jsr .character
    pla
    and #3
    asl
    asl
    asl
    asl
    sta call_key_bits
    jsr .get
    pha
    lsr
    lsr
    lsr
    lsr
    ora call_key_bits
    jsr .character
    pla
    and #$0f
    asl
    asl
    sta call_key_bits
    jsr .get
    pha
    clc
    rol
    rol
    rol
    and #3
    ora call_key_bits
    jsr .character
    pla
    and #$3f
    jsr .character
    cpx #16
    bne .group
    jsr .get
    sta decoded_call_key+16
    lda #<decoded_call_key
    sta import_read+1
    lda #>decoded_call_key
    sta import_read+2
.term_offset:
    ldx #0
    rts
.get:
    lda $ffff,y
    iny
    rts
.character:
    beq .store
    cmp #$20
    bcs .store                   ; digits retain their ASCII codes
    cmp #$1f
    bne .letter
    lda #'_'
    bne .store
.letter:
    ora #$60
.store:
    sta decoded_call_key,x
    inx
    rts

call_key_bits: !byte 0
decoded_call_key: !fill 17

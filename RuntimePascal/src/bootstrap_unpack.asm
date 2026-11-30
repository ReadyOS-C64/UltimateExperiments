; Cold bootstrap blocks start with a destination and end with token 0.
; Tokens 1..$1f copy literal bytes. $20..$3f copy three bytes with
; displacement token-64 and $40..$7f copy two with displacement
; token-128. Negative tokens copy
; 3..66 bytes with a full signed displacement when bit 6 is set.
; Short copies encode the signed high byte in bits 3..5 and the length
; in bits 0..2. The boot stream ends with a zero destination high byte.
pack_boot_literal_limit = $1f
!zone unpack_boot_block
unpack_boot_block:
    jsr .get
    sta aux
    jsr .get
    bne +
    sec
    rts
+
    sta aux+1
.token:
    jsr .get
    beq .end_block
    bmi .match
    cmp #pack_boot_literal_limit+1
    bcs .pair
    tax
.literal:
    lda (ptr),y
    sta (aux),y
    iny
    dex
    bne .literal
    tya
    clc
    adc ptr
    sta ptr
    bcc .advance
    inc ptr+1
    bne .advance                ; the compressed stream cannot reach page zero
.pair:
    ldy #2
    cmp #$40
    bcs +
    iny
    ora #$c0
+
    ora #$80
    ldx #$ff
    sty .count+1
    bne .address
.match:
    sta .tag
    and #$40
    bne .long
    lda .tag
    lsr
    lsr
    lsr
    ora #$f8
    tax
    lda .tag
    and #7
    bpl .length
.long:
    jsr .get
    tax
    lda .tag
    and #$3f
.length:
    clc
    adc #3
    sta .count+1
    jsr .get
.address:
    clc
    adc aux
    sta .backref+1
    txa
    adc aux+1
    sta .backref+2
.count:
    ldx #0
    ldy #0
.backref:
    lda $ffff,y
    sta (aux),y
    iny
    dex
    bne .backref
.advance:
    tya
    clc
    adc aux
    sta aux
    bcc .token
    inc aux+1
    jmp .token
.end_block:
    clc
    rts
.get:
    ldy #0
    lda (ptr),y
    inc ptr
    bne +
    inc ptr+1
+   ora #0                       ; preserve the flags of the decoded byte
    rts
.tag: !byte 0

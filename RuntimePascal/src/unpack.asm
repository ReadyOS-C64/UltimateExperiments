; Each block starts with a destination word, followed by ZX02 literals
; and copies. A zero destination high byte ends the stream.
; The decoder borrows only the two existing KERNAL scratch pointers.
; Format reference: https://github.com/dmsc/zx02
!zone unpack_block
unpack_block:
    ldy #0
    jsr .get
    sta aux
    jsr .get
    bne +
    sec
    rts
+   sta aux+1
    lda #0                       ; the initial copy distance is one
    sta .low+1
    sta .high+1
    lda #$80
    sta .bits
.literal:
    jsr .length
-   lda (ptr),y
    sta (aux),y
    iny
    dex
    bne -
    tya
    beq .input_page
    clc
    adc ptr
    sta ptr
    bcc .after_literal
.input_page:
    inc ptr+1
.after_literal:
    jsr .next_token
    bcs .new_offset
    jsr .length                  ; repeat the last distance after a literal
    bcc .match
.after_copy:
    jsr .next_token
    bcc .literal
.new_offset:
    jsr .length
    beq .done                    ; offset bucket 256 ends this block
    dex
    txa
    lsr
    sta .high+1
    jsr .get
    ror
    sta .low+1
    ldx #1
    jsr .embedded                ; the offset byte also starts the length
    inx
.match:
    lda aux
.low:
    sbc #0                       ; carry clear gives distance minus one plus one
    sta .copy+1
    lda aux+1
.high:
    sbc #0
    sta .copy+2
.copy:
-   lda $ffff,y
    sta (aux),y
    iny
    dex
    bne -
    beq .after_copy
.done:
    clc
    rts

.length:
    ldx #1
.more:
    asl .bits
    bne .embedded
    jsr .refill
.embedded:
    txa
    bcc .decoded
    asl .bits                    ; length data bits never straddle a reservoir
    rol
    tax
    jmp .more
.decoded:
    rts

.next_token:
    tya
    beq .output_page
    clc
    adc aux
    sta aux
    bcc .next
.output_page:
    inc aux+1
.next:
    ldy #0
    asl .bits
    bne .ready
.refill:
    jsr .get
    rol
    sta .bits
.ready:
    rts

.get:
    lda (ptr),y
    inc ptr
    bne +
    inc ptr+1
+   ora #0
    rts
.bits: !byte 0

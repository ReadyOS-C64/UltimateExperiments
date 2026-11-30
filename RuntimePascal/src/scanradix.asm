; A contains the prefix. Parse adjacent digits without skipping whitespace.
!zone prefixed_number
prefixed_number:
    ldx #4
    cmp #'$'
    beq +
    ldx #1
+   stx radix_shift
    lda #2
    cpx #1
    beq +
    lda #16
+   sta radix
    lda #0
    sta value
    sta value+1
    jsr bump
    jsr .digit
    bcc .syntax
.next:
    pha
    ldx radix_shift
.shift:
    asl value
    rol value+1
    bcs .range
    dex
    bne .shift
    pla
    ora value                     ; the shifted low bits are zero
    sta value
    jsr bump
    jsr .digit
    bcs .next
    jsr is_name                   ; reject an invalid digit or suffix here
    bcs .syntax
    jmp check_literal_width
.range:
    jmp limit
.syntax:
    jmp syntax
.digit:
    jsr folded
    cmp #'0'
    bcc .invalid
    cmp #'9'+1
    bcc .decimal
    cmp #'a'
    bcc .invalid
    cmp #'f'+1
    bcs .invalid
    sec
    sbc #'a'-10
    bne .test_radix
.decimal:
    sec
    sbc #'0'
.test_radix:
    cmp radix
    bcs .invalid
    sec
    rts
    ; Recover the raw character for the caller's token boundary check.
.invalid:
    jsr folded
    clc
    rts

literal_quote = $27

; Read one source byte. A doubled apostrophe represents an apostrophe.
!zone character_number
character_number:
    jsr bump
    jsr read_char
    beq .bad
    cmp #13
    beq .bad
    cmp #10
    beq .bad
    cmp #literal_quote
    bne .save
    jsr bump
    jsr read_char
    cmp #literal_quote
    bne .bad
.save:
    sta value
    jsr bump
    jsr read_char
    cmp #literal_quote
    bne .bad
    jsr bump
    lda #0
    sta value+1
    rts
.bad:
    jmp syntax

!zone read_relation
read_relation:
    jsr peek
    cmp #'='
    beq .equal
    cmp #'<'
    beq .less
    cmp #'>'
    bne .bad
    jsr bump
    jsr read_char
    cmp #'='
    beq .greater_equal
    lda #stmt_gt
    rts
.greater_equal:
    jsr bump
    lda #stmt_ge
    rts
.less:
    jsr bump
    jsr read_char
    cmp #'='
    beq .less_equal
    cmp #'>'
    beq .unequal
    lda #stmt_lt
    rts
.less_equal:
    jsr bump
    lda #stmt_le
    rts
.unequal:
    jsr bump
    lda #stmt_ne
    rts
.equal:
    jsr bump
    lda #stmt_eq
    rts
.bad:
    jmp syntax

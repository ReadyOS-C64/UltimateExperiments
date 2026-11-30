; Resident keyword and diagnostic entry points for Parse.
!zone parser_expect_char
expect_char:
    pha
    jsr peek
    sta token_char
    pla
    cmp token_char
    bne syntax
    jmp bump

!zone parser_match_word
expect_word:
    jsr match_word
    bcs syntax
    rts
match_word:
    jsr peek
; A contains the first token byte, with or without case folding.
match_word_at_cursor:
    ldy cursor
    sty token_start
    ldy source_read+2
    sty token_page
    ; Each keyword has at least two letters, including the suffix keys.
    ora #$20
    cmp keywords,x
    bne .absent
.next:
    jsr bump
    inx
    jsr read_char
    ora #$20
    bmi .miss
    eor keywords,x
    asl                           ; carry marks the final keyword letter
    bne .miss
    bcc .next
    jsr bump
    inx
    jsr folded
    jsr is_name
    bcc .done
.miss:
rewind_keyword:
    lda token_start
    sta cursor
    lda token_page
    sta source_read+2
.absent:
    sec
.done:
    rts

rewind_name:
    lda name_source
    sta cursor
    lda name_source+1
    ora #>source
    sta source_read+2
    rts

; Type lookup has already consumed the identifier. Report its first byte.
syntax_at_name:
    jsr rewind_name
syntax:
    lda #err_syntax
abort:
    pha
    lda cursor
    sta error_at
    sta source_error_offset
    lda source_read+2
    sec
    sbc #>source
    sta error_at+1
    sta source_error_offset+1
    lda #1
    sta source_diagnostic
    ldx parse_sp
    pla
    txs
    jmp fail
limit:
    lda #err_limit
    bne abort

bump:
    inc cursor
    bne +
    inc source_read+2
    lda source_read+2
    eor #>source
    cmp source_limit_page
    bcc +
    bne limit
+   rts

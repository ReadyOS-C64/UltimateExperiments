; Editor-only lexical coloring. Cache lexer state at source-page boundaries
; so repainting a previously visited viewport needs at most one prefix page.
editor_plain_color = 1
editor_command_color = 3
editor_number_color = 14
editor_string_color = 7
editor_comment_color = 13

editor_brace_comment = 1
editor_paren_comment = 2
editor_comment_open = 3
editor_comment_close = 4
editor_quoted = 5
editor_quote_escape = 6
editor_line_comment = 7

; Mode and state belong to the modal editor's workspace.
editor_lex_high_page = editor_previous_span+1
editor_lexer = editor_lex_high_page+1
editor_asm_mode = editor_lexer+1
editor_color_visible = editor_asm_mode+1
editor_word_color = editor_color_visible+1
editor_asm_operand = editor_word_color+1
editor_keyword_left = editor_asm_operand+1

!zone prepare_ide_syntax
prepare_editor_syntax:
    lda #0
    sta editor_color_visible
    jsr detect_editor_source_mode
    cmp editor_asm_mode
    beq .closest_page
    sta editor_asm_mode
    jsr clear_editor_checkpoints
.closest_page:
    ldx top_offset+1
    cpx editor_lex_high_page
    bcc +
    ldx editor_lex_high_page
+
    lda editor_syntax_page,x
    sta editor_lexer
    txa
    ora #>source
    sta ptr+1
    lda #0
    sta ptr
    sta editor_word_color
    sta editor_asm_operand
.next:
    ldy #0
    lda ptr
    cmp top_offset
    bne .advance
    lda ptr+1
    eor #>source
    cmp top_offset+1
    beq .positioned
.advance:
    lda (ptr),y
    cmp #13
    bne .lex
    jsr reset_editor_line_syntax
    jmp .step
.lex:
    jsr editor_syntax_color
.step:
    jsr advance_editor_syntax
    jmp .next
.positioned:
    lda #$28
    sta store_editor_color+1
    lda #$d8
    sta store_editor_color+2
    inc editor_color_visible
    rts

clear_editor_checkpoints:
    lda #0
    sta editor_lex_high_page
    sta editor_syntax_page
    rts

; Both the prefix scanner and the painter advance through source bytes.
; Keep a contiguous series of checkpoints even if an incremental edit
; starts in the middle of the buffer and skips some earlier pages.
advance_editor_syntax:
    inc ptr
    bne .done
    pha
    inc ptr+1
    lda ptr+1
    eor #>source
    tax
    sec
    sbc editor_lex_high_page
    cmp #1
    bne .restore
    stx editor_lex_high_page
    lda editor_lexer
    sta editor_syntax_page,x
.restore:
    pla
.done:
    rts

!zone detect_ide_syntax
; Assembly units declare their language in the header. Raw source can
; start with an assembly directive, a comment, or an instruction.
detect_editor_source_mode:
    ldx #0
    ldy #0
.skip:
    lda source,y
    cmp #32
    beq .skip_byte
    cmp #13
    bne .first
.skip_byte:
    iny
    bne .skip
.pascal:
    ldx #0
.filename:
    lda source_filename,x
    beq .suffix
    inx
    cpx #max_filename+1
    bcc .filename
.default:
    lda #0
    rts
.suffix:
    cpx #5
    bcc .default
    lda source_filename-4,x
    cmp #'.'
    bne .default
    ldy #2
-   dex
    lda source_filename,x
    and #$df
    cmp .asm_suffix,y
    bne .default
    dey
    bpl -
    bmi .assembler
.first:
    cmp #';'
    beq .assembler
    cmp #'.'
    beq .assembler
.mode_word:
    lda source,y
    and #$df
    cmp .assembly,x
    bne .pascal
    iny
    inx
    cpx #8
    bne .mode_word
    lda source,y
    cmp #32
    bne .pascal
.assembler:
    lda #1
    rts
.assembly: !text "ASSEMBLY"
.asm_suffix: !text "ASM"

!zone edit_color_cell
store_editor_color:
    sta $d828
    inc store_editor_color+1
    bne +
    inc store_editor_color+2
+   rts

reset_editor_line_syntax:
    lda #0
    sta editor_word_color
    sta editor_asm_operand
    lda editor_lexer
    cmp #editor_quoted
    bcc +
    lda #0
    sta editor_lexer
+   rts

!zone editor_highlight
; A is the source byte and Y is zero. Return a VIC color in A.
editor_syntax_color:
    ldx editor_lexer
    beq .code
    cpx #editor_quoted
    bcs .literal_or_line
    cpx #editor_brace_comment
    beq .brace
    cpx #editor_comment_open
    beq .paren
    cpx #editor_comment_close
    beq .close_comment
    cmp #'*'
    bne .comment
    iny
    lda (ptr),y
    cmp #')'
    bne .comment
    ldx #editor_comment_close
    bne .save_comment
.brace:
    cmp #'}'
    bne .comment
.close_comment:
    ldx #0
    beq .save_comment
.paren:
    ldx #editor_paren_comment
.save_comment:
    stx editor_lexer
.comment:
    lda #editor_comment_color
    rts
.literal_or_line:
    cpx #editor_line_comment
    beq .comment
    cpx #editor_quote_escape
    beq .resume_literal
    cmp #$27                     ; apostrophe
    bne .string
    iny
    lda (ptr),y
    ldx #0
    cmp #$27
    bne .save_literal
    ldx #editor_quote_escape
    bne .save_literal
.resume_literal:
    ldx #editor_quoted
.save_literal:
    stx editor_lexer
.string:
    lda #editor_string_color
    rts
.code:
    ldx editor_word_color
    beq .new
    jsr .name_byte
    bcs +
    txa
    rts
+   ldx #0
    stx editor_word_color
    lda (ptr),y
.new:
    cmp #$27
    beq .resume_literal
    cmp #'{'
    beq .open_brace
    cmp #'('
    beq .open_paren
    cmp #'/'
    beq .slash
    ldx editor_asm_mode
    beq .token
    cmp #';'
    beq .open_line
    cmp #':'
    bne .maybe_directive
    lda #0
    sta editor_asm_operand
    lda #editor_plain_color
    rts
.maybe_directive:
    cmp #'.'
    bne .token
    jmp .command
.open_brace:
    ldx #editor_brace_comment
    bne .save_comment
.open_paren:
    iny
    lda (ptr),y
    cmp #'*'
    bne .plain
    ldx #editor_comment_open
    bne .save_comment
.slash:
    iny
    lda (ptr),y
    cmp #'/'
    bne .plain
.open_line:
    ldx #editor_line_comment
    bne .save_comment
.token:
    ldx editor_color_visible
    beq .plain                  ; prefix only needs persistent lexer state
    cmp #'$'
    beq .numeric
    cmp #'%'
    beq .numeric
    cmp #'0'
    bcc .plain
    cmp #'9'+1
    bcc .numeric
    jsr .name_byte
    bcs .plain
    cmp #'_'
    beq .identifier
    jsr .keyword
    beq .command
    lda editor_asm_mode
    beq .identifier
    lda editor_asm_operand
    bne .identifier
    inc editor_asm_operand
    ; In instruction position, color three-letter mnemonics. The label's
    ; colon reopens instruction position. Directives are handled above.
    ldy #1
    lda (ptr),y
    jsr .letter
    bcs .identifier
    iny
    lda (ptr),y
    jsr .letter
    bcs .identifier
    iny
    lda (ptr),y
    cmp #':'
    beq .identifier
    jsr .name_byte
    bcc .identifier
.command:
    ldx editor_asm_mode
    stx editor_asm_operand
    lda #editor_command_color
    bne .paint_word
.numeric:
    lda #editor_number_color
    bne .paint_word
.identifier:
    lda #editor_plain_color
.paint_word:
    sta editor_word_color
    rts
.plain:
    lda #editor_plain_color
    rts

; Carry clear for an identifier byte. Normalize a letter separately
; before indexing the first-letter keyword table.
.name_byte:
    cmp #'_'
    beq .name
    cmp #'0'
    bcc .letter
    cmp #'9'+1
    bcc .name
.letter:
    and #$df
    cmp #'A'
    bcc .absent_letter
    cmp #'Z'+1
    rts
.absent_letter:
    sec
    rts
.name:
    clc
    rts

; Each bucket contains the suffixes of keywords with the same initial.
; Check the whole word and its boundary. A nonzero result is a miss.
.keyword:
    sec
    sbc #'A'
    tax
    lda .buckets,x
    tax
.candidate:
    lda .suffixes,x
    beq .keyword_miss
    sta editor_keyword_left
    inx
    ldy #1
.character:
    lda (ptr),y
    and #$df
    cmp .suffixes,x
    bne .skip_suffix
    inx
    iny
    dec editor_keyword_left
    bne .character
    lda (ptr),y
    jsr .name_byte
    bcc .candidate
    lda #0
    rts
.skip_suffix:
    txa
    clc
    adc editor_keyword_left
    tax
    jmp .candidate
.keyword_miss:
    lda #1
    rts

!macro keyword_suffix .letters {
    !byte .end-.start
.start:
    !text .letters
.end:
}

.buckets:
    !byte .a-.suffixes,.b-.suffixes,.c-.suffixes,.d-.suffixes
    !byte .e-.suffixes,.f-.suffixes,.none-.suffixes,.none-.suffixes
    !byte .i-.suffixes,.none-.suffixes,.none-.suffixes,.none-.suffixes
    !byte .m-.suffixes,.n-.suffixes,.o-.suffixes,.p-.suffixes
    !byte .none-.suffixes,.r-.suffixes,.s-.suffixes,.t-.suffixes
    !byte .u-.suffixes,.v-.suffixes,.w-.suffixes,.none-.suffixes
    !byte .none-.suffixes,.none-.suffixes
.suffixes:
.a: +keyword_suffix "ND"
    +keyword_suffix "RRAY"
    +keyword_suffix "SSEMBLY"
    !byte 0
.b: +keyword_suffix "EGIN"
    +keyword_suffix "OOLEAN"
    +keyword_suffix "YTE"
    !byte 0
.c: +keyword_suffix "ASE"
    +keyword_suffix "HAR"
    +keyword_suffix "ONST"
    !byte 0
.d: +keyword_suffix "O"
    +keyword_suffix "OWNTO"
    !byte 0
.e: +keyword_suffix "LSE"
    +keyword_suffix "ND"
    +keyword_suffix "XIT"
    +keyword_suffix "XTERNAL"
    !byte 0
.f: +keyword_suffix "OR"
    +keyword_suffix "UNCTION"
    !byte 0
.i: +keyword_suffix "F"
    +keyword_suffix "MPLEMENTATION"
    +keyword_suffix "NTERFACE"
    !byte 0
.m: +keyword_suffix "OD"
    !byte 0
.n: +keyword_suffix "OT"
    !byte 0
.o: +keyword_suffix "F"
    +keyword_suffix "R"
    !byte 0
.p: +keyword_suffix "ROCEDURE"
    !byte 0
.r: +keyword_suffix "ECORD"
    +keyword_suffix "EPEAT"
    !byte 0
.s: +keyword_suffix "TRING"
    !byte 0
.t: +keyword_suffix "HEN"
    +keyword_suffix "O"
    +keyword_suffix "YPE"
    !byte 0
.u: +keyword_suffix "NIT"
    +keyword_suffix "NTIL"
    +keyword_suffix "SES"
    !byte 0
.v: +keyword_suffix "AR"
    !byte 0
.w: +keyword_suffix "HILE"
    +keyword_suffix "ORD"
.none:
    !byte 0

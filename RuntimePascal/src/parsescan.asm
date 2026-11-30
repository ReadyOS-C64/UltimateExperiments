!zone parser_peek
peek:
    ldy cursor
.scan:
    jsr source_read_route
    cmp #32
    beq .whitespace
    cmp #13
    beq .whitespace
    cmp #10
    beq .whitespace
    cmp #9
    beq .whitespace
    sty cursor
    cmp #'{'
    beq .brace
    cmp #'('
    beq .check_star
    cmp #0
    rts
.whitespace:
    iny
    bne .scan
    ; Commit the last index of this page before taking the checked advance.
    dey
    sty cursor
.space:
    jsr bump
    jmp peek
.brace:
    jsr read_next
    beq .unterminated
    cmp #'}'
    bne .brace
.closed:
    sty cursor
    beq .space
.check_star:
    ; A plain '(' must stay at its original position, even at a page end.
    tya
    pha
    lda source_read+2
    pha
    jsr bump
    jsr read_char
    cmp #'*'
    beq .star_open
    pla
    sta source_read+2
    pla
    sta cursor
    lda #'('
    rts
.star_open:
    pla
    pla
.star_advance:
    jsr read_next
.star_body:
    cmp #0
    beq .unterminated
    cmp #'*'
    bne .star_advance
    jsr read_next
    cmp #')'
    beq .closed
    bne .star_body
.unterminated:
    sty cursor
    jmp syntax

; Comment scans keep Y on the current byte and commit it at page changes.
read_next:
    iny
    bne source_read_route
    dey
    sty cursor
    jsr bump
read_char:
    ldy cursor
source_read_route:
    jmp source_read
source_read:
    lda source,y
    rts

; Enter with Parse and its scanner loaded. A backed extended source
; uses the arena across both Parse attempts. Restore it before Emit.
!zone compile_backed
compile_backed:
    lda source_parked
    beq parse_with_retry
    jsr swap_parse_arena
    jsr parse_from_arena
    php
    pha
    jsr swap_parse_arena
    pla
    plp
    rts

parse_with_retry:
    !if (err_limit & $c1) <> 1 { !error "limit status conflicts with compiler paging flags" }
    jsr window
    bcc .done
    ; A is the status. Only a first-pass table overflow enables retry.
    bit term_paging
    bmi .done
    beq .done
    jmp paged_parse
.done:
    rts

folded:
    jsr read_char
    cmp #'A'
    bcc +
    cmp #'Z'+1
    bcs +
    ora #$20
+   rts

!zone parser_name
name:
    jsr peek
    lda cursor
    sta name_source
    lda source_read+2
    eor #>source
    sta name_source+1
    jsr folded
    jsr is_letter
    bcc .bad
    ldx #0
.more:
    cpx #8
    beq .limit
    sta ident,x
    inx
    jsr bump
    jsr folded
    jsr is_name
    bcs .more
    lda #0
.pad:
    cpx #8
    bcs .done
    sta ident,x
    inx
    bne .pad
.done:
    rts
.bad:
    jmp syntax
.limit:
    jmp limit

name_source: !word 0

!zone parse_pointer_term
parse_pointer_term:
    lda current_term
    pha
    jsr reserve_term
    jsr parse_pointer_value
    ldx #0
    jmp save_term

parse_pointer_value:
    +try_kw key_nil
    bcs .other
    lda #0
    sta value
    sta value+1
    rts
.other:
    jsr peek
    ldy #0
    cmp #'@'
    bne +
    iny
    jsr bump
+   tya
    pha
    jsr name
    jsr lookup_parameter
    bcs .owned
    pla
    jmp borrowed_comparison_operand
.owned:
    jsr check_owned_comparison
    jsr lookup_routine_local
    bcs +
    jmp parse_frame_pointer
+   jsr lookup_unit_variable
    bcs pointer_syntax
    tay
    pla
    sta value+1                 ; one tags a symbolic address, zero a variable load
    beq .copy
    lda var_kinds,x
    and #$ff-signature_type_mask
    cmp #var_record
    beq .field
    cmp #var_record_array
    beq .indexed_field
    cmp #var_array
    beq .element
    tya
    jsr match_pointer_type
    jmp .type
.copy:
    tya
    jsr match_pointer_type
    ora #var_pointer
.type:
    cmp var_kinds,x
    bne pointer_syntax
    stx value
    lda #term_variable
    rts
.element:
    tya
    jsr match_pointer_type
    lda #0
    beq .address
.field:
    stx array_reference_id
    jsr record_field_from_id
    jsr match_pointer_type
    lda #record_access_signature
.address:
    pha
    stx array_reference_id
    jsr record_term_source
    ldx array_reference_id
    pla
    ora expression_type
    ora #$80|array_address_signature|2*4
    jsr array_call
    lda #term_pointer_address
    rts
.indexed_field:
    jmp record_array_pointer_operand

match_pointer_type:
    ldy expression_type
    beq .infer
    cmp expression_type
    bne pointer_syntax
    rts
.infer:
    sta expression_type
    rts

pointer_syntax:
    jmp syntax_at_name

!zone prepare_wide_array_mode
prepare_wide_array_mode:
    lda array_base_hi,x
    and #1
    sta value+1
    lda actual_signature
    and #2
    beq +
    lda value+1
    ora #$40
    sta value+1
+   lda actual_signature
    and #array_address_signature
    beq .ordinary
    lda value+1
    ora #array_element_address
    sta value+1
    rts
.ordinary:
    lda actual_signature
    and #4
    beq +
    lda value+1
    ora #$80
    sta value+1
+   jmp mark_string_shape

; Bare pointers, nil and address expressions select pointer comparison.
; Indexed or dereferenced expressions are handled by scalar comparison.
!zone try_pointer_comparison
try_pointer_comparison:
    lda cursor
    pha
    lda source_read+2
    pha
    jsr is_pointer_comparison
    pla
    sta source_read+2
    pla
    sta cursor
    bcs .done
    lda #0
    sta expression_type
    lda #$80
    sta pointer_comparison
    lda #stmt_eq|stmt_word
    jsr add_statement
    txa
    pha
    jsr parse_pointer_term
    jsr read_relation
    cmp #stmt_eq
    beq .relation
    cmp #stmt_ne
    bne .syntax
.relation:
    ora #stmt_word
    tay
    pla
    tax
    tya
    sta statement_kind,x
    lda term_count
    sta statement_mid,x
    txa
    pha
    jsr parse_pointer_term
    pla
    tax
    lda #0
    sta pointer_comparison
    jsr finish_statement_terms
    clc
.done:
    rts
.syntax:
    jmp syntax

; The fixed reservation ends at the page following the packed input.
; Include both verification bytes and salt both sums with its low address.
!zone checksum_asm_header
checksum_asm_header:
    ldx #>asm_header_packed_ram
    stx .input+2
    ldy #<asm_header_packed_ram
    sty .rolling+1
    tya
.next:
    clc
.input:
    adc asm_header_packed_ram & $ff00,y
    tax
    clc
.rolling:
    adc #0
    sta .rolling+1
    txa
    iny
    bne .next
    inc .input+2
    ldx .input+2
    cpx #>declaration_names
    bcc .next
    ora .rolling+1
    rts

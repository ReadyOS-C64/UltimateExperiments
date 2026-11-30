; Scan frozen source, or the original spans when no macros are present.
; The graph uses the same ordinals and cycle check as Pascal.
macro_graph_id = macro_library_dos
macro_graph_stride = macro_library_budget
macro_graph_roots = macro_graph_stride+1
; Assembly tracks address edges in the idle Pascal variable-use rows.
macro_graph_addresses = body_variables

!zone asm_build_body_graph
asm_build_body_graph:
    lda #0
    sta macro_body
    sta macro_graph_roots
    ldx #max_bodies-1
-   sta body_calls,x
    sta macro_graph_addresses,x
    dex
    bpl -
    lda #$ff
    sta macro_input_page
.body:
    ldx macro_body
    lda state_bodies,x
    beq +
    jmp .end
+   jsr macro_open_body
.line:
    jsr macro_space
    cmp #0
    bne +
    jmp .end
+   cmp #13
    beq .blank
    cmp #10
    beq .blank
    cmp #';'
    bne .position
.blank:
    jmp .skip
.position:
    ldx #1
-   lda macro_input,x
    sta macro_line_start,x
    dex
    bpl -
.prefix:
    jsr macro_token
    cmp #':'
    bne .directive
    jsr macro_step
    jsr macro_space
    jmp .prefix
.directive:
    cmp #'.'
    beq .read_directive
    ldx macro_body
    lda body_types,x
    bne .skip
    jmp macro_syntax
.read_directive:
    jsr macro_step
    jsr macro_token
    ldx macro_body
    lda body_types,x
    beq .words
    lda macro_name
    cmp #'w'
    beq .words
    cmp #'k'
    beq .keep
    ldx #3
.call:
    lda macro_name,x
    cmp .call_name,x
    bne .skip
    dex
    bpl .call
    lda macro_name+4
    beq .target
    ldx #3
.prepared:
    lda macro_name+4,x
    cmp .prepared_name,x
    bne .skip
    dex
    bpl .prepared
.target:
    jsr macro_space
    jsr macro_token
    jsr macro_space
    cmp #'.'
    beq .skip
    jsr asm_graph_find_routine
    bcs .skip
    lda slot_bits,x
    ldx macro_body
    ora body_calls,x
    sta body_calls,x
    jmp .skip
.keep:
    jsr macro_graph_keep
    jmp .line
.skip:
    jsr macro_skip_line
    jmp .line
.words:
    jsr macro_graph_word_directive
    jmp .line
.end:
    inc macro_body
    lda macro_body
    cmp body_count
    bcs +
    jmp .body
+   jmp macro_graph_close
.call_name: !text "call"
.prepared_name: !text "prep"

!zone macro_graph_close
macro_graph_close:
    ldx m_exports
    lda slot_bits,x
    sec
    sbc #1
    ora macro_graph_roots
    sta macro_graph_roots
.repeat:
    sta macro_graph_stride
    ldx #0
.next:
    lda slot_bits,x
    and macro_graph_roots
    beq .skip
    lda macro_graph_addresses,x
    ora body_calls,x
    ora macro_graph_roots
    sta macro_graph_roots
.skip:
    inx
    cpx body_count
    bcc .next
    lda macro_graph_roots
    cmp macro_graph_stride
    bne .repeat
    rts

!zone macro_graph_word_directive
macro_graph_word_directive:
    ldx #0
    lda macro_name
    cmp #'b'
    beq .match
    ldx #8
.match:
    ldy #0
-   lda macro_name,y
    cmp .names,x
    bne .check
    inx
    iny
    cpy #8
    bne -
    cpx #8
    beq .skip
    jmp macro_graph_scan_addresses
.check:
    ldx macro_body
    lda body_types,x
    bne .skip
    jmp macro_syntax
.skip:
    jmp macro_skip_line
.names: !text "byte",0,0,0,0,"word",0,0,0,0

!zone macro_graph_scan_addresses
macro_graph_scan_addresses:
    jsr macro_read
.scan:
    cmp #0
    beq .line_end
    cmp #13
    beq .line_end
    cmp #10
    beq .line_end
    cmp #';'
    beq .line_end
    cmp #39
    beq .character
    cmp #'&'
    bne .step
    jsr macro_step
    jsr macro_read_name
    jsr asm_graph_find_routine
    bcs .bad
    lda slot_bits,x
    ldx macro_body
    ora macro_graph_addresses,x
    sta macro_graph_addresses,x
    jmp macro_graph_scan_addresses
.character:
    jsr macro_step
    cmp #0
    beq .line_end
    cmp #13
    beq .line_end
    cmp #10
    beq .line_end
    jsr macro_step
    cmp #39
    bne .scan
.step:
    jsr macro_step
    jmp .scan
.line_end:
    jmp macro_skip_line
.bad:
    jmp macro_syntax

!zone macro_graph_keep
macro_graph_keep:
    ldx #7
-   lda macro_name,x
    cmp .name,x
    bne .done
    dex
    bpl -
    jsr macro_read_name
    jsr asm_graph_find_routine
    bcc +
    jmp macro_syntax
+   lda slot_bits,x
    ora macro_graph_roots
    sta macro_graph_roots
    jmp macro_finish_line
.done:
    jmp macro_skip_line
.name: !text "keep",0,0,0,0

!zone asm_graph_find_routine
asm_graph_find_routine:
    lda #<exports
    sta ptr
    lda #>exports
    sta ptr+1
    lda #10
    sta macro_graph_stride
    ldx #0
.next:
    cpx body_count
    beq .missing
    cpx m_exports
    bne .compare_name
    txa
    asl
    asl
    asl
    clc
    adc #<private_names
    sta ptr
    lda #>private_names
    adc #0
    sta ptr+1
    lda #8
    sta macro_graph_stride
.compare_name:
    stx macro_graph_id
    ldy #0
-   lda (ptr),y
    cmp macro_name,y
    bne .advance
    iny
    cpy #8
    bne -
    ldx macro_graph_id
    clc
    rts
.advance:
    lda ptr
    clc
    adc macro_graph_stride
    sta ptr
    bcc +
    inc ptr+1
+   ldx macro_graph_id
    inx
    bne .next
.missing:
    sec
    rts


; Expanded sources use the same definition and invocation map as Layout.
; Leave the borrowed tool through resident Emit code before unwinding.
!zone macro_route_graph_error
macro_route_graph_error:
    lda macro_line_start+1
    cmp #>asm_macro_text
    bcc .original
    cmp #>asm_macro_library
    bcs .original
    sta asm_cursor+1
    lda macro_line_start
    sta asm_cursor
    jmp macro_graph_remap
.original:
    rts

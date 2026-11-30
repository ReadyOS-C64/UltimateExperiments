; Organize the original body spans before changing any of their cursors.
macro_limit_count = 8
macro_limit_depth = 4
macro_max_arguments = 3
macro_argument_bytes = 20
macro_arguments = load_stage+$100
macro_catalog_names = load_stage
macro_catalog_arity = macro_catalog_names+8*macro_limit_count
macro_catalog_first_lo = macro_catalog_arity+macro_limit_count
macro_catalog_first_hi = macro_catalog_first_lo+macro_limit_count
macro_catalog_end_lo = macro_catalog_first_hi+macro_limit_count
macro_catalog_end_hi = macro_catalog_end_lo+macro_limit_count
macro_catalog_after_lo = macro_catalog_end_hi+macro_limit_count
macro_catalog_after_hi = macro_catalog_after_lo+macro_limit_count
macro_frame_cursor_lo = macro_catalog_after_hi+macro_limit_count
macro_frame_cursor_hi = macro_frame_cursor_lo+macro_limit_depth
macro_frame_end_lo = macro_frame_cursor_hi+macro_limit_depth
macro_frame_end_hi = macro_frame_end_lo+macro_limit_depth
macro_frame_definition = macro_frame_end_hi+macro_limit_depth
macro_frame_scope = macro_frame_definition+macro_limit_depth
macro_local_scope = macro_frame_scope+macro_limit_depth
macro_local_lo = macro_local_scope+asm_max_labels
macro_local_hi = macro_local_lo+asm_max_labels
!if macro_local_hi+asm_max_labels > macro_arguments { !error "macro symbols overlap argument slices" }
!if macro_arguments+$100 > declaration_names { !error "macro scratch overlaps declared constants" }

!zone asm_macro_expand
asm_macro_expand:
    bit assembly_source
    bmi +
    lda #0
    sta macro_depth
    jsr asm_build_body_graph
    jmp macro_graph_finalize
+   lda #0
    sta macro_count
    sta macro_body
    sta macro_depth
    sta macro_output
    sta macro_next_scope
    sta macro_local_count
    sta asm_macro_map_end
    lda #>asm_macro_map_reu
    sta asm_macro_map_end+1
    jsr macro_control_init
    jsr macro_library_init
    lda #>asm_macro_text
    sta macro_output+1
    lda #$ff
    sta macro_input_page
.catalog_body:
    jsr macro_open_body
    lda #$ff
    sta .definition
.catalog:
    jsr macro_line
    bne +
    jmp .catalog_done
+
    cmp #1
    beq .define
    cmp #2
    beq .close
    cmp #macro_dir_library
    beq .include
    ldx .definition
    jsr macro_library_catalog_line
    jsr macro_skip_line
    jmp .catalog
.include:
    lda .definition
    bmi +
    jmp macro_syntax
+   jsr macro_library_open
    jmp .catalog
.define:
    lda .definition
    bmi +
    jmp macro_syntax
+   jsr macro_read_name
    jsr macro_find_name
    bcc .bad
    ldx macro_count
    cpx #macro_limit_count
    bcs .limit
    stx .definition
    txa
    asl
    asl
    asl
    tay
    ldx #0
-   lda macro_name,x
    sta macro_catalog_names,y
    iny
    inx
    cpx #8
    bne -
    inc macro_count
    jsr macro_space
    ldx .definition
    pha
    lda #0
    sta macro_catalog_arity,x
    pla
    sec
    sbc #'0'
    cmp #macro_max_arguments+1
    bcs +
    sta macro_catalog_arity,x
    jsr macro_step
+   jsr macro_finish_line
    ldx .definition
    lda macro_input
    sta macro_catalog_first_lo,x
    lda macro_input+1
    sta macro_catalog_first_hi,x
    jmp .catalog
.close:
    ldx .definition
    bmi .bad
    lda macro_line_start
    sta macro_catalog_end_lo,x
    lda macro_line_start+1
    sta macro_catalog_end_hi,x
    jsr macro_finish_line
    ldx .definition
    lda macro_input
    sta macro_catalog_after_lo,x
    lda macro_input+1
    sta macro_catalog_after_hi,x
    lda #$ff
    sta .definition
    jmp .catalog
.bad:
    jmp macro_syntax
.limit:
    jmp macro_overflow
.catalog_done:
    lda .definition
    bpl .bad
    jsr macro_library_return
    bcc +
    jmp .catalog
+   inc macro_body
    lda macro_body
    cmp body_count
    beq +
    jmp .catalog_body
+
    lda #0
    sta macro_body
.expand_body:
    jsr macro_open_body
    ldx macro_body
    lda macro_output
    sta asm_body_begin_lo,x
    lda macro_output+1
    eor #>source
    sta asm_body_begin_hi,x
.expand:
    jsr macro_line
    bne +
    jmp .span_done
+
    cmp #1
    beq .omit_definition
    cmp #3
    beq .expand_call
    cmp #macro_dir_library
    beq .omit_library
    cmp #2
    beq .bad
    cmp #$ff
    beq +
    jsr macro_control_apply
    jmp .expand
+
    ; Copy an ordinary line from its first nonwhite character.
    jsr macro_note_line
    lda macro_line_start
    sta macro_input
    lda macro_line_start+1
    sta macro_input+1
.copy:
    jsr macro_read
    beq .line_done
    cmp #13
    beq .line_done
    cmp #10
    beq .line_done
    cmp #';'
    beq .line_done
    jsr macro_copy_token_byte
    jmp .copy
.line_done:
    lda #13
    jsr macro_put
    jsr macro_skip_line
    jmp .expand
.omit_definition:
    jsr macro_skip_definition
    jmp .expand
.omit_library:
    jsr macro_skip_line
    jmp .expand
.expand_call:
    jsr macro_read_name
    jsr macro_find_name
    bcc +
    jmp macro_syntax
+   stx .definition
    ldx macro_depth
    cpx #macro_limit_depth
    bcc +
    jmp macro_overflow
+   ldy .definition
    jsr macro_collect_arguments
    ldx macro_depth
    txa
    tay
    lda .definition
.check_cycle:
    dey
    bmi .push
    cmp macro_frame_definition,y
    bne .check_cycle
    jmp macro_syntax
.push:
    sta macro_frame_definition,x
    inc macro_next_scope
    bne +
    jmp macro_overflow
+   lda macro_next_scope
    sta macro_frame_scope,x
    cpx #0
    bne +
    lda macro_line_start
    sta macro_root_call
    lda macro_line_start+1
    eor #>source
    sta macro_root_call+1
+   lda macro_input
    sta macro_frame_cursor_lo,x
    lda macro_input+1
    sta macro_frame_cursor_hi,x
    lda macro_end
    sta macro_frame_end_lo,x
    lda macro_end+1
    sta macro_frame_end_hi,x
    inc macro_depth
    ldx .definition
    lda macro_catalog_first_lo,x
    sta macro_input
    lda macro_catalog_first_hi,x
    sta macro_input+1
    lda macro_catalog_end_lo,x
    sta macro_end
    lda macro_catalog_end_hi,x
    sta macro_end+1
    jmp .expand
.span_done:
    jsr macro_control_scope_end
    ldx macro_depth
    beq .body_done
    dex
    stx macro_depth
    lda macro_frame_cursor_lo,x
    sta macro_input
    lda macro_frame_cursor_hi,x
    sta macro_input+1
    lda macro_frame_end_lo,x
    sta macro_end
    lda macro_frame_end_hi,x
    sta macro_end+1
    jmp .expand
.body_done:
    ldx macro_body
    lda macro_output
    sta asm_body_end_lo,x
    lda macro_output+1
    eor #>source
    sta asm_body_end_hi,x
    inc macro_body
    lda macro_body
    cmp body_count
    beq +
    jmp .expand_body
+   lda macro_output
    beq +
    jsr macro_flush
+   lda asm_macro_map_end
    beq +
    jsr macro_flush_map
+   lda #0
    ldx #asm_max_relaxable-1
-   sta relax_modes,x
    dex
    bpl -
    lda body_count
    cmp m_exports
    beq +
    jsr asm_build_body_graph
    jmp macro_graph_finalize
+   jmp macro_control_restore
.definition: !byte 0

; Return the immutable compiler tool before the shared DFS can abort.
macro_control_restore:
    ; Return the raw seed in its original form after every execution.
    lda #>source
    sta macro_source_operand_page
    jmp macro_control_swap

macro_graph_finalize:
    jsr macro_control_restore
    jsr mark_public_roots
macro_graph_add_roots:
    ldx #0
-   lda slot_bits,x
    and macro_graph_roots
    beq +
    jsr visit_body
+   inx
    cpx body_count
    bcc -
    rts

!zone macro_skip_definition
macro_skip_definition:
    jsr macro_read_name
    jsr macro_find_name
    bcc +
    jmp macro_syntax
+   lda macro_catalog_after_lo,x
    sta macro_input
    lda macro_catalog_after_hi,x
    sta macro_input+1
    rts

macro_open_body:
    ldx macro_body
    lda asm_body_begin_lo,x
    sta macro_input
    lda asm_body_begin_hi,x
    ora #>source
    sta macro_input+1
    lda asm_body_end_lo,x
    sta macro_end
    lda asm_body_end_hi,x
    ora #>source
    sta macro_end+1
    rts

; A line-leading directive is recognized as a complete folded name.
!zone macro_line
macro_line:
.next:
    jsr macro_space
    cmp #13
    beq .blank
    cmp #10
    beq .blank
    pha
    lda macro_input
    sta macro_line_start
    lda macro_input+1
    sta macro_line_start+1
    pla
    cmp #0
    beq .done
    cmp #'.'
    bne .ordinary
    jsr macro_step
    jsr macro_token
    ldx #0
.compare:
    ldy #0
-   lda macro_name,y
    cmp macro_control_names,x
    bne .miss
    inx
    iny
    cpy #8
    bne -
    txa
    lsr
    lsr
    lsr
    rts
.miss:
    txa
    and #$f8
    clc
    adc #8
    tax
    cpx #macro_control_names_end-macro_control_names
    bcc .compare
.ordinary:
    lda #$ff
.done:
    rts
.blank:
    jsr macro_step
    jmp .next

macro_finish_line:
    jsr macro_space
    cmp #0
    beq +
    cmp #13
    beq +
    cmp #10
    beq +
    cmp #';'
    bne macro_syntax
+   jmp macro_skip_line

!zone macro_skip_line
macro_skip_line:
    jsr macro_read
-   cmp #0
    beq .done
    cmp #13
    beq .next
    cmp #10
    beq .next
    jsr macro_step
    jmp -
.next:
    jsr macro_step
.done:
    rts

macro_read_name:
    jsr macro_space
    jsr macro_token
    lda macro_name
    beq macro_syntax
    rts

; End-of-token testing is shared by directive and catalog names.
!zone macro_token
macro_token:
    ldx #0
    jsr macro_read
.next:
    cmp #'_'
    beq .save
    cmp #'0'
    bcc .pad
    cmp #'9'+1
    bcs .letter
    cpx #0
    bne .save
    beq .pad
.letter:
    ora #$20
    cmp #'a'
    bcc .pad
    cmp #'z'+1
    bcs .pad
.save:
    cpx #8
    beq macro_syntax
    sta macro_name,x
    inx
    jsr macro_step
    jmp .next
.pad:
    lda #0
-   cpx #8
    beq +
    sta macro_name,x
    inx
    bne -
+   jmp macro_read

macro_syntax:
    lda #err_syntax
    bne macro_fail
macro_overflow:
    lda #err_limit
macro_fail:
    pha
    jsr macro_route_graph_error
    lda macro_line_start
    sta error_at
    sta source_error_offset
    lda macro_line_start+1
    eor #>source
    sta error_at+1
    sta source_error_offset+1
    ldx macro_depth
    bne .caller
    jsr macro_library_caret
    jmp +
.caller:
    lda macro_root_call
    sta source_error_offset
    lda macro_root_call+1
    sta source_error_offset+1
+   lda #1
    sta source_diagnostic
    jsr macro_control_restore
    pla
    jmp abort_emit

macro_graph_remap:
    jsr macro_control_restore
    jmp asm_macro_error

; Return the catalog ordinal in X with carry clear, or carry set.
!zone macro_find_name
macro_find_name:
    ldx #0
    ldy #0
.next:
    cpx macro_count
    beq .miss
    stx .ordinal
    ldx #0
-   lda macro_name,x
    cmp macro_catalog_names,y
    bne .skip
    iny
    inx
    cpx #8
    bne -
    ldx .ordinal
    clc
    rts
.skip:
    tya
    and #$f8
    clc
    adc #8
    tay
    ldx .ordinal
    inx
    bne .next
.miss:
    sec
    rts
.ordinal: !byte 0

macro_space:
    jsr macro_read
-   cmp #32
    beq +
    cmp #9
    bne ++
+   jsr macro_step
    jmp -
++  rts

macro_put:
    ldy macro_output+1
    cpy #>(asm_macro_text+asm_macro_text_bytes)
    bcc +
    jmp macro_overflow
+
    ldy macro_output
    sta emitter_imports,y
    inc macro_output
    bne +
    jsr macro_flush
    inc macro_output+1
+   rts
macro_flush:
    lda macro_output+1
    clc
    adc #(>asm_macro_text_reu)-(>asm_macro_text)
    ldy #>emitter_imports
    jsr macro_page_dma
    lda #$90
    jmp dma

!source "src/asmmacroargs.asm"
!source "src/asmmacrolabels.asm"

macro_name: !fill 8,0
macro_count: !byte 0
macro_body: !byte 0
macro_depth: !byte 0
macro_input: !word 0
macro_end: !word 0
macro_input_page: !byte 0
macro_output: !word 0
macro_line_start: !word 0
macro_root_call: !word 0

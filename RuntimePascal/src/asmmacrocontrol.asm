; Macro control frames are separate from expansion frames. A block
; started in a definition must finish before that invocation returns.
macro_control_stack_limit = 4
macro_control_stack = body_local_initials+$30
macro_control_kind = macro_control_stack
macro_control_level = macro_control_kind+macro_control_stack_limit
macro_control_first = macro_control_level+macro_control_stack_limit
macro_control_first_hi = macro_control_first+macro_control_stack_limit
macro_control_remaining = macro_control_first_hi+macro_control_stack_limit
macro_control_skip_kind = macro_control_remaining+macro_control_stack_limit
macro_control_depth = macro_control_skip_kind+macro_control_stack_limit
macro_control_budget = macro_control_depth+1
macro_control_skip_depth = macro_control_budget+2
macro_control_operand = macro_control_skip_depth+1
macro_control_value = macro_control_operand+macro_argument_bytes
macro_control_base = macro_control_value+2
macro_control_factor = macro_control_base+1
macro_control_digit = macro_control_factor+2
!if macro_control_digit >= parse_metadata_ram { !error "macro controls overlap Parse body metadata" }

macro_dir_macro = 1
macro_dir_endmacro = 2
macro_dir_call = 3
macro_dir_if = 4
macro_dir_else = 5
macro_dir_endif = 6
macro_dir_repeat = 7
macro_dir_endrep = 8
macro_dir_assert = 9
macro_dir_library = 10

macro_control_names:
    !text "macro",0,0,0,"endmacro","mcall",0,0,0
    !text "if",0,0,0,0,0,0,"else",0,0,0,0,"endif",0,0,0
    !text "repeat",0,0,"endrep",0,0,"assert",0,0
    !text "mlib",0,0,0,0
macro_control_names_end:

macro_control_init:
    lda #0
    sta macro_control_depth
    sta macro_control_budget
    lda #4
    sta macro_control_budget+1
    rts

macro_control_scope_end:
    ldx macro_control_depth
    beq +
    lda macro_control_level-1,x
    cmp macro_depth
    bne +
    jmp macro_syntax
+   rts

!zone macro_control_apply
macro_control_apply:
    ldx macro_control_budget
    bne +
    ldx macro_control_budget+1
    bne ++
    jmp macro_overflow
++  dec macro_control_budget+1
+   dec macro_control_budget
    cmp #macro_dir_if
    beq .if
    cmp #macro_dir_else
    beq .else
    cmp #macro_dir_endif
    beq .endif
    cmp #macro_dir_repeat
    beq .repeat
    cmp #macro_dir_endrep
    bne +
    jmp .endrep
+   jsr macro_control_number
    bne .done
    jmp macro_syntax

.if:
    jsr macro_control_number
    beq .skip_if
    lda #macro_dir_if
    bne .push
.skip_if:
    lda #macro_dir_endif
    jsr .skip
    pha
    jsr macro_finish_line
    pla
    cmp #macro_dir_else
    beq .push
    rts
.else:
    jsr .top
    cmp #macro_dir_if
    beq +
    jmp macro_syntax
+   jsr macro_finish_line
    lda #macro_dir_endif
    jsr .skip
    cmp #macro_dir_endif
    beq .pop
    jmp macro_syntax
.endif:
    jsr .top
    cmp #macro_dir_repeat
    bne .pop
    jmp macro_syntax
.pop:
    dec macro_control_depth
    jmp macro_finish_line

.repeat:
    jsr macro_control_number
    lda macro_control_value+1
    bne .limit
    lda macro_control_value
    beq .skip_repeat
    ldx macro_control_depth
    cpx #macro_control_stack_limit
    bcs .limit
    sta macro_control_remaining,x
    lda macro_input
    sta macro_control_first,x
    lda macro_input+1
    sta macro_control_first_hi,x
    lda #macro_dir_repeat
.push:
    ldx macro_control_depth
    cpx #macro_control_stack_limit
    bcs .limit
    sta macro_control_kind,x
    lda macro_depth
    sta macro_control_level,x
    inc macro_control_depth
.done:
    rts
.skip_repeat:
    lda #macro_dir_endrep
    jsr .skip
    jmp macro_finish_line
.endrep:
    jsr .top
    cmp #macro_dir_repeat
    bne .bad
    jsr macro_finish_line
    ldx macro_control_depth
    dec macro_control_remaining-1,x
    beq .finished_repeat
    lda macro_control_first-1,x
    sta macro_input
    lda macro_control_first_hi-1,x
    sta macro_input+1
    rts
.finished_repeat:
    dec macro_control_depth
    rts
.top:
    ldx macro_control_depth
    beq .bad
    lda macro_control_level-1,x
    cmp macro_depth
    bne .bad
    lda macro_control_kind-1,x
    rts
.bad:
    jmp macro_syntax
.limit:
    jmp macro_overflow

; Scan a disabled arm without evaluating or expanding its contents.
; Balance nested blocks against their actual terminators.
.skip:
    sta macro_control_skip_kind
    ldx #1
    stx macro_control_skip_depth
.scan:
    jsr macro_line
    beq .bad
    cmp #macro_dir_macro
    beq .definition
    cmp #macro_dir_if
    beq .nested_if
    cmp #macro_dir_repeat
    beq .nested_repeat
    cmp #macro_dir_else
    beq .skip_else
    cmp #macro_dir_endif
    beq .close
    cmp #macro_dir_endrep
    beq .close
    bne .skip_line
.definition:
    jsr macro_skip_definition
    jmp .scan
.nested_if:
    lda #macro_dir_endif
    bne .push_skip
.nested_repeat:
    lda #macro_dir_endrep
.push_skip:
    ldx macro_control_skip_depth
    cpx #macro_control_stack_limit
    bcs .limit
    sta macro_control_skip_kind,x
    inc macro_control_skip_depth
.skip_line:
    jsr macro_skip_line
    jmp .scan
.skip_else:
    ldx macro_control_skip_depth
    ldy macro_control_skip_kind-1,x
    cpy #macro_dir_endif
    bne .bad
    cpx #1
    beq .skip_done
    bne .skip_line
.close:
    ldx macro_control_skip_depth
    cmp macro_control_skip_kind-1,x
    bne .bad
    dec macro_control_skip_depth
    bne .skip_line
.skip_done:
    rts

; Resolve one unsigned 16-bit constant. A positional argument is
; substituted before looking up the scalar so labels are never accepted.
!zone macro_control_number
macro_control_number:
    lda #<macro_control_operand
    sta macro_arg_write+1
    lda #>macro_control_operand
    sta macro_arg_write+2
    lda #0
    sta macro_arg_length
    jsr macro_redirect_argument
    jsr macro_space
.copy:
    cmp #0
    beq .finish
    cmp #13
    beq .finish
    cmp #10
    beq .finish
    cmp #';'
    beq .finish
    jsr macro_copy_token_byte
    jsr macro_read
    jmp .copy
.finish:
    jsr macro_redirect_output
    jsr macro_finish_line
    ldx macro_arg_length
    lda #0
    sta macro_control_operand,x
    sta macro_control_value
    sta macro_control_value+1
    ldy #0
    lda macro_control_operand
    cmp #'#'
    bne +
    iny
+   lda macro_control_operand,y
    cmp #'$'
    beq .hex
    cmp #'%'
    beq .binary
    cmp #'0'
    bcc .named
    cmp #'9'+1
    bcs .named
    lda #10
    bne .radix
.hex:
    lda #16
    bne .prefixed
.binary:
    lda #2
.prefixed:
    iny
.radix:
    sta macro_control_base
    jsr .digit
    bcc .next
    jmp macro_syntax
.next:
    sta macro_control_digit
    lda macro_control_value
    sta macro_control_factor
    lda macro_control_value+1
    sta macro_control_factor+1
    ldx macro_control_base
    dex
.multiply:
    clc
    lda macro_control_value
    adc macro_control_factor
    sta macro_control_value
    lda macro_control_value+1
    adc macro_control_factor+1
    bcs .bad
    sta macro_control_value+1
    dex
    bne .multiply
    clc
    lda macro_control_value
    adc macro_control_digit
    sta macro_control_value
    bcc +
    inc macro_control_value+1
    beq .bad
+   iny
    jsr .digit
    bcc .next
    bcs .tail
.named:
    ldx #0
.name_loop:
    lda macro_control_operand,y
    cmp #32
    beq .pad
    cmp #9
    beq .pad
    cmp #0
    beq .pad
    ora #$20
    cpx #8
    bcs .bad
    sta ident,x
    iny
    inx
    bne .name_loop
.pad:
    cpx #0
    beq .bad
    lda #0
-   cpx #8
    beq +
    sta ident,x
    inx
    bne -
+   tya
    pha
    jsr lookup_constant
    bcs .bad
    txa
    asl
    tax
    lda constant_values,x
    sta macro_control_value
    lda constant_values+1,x
    sta macro_control_value+1
    pla
    tay
.tail:
    lda macro_control_operand,y
    cmp #32
    beq .next_tail
    cmp #9
    beq .next_tail
    cmp #0
    bne .bad
    lda macro_control_value
    ora macro_control_value+1
    rts
.next_tail:
    iny
    bne .tail
.bad:
    jmp macro_syntax
.digit:
    lda macro_control_operand,y
    cmp #'0'
    bcc .not_digit
    cmp #'9'+1
    bcc .number
    ora #$20
    cmp #'a'
    bcc .not_digit
    cmp #'f'+1
    bcs .not_digit
    sbc #'a'-10-1
    bne .check
.number:
    sbc #'0'-1
.check:
    cmp macro_control_base
    rts
.not_digit:
    sec
    rts

!zone macro_read
macro_step:
    inc macro_input
    bne macro_read
    inc macro_input+1
macro_read:
    ldy macro_input
    cpy macro_end
    lda macro_input+1
    sbc macro_end+1
    bcs .end
    lda macro_input+1
    cmp macro_input_page
    beq .read
    sta macro_input_page
    cmp #>asm_macro_library
    bcc +
    jsr macro_library_read_page
    bne .patch
+   cmp #>asm_macro_text
    bcc +
    clc
    adc #(>asm_macro_text_reu)-(>asm_macro_text)
    ldy #>asm_source_page
    jsr macro_page_dma
    lda #$91
    jsr dma
    ldy macro_input
    lda #>asm_source_page
    bne .patch
+   cmp #>source_extension
    bcc .patch
    pha
    lda source_parked
    beq .cpu
    pla
    clc
    adc #(>source_extension_reu)-(>source_extension)
    jsr source_reu_setup
    lda #>asm_source_page
    sta dma_c64+1
    inc dma_len+1
    lda #$91
    jsr dma
    lda #>asm_source_page
    bne .patch
.cpu:
    pla
.patch:
    sta .read+2
.read:
macro_source_operand_page = *+2
    lda source,y
    rts
.end:
    lda #0
    rts


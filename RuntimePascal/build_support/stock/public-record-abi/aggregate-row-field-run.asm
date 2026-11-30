; Decode the row stride from the tagged bound before multiplying the
; checked row index. Both row and pointer projections check the entire
; selected field before returning its owner-tagged arena base.
!zone resolve_record_array_row
resolve_record_array_row:
    and #$fe
    cmp #record_row_projection_mode
    bne .range
    ldy last_error
    bne .range
    txa
    and #record_schema_max_width-1
    tax
    inx
    stx .stride+1
    ldy #10
    jsr read_word_arg
    cpx #0
    bne .range
    cmp wide_array_bound
    beq +
    bcs .range
+   pha
    txa
    pha
.stride:
    lda #0
    jsr scalar_multiply
    jsr add_wide_base
    ldy .stride+1
resolve_record_arena_projection:
    cpx #2
    bcs .range
    sty wide_array_mode           ; declared width of the enclosing Record
    sta wide_array_base
    stx wide_array_bound_hi
    ldy #8
    jsr read_word_arg
    tay                          ; field offset within the row
    stx wide_array_bound         ; inclusive field extent
    clc
    adc wide_array_bound
    bcs .range
    cmp wide_array_mode
    bcs .range
    clc
    adc wide_array_base
    lda wide_array_bound_hi
    adc #0
    cmp #2
    bcs .range
    tya
    clc
    adc wide_array_base
    tay
    lda wide_array_slot
    rol                          ; fold a page crossing into the owner tag
    ora wide_array_bound_hi      ; a checked upper-page field cannot wrap
    ora #array_reference
    tax
    tya
    rts
.range:
    jmp wide_array_range_error

; A named or borrowed Record pointer uses a 16-bit arena handle.
; Reject nil, scalar and far handles before selecting the field.
!zone resolve_aggregate_pointer_shape
resolve_aggregate_pointer_shape:
    cpx #record_projection_bound
    bne .invalid
    lda wide_array_base
    ora wide_array_bound
    bne .invalid
    lda last_error
    bne .invalid
    ldy #10
    jsr read_word_arg
    cpx #1
    bcc .invalid
    cpx #3
    bcc .owned
    tay
    txa
    and #$f1
    cmp #array_reference|1
    beq .capture
    cmp #array_reference|$40
    bne .invalid
.capture:
    txa
    and #$0e
    lsr
    sta wide_array_slot
    cpx #$40
    lda #1
    adc #0
    tax
    tya
.owned:
    dex                          ; arena handles number the two pages from 1
    ldy #record_schema_max_width
    jmp resolve_record_arena_projection
.invalid:
    jmp invalid_pointer

; The nested row gate has bound the slot already. Convert the tagged
; field extent into the ordinary wide Array mode and reuse its checks.
!zone classify_record_arena_bound
classify_record_arena_bound:
    cpx #record_projection_bound
    bcs .projection
    cpx #record_field_array_copy
    beq .copy
    cpx #record_field_string_copy
    beq .copy
    txa
    and #$f8
    cmp #record_arena_index_bound
    beq .record
    jmp classify_frame_record_bound
.record:
    lda wide_array_mode
    and #$f0
    cmp #array_reference
    bne .range
    lda last_error
    bne .range
    txa
    and #7
    tay
    lda wide_array_bound
    cmp .limits,y
    bcs .range
    cmp #0
    bne .mode
    tya
    and #record_arena_index_string
    bne .range
.mode:
    lda wide_array_mode
    and #1
    ora .modes,y
    sta wide_array_mode
    ldx #0
    stx wide_array_bound_hi
    lda wide_array_bound
    jmp read_classified_wide_index
.projection:
    lda wide_array_mode
    cmp #record_pointer_projection_mode
    bne +
    jmp resolve_aggregate_pointer_shape
+   jmp resolve_record_array_row
.copy:
    jmp copy_aggregate_record_field
.range:
    jmp wide_array_range_error
.limits: !byte record_schema_max_width,record_schema_max_width/2
         !byte record_schema_max_width,record_schema_max_width/2
         !byte record_schema_max_width,0,record_schema_max_width,0
.modes: !byte 0,$40,$80,$c0,array_string_mode,0,$80|array_string_mode,0
end_classify_record_arena_bound:

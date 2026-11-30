; The wide gate passes the left shape and capacity, then the right
; base and capacity. It has already banked out BASIC.
!zone operate_string_pair
operate_string_pair:
    ldy #8
    jsr read_word_arg
    jsr prepare_string_source
    bcs .range
    sta .read+1
    stx .read+2
    sta .header+1
    stx .header+2
    txa
    and #7
    ora #>array_upper_ram
    sta .source_page+1
    ldy #12
    jsr read_word_arg
    jsr prepare_string_destination
    bcs .range
    ldy string_character_operation
    beq +
    sty string_pair_operation
+
    sta .destination_capacity
    tay
    lda #1
    bit wide_array_mode
    bvc +
    lda #$2f
+   and wide_array_mode
    tax
    lda wide_array_base
    jsr resolve_string_address
    bcs .range
    sta .write+1
    stx .write+2
    txa
    and #7
    ora #>array_upper_ram
    sta .destination_page+1
.header:
    lda $ffff
    cmp .source_capacity
    beq +
    bcs .range
+   bit wide_array_mode
    bmi .write_mode
    jmp compare_checked_strings
.range:
    lda #err_array_range
    jmp runtime_value_error
.write_mode:
    ldx string_pair_operation
    cpx #array_string_reference_copy
    bcs .copy
    cpx #array_string_concat_first
    bcc .copy
    jmp concat_strings
.copy:
    cmp .destination_capacity
    beq +
    bcs .range
+   tay
    iny                         ; include the length byte
.destination_page:
    ldx #$ff
.read:
    lda $ffff
.write:
    sta $ffff
    dey
    beq .done
    inc .read+1
    bne +
.source_page:
    lda #$ff
    sta .read+2
+   inc .write+1
    bne .read
    stx .write+2
    jmp .read
.done:
    rts

.source_capacity: !byte 0
.destination_capacity: !byte 0
string_right_address = .read+1
string_left_address = .write+1
string_right_upper_page = .source_page+1
string_left_upper_page = .destination_page+1
string_left_capacity = .destination_capacity
string_right_capacity = .source_capacity
string_range_error = .range
copy_string_bytes = .read


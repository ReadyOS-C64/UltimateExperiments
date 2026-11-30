; The wide ABI always passes four words: base/mode, last index, index,
; and value (zero for a read). Logical offsets 0..511 span two pages.
!zone array_access_wide
array_access_wide:
    sty .slot
    ldy #14
    jsr read_word_arg
    sta .base
    txa
    sta .mode
    and #$3e-array_element_address
    beq read_wide_index
    cmp #array_strided_index
    bne +
    jmp strided_array_access
+   txa
    and #$3e
    cmp #array_string_mode
    bne .special
    bit .mode
    bvc read_wide_index
.special:
    jmp dispatch_wide_operation
read_wide_index:
    ldy #12
    jsr read_word_arg
    sta .last
    jsr classify_wide_bound
    cpx #2
    bcs .range
    bit .mode
    bvc .extent
    asl
    pha
    txa
    rol
    tax
    pla
    ora #1                       ; last byte of the last word
.extent:
    jsr .add_base
    cpx #2
    bcs .range
    ldy #10
    jsr read_word_arg
    tay
    lda .mode
    and #array_string_mode
    cmp #array_string_mode
    bne .array_index
    tya
    jsr check_string_index
    bcs .range
    bcc .check_limit
.array_index:
    tya
.check_limit:
    cpx .last+1
    bcc .index
    bne .range
    cmp .last
    bcc .index
    beq .index
.range:
    lda #err_array_range
    jmp runtime_value_error
.index:
    bit .mode
    bvc +
    asl
    pha
    txa
    rol
    tax
    pla
+   jsr .add_base
finish_wide_address:
    tay
    lda .mode
    and #$3e-array_strided_index  ; reference modes use bit two for the owner
    cmp #array_element_address
    bne .element
    jmp return_array_handle
.element:
    tya
access_wide_offset:
    sta .base
    tay
    lda #>array_data_ram
    cpx #0
    beq +
    lda #>array_upper_ram
+   ora .slot
    sta .read_low+2
    sta .write_low+2
    cpy #$ff
    bne +
    lda #>array_upper_ram
    ora .slot
+   sta .read_high+2
    sta .write_high+2
    bit .mode
    bmi .write
    ldx #0
    bvc .read_low
    iny
.read_high:
    ldx array_upper_ram,y
    dey
.read_low:
    lda array_data_ram,y
    rts
.write:
    ldy #8
    jsr read_word_arg
    ldy .base
    bit .mode
    bvs .write_word
    cpx #0
    bne .range
    beq .write_low
.write_word:
    iny
    pha
    txa
.write_high:
    sta array_upper_ram,y
    pla
    dey
.write_low:
    sta array_data_ram,y
    rts

.add_base:
    clc
    adc .base
    pha
    lda .mode
    and #1
    beq +
    inx
+   bcc +
    inx
+   pla
    rts
.slot: !byte 0
.mode: !byte 0
.base: !byte 0
.last: !word 0
wide_array_slot = .slot
wide_array_mode = .mode
wide_array_base = .base
wide_array_bound = .last
add_wide_base = .add_base
wide_array_range_error = .range
wide_array_bound_hi = .last+1

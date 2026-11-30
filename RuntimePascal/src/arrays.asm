; Private aggregate backing. Shape low byte is the base byte offset,
; high byte is the maximum zero-based index. Validate the whole extent.
; The gate's saved port and nested JSR add three to each argument offset.
!zone array_access
array_access:
    sty array_mode               ; N=write, V=word, low bits are the slot
    tya
    and #max_modules-1
    ora #>array_data_ram
    sta .load_low+2
    sta .load_high+2
    sta .store_low+2
    sta .store_high+2
    ldy #8
    bit array_mode
    bpl +
    iny
    iny
+   jsr read_word_arg
    cpx #0
    bne .range
    sta array_index
    ldy #10
    bit array_mode
    bpl +
    iny
    iny
+   jsr read_word_arg
    sta array_base
    txa
    cmp array_index
    bcc .range
    bit array_mode
    bvc .span
    asl
    bcs .range
    ora #1
.span:
    clc
    adc array_base
    bcs .range
    lda array_index
    bit array_mode
    bvc +
    asl
+   clc
    adc array_base
    tay
    bit array_mode
    bmi .write
    ldx #0
    bvc .load_low
.load_high:
    ldx array_data_ram+1,y
.load_low:
    lda array_data_ram,y
    rts
.write:
    sty array_index
    ldy #8
    jsr read_word_arg
    ldy array_index
    bit array_mode
    bvs .word_write
    cpx #0
    bne .range
    beq .store_low
.word_write:
    pha
    txa
.store_high:
    sta array_data_ram+1,y
    pla
.store_low:
    sta array_data_ram,y
    rts
.range:
array_range_error:
    ldy #err_array_range
array_access_error:
    tya
    jmp runtime_value_error

array_mode: !byte 0
array_index: !byte 0
array_base: !byte 0

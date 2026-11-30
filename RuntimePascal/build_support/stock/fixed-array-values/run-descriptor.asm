; A pool value uses the existing borrowed shape family. Bits 0..3
; select a page relative to string_concat_buffer, bit 6 selects word
; elements, and bit 7 selects an element write. The tagged bound
; distinguishes a linear pool cell from an owner-relative arena.
!if (<string_concat_buffer) | (>string_concat_buffer&15) | string_character_buffer-string_concat_buffer > $1000 {
    !error "Array value pages do not fit the borrowed shape"
}

; Convert an inclusive element bound to an inclusive byte bound.
; Y is zero for bytes or $40 for words. Keep Y for the caller.
!zone array_value_element_extent
array_value_element_extent:
    cpy #0
    beq .bytes
    cpy #$40
    bne .bad
    cpx #0
    bne .bad
    asl
    bcc +
    inx
+   ora #1
.bytes:
    cpx #2
    rts                         ; carry set for an out-of-range byte span
.bad:
    sec
    rts

; The generated operations share exact element and byte extents.
!zone require_array_value_extent
require_array_value_extent:
    sta array_value_element_low
    stx array_value_element_high
    sty array_value_width
    jsr array_value_element_extent
    bcc +
    jmp array_value_range
+   sta array_value_extent_low
    stx array_value_extent_high
    rts

; A/X carries the inclusive element span, Y the width. Two previously
; emitted source words are on the hardware stack in Array order.
!zone snapshot_array_actual
snapshot_array_actual:
    jsr require_array_value_extent
    bcs .done
    lda #13+array_value_run_stack_bias
    sta array_value_frame_min
    ldy #5+array_value_run_stack_bias
    jsr resolve_array_value_descriptor
    bcs .done
    jsr array_value_snapshot
    bcs .done
    ldy array_value_source_bound
    cpy #frame_array_bound
    bne .encode
    ldy array_value_width
    beq .encode
    sta string_right_address
    stx string_right_address+1
    lda array_value_extent_low
    ldx #0
    jsr array_value_swap_pool_words
    bcs .done
.encode:
    jsr encode_array_value_floor
    tsx
    sta $0106+array_value_run_stack_bias,x
    tya
    sta $0105+array_value_run_stack_bias,x
    lda array_value_element_low
    sta $0104+array_value_run_stack_bias,x
    lda array_value_element_high
    ora #array_value_bound_tag
    sta $0103+array_value_run_stack_bias,x
    tya
    tax
    lda string_value_floor
    clc
.done:
    rts

; Report the current cell's CPU offset in A and borrowed shape in Y.
encode_array_value_floor:
    lda string_value_floor_high
    and #$0f
    ora #array_reference
    ora array_value_width
    tay
    lda string_value_floor
    rts

; Y is the upper byte's stack offset at the generated entry, counting
; read_word_arg's own return. Add this routine's JSR return. Resolve
; each checked endpoint into the right-address scratch. A/X returns
; the inclusive byte extent and the original bound remains available.
!zone resolve_array_value_descriptor
resolve_array_value_descriptor:
    tya
    clc
    adc #2
    tay
    adc #2
    sta .shape_arg+1
    jsr read_word_arg
    cmp array_value_element_low
    bne .bad
    stx array_value_source_bound
    cpx #frame_array_bound
    beq .read_shape
    txa
    and #$fe
    beq .bound_high
    cmp #array_value_bound_tag
    bne .bad
.bound_high:
    txa
    and #1
    cmp array_value_element_high
    bne .bad
.read_shape:
.shape_arg:
    ldy #0
    jsr read_word_arg
    sta .base+1
    txa
    and #$f0
    eor #array_reference
    cmp array_value_width
    bne .bad
    txa
    ldy array_value_source_bound
    cpy #frame_array_bound
    beq .frame
    and #$0f
    cpy #array_value_bound_tag
    bcs .pool

    ; Check the complete logical span before resolving the owner pages.
    lsr
    tax
    lda #0
    rol
    sta .page+1
    lda slot_bits,x
    and module_slots
    beq .bad
    lda .base+1
    clc
    adc array_value_extent_low
.page:
    lda #0
    tay
    adc array_value_extent_high
    cmp #2
    bcs .bad
    txa
    ora #>array_upper_ram
    sta string_right_upper_page
    cpy #0
    bne .address
    txa
    ora #>array_data_ram
    bne .address
.bad:
    jmp array_value_range
.pool:
    ora #>string_concat_buffer
    sta string_right_address+1
    lda .base+1
    sta string_right_address
    lda array_value_extent_low
    ldx array_value_extent_high
    jsr validate_array_value_source
    bcc .linear
    rts
.frame:
    and #$0f
    bne .bad
    lda array_value_extent_high
    ora array_value_element_high
    bne .bad
    lda array_value_extent_low
    cmp #max_packed_frame_bytes
    bcs .bad
    lda .base+1
    ldx array_value_width
    beq .frame_start
    cmp #1
    bcc .bad
    sbc #1                      ; the first high byte precedes its low byte
.frame_start:
    tax
    sec
    sbc word_arg_sp
    bcc .bad
    cmp array_value_frame_min
    bcc .bad
    txa
    clc
    adc array_value_extent_low
    bcs .bad
    cmp run_stack
    bcc .frame_address
    bne .bad
.frame_address:
    stx .base+1
    lda #1
.address:
    sta string_right_address+1
.base:
    lda #0
    sta string_right_address
    cpy #frame_array_bound
    bne .extent
.linear:
    lda #0
    sta string_right_upper_page
.extent:
    lda array_value_extent_low
    ldx array_value_extent_high
    clc
    rts

array_value_element_low: !byte 0
array_value_element_high: !byte 0
array_value_width: !byte 0
array_value_extent_low: !byte 0
array_value_extent_high: !byte 0
array_value_source_bound: !byte 0
array_value_frame_min: !byte 0

; Called by the ordinary wide Array gate after reading the tagged
; bound. Check the entire pooled cell, then index its linear storage.
!zone array_value_access_gate
array_value_access_gate:
    txa
    and #1
    sta .bound_high+1
    lda wide_array_mode
    and #$30
    cmp #array_reference
    bne .bad
    lda wide_array_base
    sta string_right_address
    lda wide_array_mode
    and #$0f
    ora #>string_concat_buffer
    sta string_right_address+1
    lda wide_array_mode
    and #$40
    tay
    lda wide_array_bound
    ldx .bound_high+1
    jsr array_value_element_extent
    bcs .bad
    jsr validate_array_value_source
    bcs .done
    ldy #10+array_value_run_stack_bias
    jsr read_word_arg
.bound_high:
    cpx #0
    bcc .index
    bne .bad
    cmp wide_array_bound
    bcc .index
    bne .bad
.index:
    bit wide_array_mode
    bvc .offset
    asl
    bcc .offset
    inx
.offset:
    clc
    adc string_right_address
    sta ptr
    txa
    adc string_right_address+1
    sta ptr+1
    bit wide_array_mode
    bmi .write
    ldy #0
    ldx #0
    bvc .read
    iny
    lda (ptr),y
    tax
    dey
.read:
    lda (ptr),y
    clc
.done:
    rts
.write:
    ldy #8+array_value_run_stack_bias
    jsr read_word_arg
    ldy #0
    bit wide_array_mode
    bvs .word
    cpx #0
    bne .bad
    beq .store
.word:
    pha
    iny
    txa
    sta (ptr),y
    dey
    pla
.store:
    sta (ptr),y
    clc
    rts
.bad:
    jmp array_value_range

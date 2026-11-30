; Bounded string values borrow the high end of the Run string workspace.
; The low end belongs to the page stack used by concatenation. Keep each
; value within one page so existing byte string operations need no splice.

!if <string_concat_buffer | <string_character_buffer {
    !error "The Run string workspace must begin and end on page boundaries"
}

!ifndef string_value_external_floor {
string_value_floor: !word string_character_buffer
}
!ifndef string_value_floor_high {
    string_value_floor_high = string_value_floor+1
}

string_value_reset:
    lda #0
    ldx #>string_character_buffer
    jmp string_value_store_floor

; A is a declared capacity in 1..255. Return the address of the new,
; empty string in A/X. Its bytes remain live until the caller unwinds
; to a saved floor. Reserve checks both ends before changing memory.
!zone string_value_reserve
string_value_reserve:
    tax
    beq string_value_range_error
    ldy last_error
    bne string_value_range_error
    stx .capacity+1
    ldx string_value_floor_high
    lda string_value_floor
    beq .previous
    clc                         ; subtract the capacity and its length byte
.capacity:
    sbc #0
    bcs .check
.previous:
    dex
    lda .capacity+1
    eor #$ff
.check:
    cpx #>string_concat_buffer
    bcc .full
    cpx string_concat_page
    bcc .full
    beq .full
    sta string_value_floor
    sta .clear+1
    stx string_value_floor_high
    stx .clear+2
    ldy #0
.clear:
    sty $ffff
    clc
    rts
.full:
    lda #err_stack
    bne string_value_error

string_value_range_error:
    lda #err_array_range
string_value_error:
    sec
    jmp runtime_value_error

; A/X is a floor saved by the caller. Release is allowed during error
; cleanup and leaves the first reported Run error intact.
!zone string_value_release
string_value_release:
    cpx #>string_character_buffer
    bcc .direction
    bne string_value_range_error
    cmp #0
    bne string_value_range_error
.direction:
    cpx string_value_floor_high
    bcc string_value_range_error
    bne string_value_store_floor
    cmp string_value_floor
    bcc string_value_range_error
string_value_store_floor:
    sta string_value_floor
    stx string_value_floor_high
    clc
    rts

; Snapshot a resolved source before another actual can mutate it.
; A is the destination capacity, X the source capacity, and Y the
; physical page following the page at string_value_source. The source
; resolver supplies that page for either a contiguous or split span.
!zone string_value_snapshot
string_value_snapshot:
    sta .destination_capacity+1
    stx .source_capacity+1
    sty string_right_upper_page
    ldy last_error
    bne string_value_range_error
    lda (string_value_source),y
.source_capacity:
    cmp #0
    bcc .source_fits
    bne string_value_range_error
.source_fits:
    cmp .destination_capacity+1
    bcc .destination_fits
    bne string_value_range_error
.destination_fits:
    pha
    lda string_value_source
    sta string_right_address
    lda string_value_source+1
    sta string_right_address+1
.destination_capacity:
    lda #0
    jsr string_value_reserve
    bcs .failed
    sta string_left_address
    stx string_left_address+1
    pla
    tay
    iny                          ; zero encodes a copy of 256 bytes
    ; The destination never crosses a page. The source can continue in
    ; either the next physical page or the upper page of a DLL arena.
    jsr copy_string_bytes
    lda string_value_floor
    ldx string_value_floor_high
    rts
.failed:
    pla
    txa                         ; the failed reservation leaves X equal to zero
    rts

; A/X is a compiler-produced value address and Y its declared capacity.
; Check the live workspace and the page extent before a string operation.
; Preserve the descriptor registers and return carry set on failure.
!zone string_value_span
string_value_span:
    cpx string_value_floor_high
    bcc .bad
    bne .end
    cmp string_value_floor
    bcc .bad
.end:
    cpx #>string_character_buffer
    bcs .bad
    sty .capacity+1
    pha
    clc
.capacity:
    adc #0
    pla
    rts
.bad:
    sec
    rts

!ifdef string_pool_dereference {
; Scalar var handles carry a physical pool page in X and the character
; offset in A. Check that the preceding byte is also in the live pool.
!if * <> string_pool_dereference { !error "Pool scalar dereference entry moved" }
!zone dereference_pool_character
    tay
    beq .invalid
    lda wide_array_mode
    asl                          ; compare the mode without its write bit
    cmp #(array_pointer_read|array_pointer_borrowed|array_scalar_reference)*2
    bne .invalid
    dey
    tya
    ldy #1
    jsr string_value_span
    bcs .invalid
    sta ptr
    stx ptr+1
    ldx #0
    jmp string_pool_byte_io
.invalid:
    jmp invalid_pointer

; Both the string and scalar gates check the value before writing it.
!if * <> string_pool_write_byte { !error "Pool character write entry moved" }
!zone write_pool_character
    sty wide_array_base
    ldy #8
    jsr read_word_arg
    cpx #0
    bne .range
    ldy wide_array_base
    sta (ptr),y
    rts
.range:
    jmp string_range_error
}

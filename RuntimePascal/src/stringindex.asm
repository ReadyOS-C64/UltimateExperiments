; The wide provider banks BASIC out before it reads the string header.
!zone check_string_index
check_string_index:
    cpx #0
    bne .invalid
    cmp #1
    bcc .invalid
    pha
    bit wide_array_mode
    bvs .wrong_mode
    lda wide_array_mode
    and #1
    beq .lower
    lda #>array_upper_ram
    bne .page
.lower:
    lda #>array_data_ram
.page:
    ora wide_array_slot
    sta .read_length+2
    ldy wide_array_base
    pla
.read_length:
    cmp array_data_ram,y
    beq .valid
    bcs .invalid
.valid:
    clc
    rts
.wrong_mode:
    pla
.invalid:
    sec
    rts

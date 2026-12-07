; Stable entry vector for 6510 programs emitted by the resident compiler.
!cpu 6510
* = $0801
!word $080b, 10
!byte $9e
!text "2061"
!byte 0
!word 0
    jmp native_boot

!fill $0820-*, 0
op_vector:
    jmp cow_exit            ; The compiler emits an absolute JMP for moo.
    jmp move_left
    jmp move_right
    jmp indirect
    jmp cow_char
    jmp subtract_one
    jmp add_one
    jmp test_cell           ; Used by a compiled MOO.
    jmp clear_cell
    jmp cow_save
    jmp cow_print
    jmp cow_read
    jmp cow_exit            ; Shared exit, even from an I/O subroutine.
    jmp add_delta
    jmp move_left_run
    jmp move_right_run

arg_ptr = $f7
destination_ptr = $f9

native_boot:
    cld
    tsx
    stx caller_sp
    ldx #0
    txa
-   sta cow_tape,x
    inx
    bne -
    stx cow_saved_valid
    jsr cow_device_init
    ldx #0
    jmp native_code
cow_exit:
    ldx caller_sp
    txs
    rts

move_left:
    cpx #0
    beq cow_exit
    dex
    rts
move_right:
    inx
    beq cow_exit
    rts
subtract_one:
    dec cow_tape,x
    rts
add_one:
    inc cow_tape,x
    rts
test_cell:
    lda cow_tape,x
    rts
clear_cell:
    lda #0
    sta cow_tape,x
    rts

; Read the byte after the caller's JSR, and advance its return address over it.
argument:
    stx argument_x
    tsx
    lda $0103,x
    sta arg_ptr
    lda $0104,x
    sta arg_ptr+1
    inc $0103,x
    bne +
    inc $0104,x
+   ldy #1
    lda (arg_ptr),y
    ldx argument_x
    rts

add_delta:
    jsr argument
    clc
    adc cow_tape,x
    sta cow_tape,x
    rts
move_left_run:
    jsr argument
    sta amount
    txa
    sec
    sbc amount
    bcc cow_exit
    tax
    rts
move_right_run:
    jsr argument
    sta amount
    txa
    clc
    adc amount
    bcs cow_exit
    tax
    rts

; mOO has an inline backward-loop address for dynamic opcode zero.
indirect:
    lda cow_tape,x
    sta amount
    pla
    sta arg_ptr
    pla
    sta arg_ptr+1
    lda amount
    bne dispatch_indirect
    ldy #1
    lda (arg_ptr),y
    sta destination_ptr
    iny
    lda (arg_ptr),y
    sta destination_ptr+1
    jmp (destination_ptr)
dispatch_indirect:
    cmp #12
    bcs bad_indirect
    cmp #3
    beq bad_indirect
    lda arg_ptr
    clc
    adc #2
    tay
    lda arg_ptr+1
    adc #0
    pha
    tya
    pha
    lda amount
    cmp #7
    bne +
    rts                     ; The current cell is nonzero, so MOO falls through.
+   asl
    adc amount              ; ASL cannot carry for these small opcodes.
    adc #<(op_vector-1)
    tay
    lda #>(op_vector-1)
    pha
    tya
    pha
    rts
bad_indirect:
    jmp cow_exit

caller_sp: !byte 0
argument_x: !byte 0
amount: !byte 0

!source "tape.asm"
!if DEVICE = 0 { !source "console.asm" }
!if DEVICE = 1 { !source "pasture.asm" }
!if DEVICE = 2 { !source "native/c64_io.asm" }
native_code:

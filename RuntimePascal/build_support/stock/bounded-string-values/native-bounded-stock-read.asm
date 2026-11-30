; The driver has checked and expanded the Parse prelude. Read the next
; blocks of the same open file through the same call-name staging pages.
* = read_bounded_compiler_extension
!zone read_bounded_compiler_extension
    ldy #0
    jsr .part
    bcs .done
    ldy #1
!ifdef native_fixed_array_compiler {
    jsr .part
    bcs .done
    ldy #2
}
.part:
    sty .seal_index+1
    ldx .end_page,y
    dex
    stx .low+2
    stx .high+2
    inx
    lda #>bounded_compiler_stage
    jsr read_record_pages_at
    bcs .done
    tya
    bne .bad
    sta dma_c64
.seal_index:
    ldx #0
.low:
    lda $fffe
    cmp .seal_low,x
    bne .bad
.high:
    lda $ffff
    cmp .seal_high,x
    bne .bad
    lda #>bounded_compiler_stage
    sta dma_c64+1
    lda .end_page,x
    tax
    jsr check_record_packet
    bcs .done
    jmp unpack_bounded_compiler
.bad:
    sec
.done:
    rts
.end_page:  !byte >bounded_compiler_packet_end,>bounded_compiler_tail_end
!ifdef native_fixed_array_compiler { !byte >fixed_array_compiler_packet_end }
.seal_low:  !byte bounded_compiler_seal_low,bounded_compiler_tail_seal_low
!ifdef native_fixed_array_compiler { !byte fixed_array_compiler_seal_low }
.seal_high: !byte bounded_compiler_seal_high,bounded_compiler_tail_seal_high
!ifdef native_fixed_array_compiler { !byte fixed_array_compiler_seal_high }
    !if * > array_initial_work { !error "Bounded stock reader crosses the parked Parse pages" }

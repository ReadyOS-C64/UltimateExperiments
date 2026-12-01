; An independent C64 app. Build with -Drp_app_hosted=1 for ReadyOS.
!cpu 6510
!source "applib/rp_app.inc"

!if rp_app_hosted = 0 {
    * = $0801
    +rp_app_basic
}

* = $1000
+rp_app_entry demo_cold,demo_resume,demo_suspend

!macro require_clear {
    bcc +
    jmp demo_fault
+
}

!macro require_equal .value {
    cmp #.value
    beq +
    jmp demo_fault
+
}

!zone demo_cold
demo_cold:
    jsr rp_reu_init
    bcc .claim
    cmp #rp_reu_no_device
    bne demo_fault_near
    ldx #<no_device
    ldy #>no_device
    jmp demo_say
.claim:
    inc demo_cold_count
    !if rp_app_hosted {
        jsr demo_tail_save
    }
    lda #0
    jsr rp_reu_claim
    bcc .leased
    cmp #rp_reu_full
    bne demo_fault_near
    ldx #<no_bank
    ldy #>no_bank
    !if rp_app_hosted {
        jsr demo_say
        jmp demo_wait
    } else {
        jmp demo_say
    }
.leased:
    sta demo_bank
    lda #0
    jsr rp_reu_claim
    +require_clear
    cmp demo_bank
    bne demo_fault_near

    jsr demo_fill_buffer
    lda #0
    jsr rp_reu_stash
    +require_clear

    ; A span crossing the current lease boundary must leave both banks intact.
    lda #$ff
    sta rp_reu_offset
    sta rp_reu_offset+1
    lda #0
    jsr rp_reu_stash
    bcc demo_fault_near
    +require_equal rp_reu_bad_span

    jsr demo_read
    !if rp_app_hosted {
        ldx #<hosted_cold
        ldy #>hosted_cold
        jsr demo_say
        jmp demo_wait
    } else {
        jsr demo_test_pool
        ldx #<standalone_done
        ldy #>standalone_done
        jmp demo_say
    }

demo_fault_near:
    jmp demo_fault

!zone demo_resume
demo_resume:
    jsr rp_reu_init
    +require_clear
    lda demo_cold_count
    +require_equal 1
    lda demo_suspend_count
    +require_equal 1
    !if rp_app_hosted {
        jsr demo_tail_read
        lda demo_bank
        cmp #$ff
        bne +
        inc demo_warm_count
        ldx #<hosted_tail
        ldy #>hosted_tail
        jsr demo_say
        jmp demo_wait
+
    }
    lda #0
    jsr rp_reu_bank
    +require_clear
    cmp demo_bank
    beq +
    jmp demo_fault
+
    jsr demo_read
    jsr demo_release
    inc demo_warm_count
    ldx #<hosted_warm
    ldy #>hosted_warm
    jsr demo_say
    jmp demo_wait

demo_suspend:
    inc demo_suspend_count
    rts

demo_wait:
    jsr $ffe4
    cmp #2
    bne demo_wait
    jmp rp_app_suspend

!zone demo_read
demo_read:
    jsr demo_clear_buffer
    lda #0
    jsr rp_reu_fetch
    +require_clear
    jmp demo_check_buffer

!if rp_app_hosted {
demo_tail_save:
    jsr demo_fill_buffer
    jsr demo_tail_offset
    jsr rp_reu_tail_stash
    +require_clear
    inc rp_reu_offset
    jsr rp_reu_tail_stash
    bcs +
    jmp demo_fault
+
    +require_equal rp_reu_bad_span
    rts

demo_tail_read:
    jsr demo_clear_buffer
    jsr demo_tail_offset
    jsr rp_reu_tail_fetch
    +require_clear
    jmp demo_check_buffer

demo_tail_offset:
    lda #<$49fc
    sta rp_reu_offset
    lda #>$49fc
    sta rp_reu_offset+1
    rts
}

demo_clear_buffer:
    jsr demo_buffer_address
    lda #0
    ldx #3
.clear:
    sta demo_buffer,x
    dex
    bpl .clear
    rts

demo_fill_buffer:
    jsr demo_buffer_address
    ldx #3
.fill:
    lda demo_expected,x
    sta demo_buffer,x
    dex
    bpl .fill
    rts

demo_check_buffer:
    ldx #3
.check:
    lda demo_buffer,x
    cmp demo_expected,x
    beq +
    jmp demo_fault
+
    dex
    bpl .check
    rts

demo_buffer_address:
    lda #<demo_buffer
    sta rp_reu_addr
    lda #>demo_buffer
    sta rp_reu_addr+1
    lda #<$80f0
    sta rp_reu_offset
    lda #>$80f0
    sta rp_reu_offset+1
    lda #4
    sta rp_reu_length
    lda #0
    sta rp_reu_length+1
    rts

demo_release:
    lda #0
    jsr rp_reu_release
    +require_clear
    lda #0
    jsr rp_reu_bank
    bcs +
    jmp demo_fault
+
    +require_equal rp_reu_not_claimed
    rts

!if rp_app_hosted = 0 {
demo_test_pool:
    lda #1
    jsr rp_reu_claim
    +require_clear
    sta demo_second_bank
    cmp demo_bank
    bne +
    jmp demo_fault
+
    lda #1
    jsr rp_reu_release
    +require_clear
    lda #1
    jsr rp_reu_claim
    +require_clear
    cmp demo_second_bank
    beq +
    jmp demo_fault
+
    lda #1
    jsr rp_reu_release
    +require_clear
    jmp demo_release
}

demo_fault:
    lda #1
    sta demo_failed
    ldx #<error_text
    ldy #>error_text
    jsr demo_say
    jmp *

!zone demo_say
demo_say:
    stx .get+1
    sty .get+2
    lda #$93
    jsr $ffd2
    ldx #0
.get:
    lda $ffff,x
    beq .printed
    jsr $ffd2
    inx
    bne .get
.printed:
    rts

demo_cold_count: !byte 0
demo_suspend_count: !byte 0
demo_warm_count: !byte 0
demo_failed: !byte 0
demo_bank: !byte $ff
demo_second_bank: !byte $ff
demo_buffer: !fill 4,0
demo_expected: !byte $31,$65,$58,$a7
standalone_done: !text "APP REU OK",0
hosted_cold: !text "APP COLD - CTRL-B SUSPENDS",0
hosted_warm: !text "APP RESUMED AND RELEASED",0
hosted_tail: !text "APP RESUMED WITH REU TAIL",0
no_device: !text "APP NO REU",0
no_bank: !text "APP NEEDS A FREE REU BANK",0
error_text: !text "APP LIB ERROR",0

!source "applib/rp_reu.asm"

!if * > rp_os_app_end { !error "Demo exceeds the ReadyOS snapshot" }

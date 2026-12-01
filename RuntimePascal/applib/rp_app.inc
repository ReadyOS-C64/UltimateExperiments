; Runtime Pascal independent ACME application entry. Include once at file scope.
!ifndef rp_app_api {
rp_app_api = 1
!ifndef rp_app_hosted { rp_app_hosted = 0 }

rp_os_run = $c806
rp_os_return = $c80c
rp_os_target = $c820
rp_os_token = $c834
rp_os_drive = $c839
rp_os_control = $c83b
rp_os_app_begin = $1000
rp_os_app_end = $c600
rp_os_snapshot_tail = $b600
rp_os_types = $b640
rp_os_map = $b740
rp_os_token_apps = $be00
rp_os_apps = $ba00
rp_os_resources = $c240

!macro rp_app_basic {
    !if * <> $0801 { !error "BASIC launcher must begin at $0801" }
    !word .end_line, 10
    !byte $9e
    !text "4096"
    !byte 0
.end_line:
    !word 0
}

; Check the stable shim entries before using any hosted address. The REU
; library separately validates the schema and live snapshot ownership.
!macro rp_check_shim .invalid {
    lda rp_os_run
    cmp #$4c
    bne .invalid
    lda rp_os_run+1
    bne .invalid
    lda rp_os_run+2
    cmp #>rp_os_app_begin
    bne .invalid
    lda rp_os_return
    cmp #$4c
    bne .invalid
    lda rp_os_token
    beq .invalid
}

!macro rp_app_map {
    lda $00
    ora #7
    sta $00
    lda $01
    and #$f8
    ora #6
    sta $01
}

; The compiler also emits this entry into a new image. Symbol references
; allow that template and the running application's entry in one assembly.
!macro rp_app_readyos_entry .cold, .resume, .before_suspend, ~.suspend, ~.no_host, ~.cookie {
    !if * <> rp_os_app_begin { !error "App entry must begin at $1000" }
    cld
    +rp_check_shim .invalid
    ldx #$ff
    txs
    +rp_app_map
    lda .cookie_data
    cmp #$a7
    bne .initialize
    lda .cookie_data+1
    cmp #$58
    bne .initialize
    jsr .resume
    jmp .suspend_here
.initialize:
    jsr .cold
.suspend = *
.suspend_here:
    jsr .before_suspend
    lda #$a7
    sta .cookie_data
    lda #$58
    sta .cookie_data+1
    cld
    +rp_app_map
    jmp rp_os_return
.no_host = *
.invalid:
    sec
    rts
.cookie = *
.cookie_data:
    !word 0
}

!macro rp_app_standalone_entry .cold {
    !if * <> rp_os_app_begin { !error "App entry must begin at $1000" }
    cld
    lda $00
    pha
    lda $01
    pha
    +rp_app_map
    jsr .cold
    tay
    pla
    sta $01
    pla
    sta $00
    tya
    cld
    clc
    rts
}

; cold, resume and before_suspend are subroutines. Hosted entry owns a fresh
; stack. Calling rp_app_suspend discards call frames through the shim. On
; standalone, a handler's RTS returns to BASIC and suspend returns carry set.
!macro rp_app_entry .cold, .resume, .before_suspend {
    !if * <> rp_os_app_begin { !error "App entry must begin at $1000" }
rp_app_start:
    !if rp_app_hosted {
        +rp_app_readyos_entry .cold, .resume, .before_suspend, ~rp_app_suspend, ~rp_app_no_host, ~rp_app_cookie
    } else {
        +rp_app_standalone_entry .cold
rp_app_suspend:
        sec
        rts
    }
}
}

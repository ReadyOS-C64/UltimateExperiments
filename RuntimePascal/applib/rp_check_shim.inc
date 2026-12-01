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

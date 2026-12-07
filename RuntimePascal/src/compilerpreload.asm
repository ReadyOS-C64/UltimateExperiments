; Cold-start code for the signed standalone profile. Load and validate
; the checked compiler companion before runtime_init opens the shell.
!zone preload_compiler_stock
preload_compiler_stock:
    ; Standalone enters from BASIC with $01 = $37. Match Build's $36
    ; mapping while the installed support reader is running.
    dec $01
    ldx #phase_transfer_record_loader
    lda #$91
    jsr transfer_phase_data
    jsr record_stock_file_entry
    inc $01
    bcs .failed
!ifndef stock_rprstj_page { inc standalone_seeded }
    rts
.failed:
    ; Return the loader carry directly to the caller of runtime_init.
    pla
    pla
    rts

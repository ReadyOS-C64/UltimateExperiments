!zone restore_named_strings_from_disk
restore_named_strings_from_disk:
    bit named_strings_available
    bmi .ready
    jmp load_comparison_file
.ready:
    rts

; Only compile while the cold loader or resume paths have a valid worker.
!zone build_with_named_strings
build_with_named_strings:
    bit named_strings_available
    bmi .ready
    jmp provider_stock_failure
.ready:
    jmp compile_current

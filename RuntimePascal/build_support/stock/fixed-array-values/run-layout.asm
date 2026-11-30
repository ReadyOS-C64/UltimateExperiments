; Bound markers reserved for byte and word array cells in the Run pool.
; Bit zero remains the high bit of a byte array's inclusive element span.
array_value_bound_tag = $c2

; The banked Run veneer saves flags and the CPU port, then makes a JSR.
; Flat diagnostic fixtures can still call the worker without the veneer.
!ifndef array_value_run_stack_bias {
    array_value_run_stack_bias = 0
}

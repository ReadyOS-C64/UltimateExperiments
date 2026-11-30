; These loans start after the indexed/string checkout completes.
; Its original input is now idle and its loader has returned.
array_value_stock_ram = string_concat_buffer+$300
array_value_stock_end = array_value_stock_ram+$400
!ifdef native_fixed_array_admission {
!ifdef record_aggregate_run_loan {
    array_value_checkout_ram = fixed_array_bundle_checkout_ram+$100
    array_value_checkout_end = array_value_checkout_ram+$120
} else {
    array_value_checkout_ram = fixed_array_bundle_checkout_ram
    array_value_checkout_end = array_value_checkout_ram+$200
}
} else {
    array_value_checkout_ram = array_value_stock_end
    array_value_checkout_end = array_value_checkout_ram+$200
}
array_value_checkout_stage = array_value_checkout_end
array_value_gateway_ram = buffer_gate_image+run_support_size
array_value_gateway_limit = $4b7b
!ifdef fixed_array_compiler_limit {
    ; The compiler's Record layout survives Run on standalone.
    array_value_worker_ram = fixed_array_compiler_limit
} else {
    array_value_worker_ram = $f600
}
array_value_worker_limit = $fc00
array_value_run_stack_bias = 4
!if hosted {
    run_stock_name = "RPARRH,S"
!ifdef native_fixed_array_admission {
    array_value_stock_reu = indexed_string_stock_reu+indexed_string_stock_bytes
} else {
    array_value_stock_reu = indexed_string_stock_reu+$400
}
    array_value_checkout_reu = array_value_stock_reu+$400
} else {
    run_stock_name = "RPARRS,S"
    array_value_stock_reu = indexed_string_stock_reu-$400
    array_value_checkout_reu = array_value_stock_reu-$100
}

!if <array_value_stock_ram | array_value_checkout_stage+$100 > string_character_buffer {
    !error "Fixed-array checkout needs idle page-aligned string scratch"
}
!if array_value_gateway_ram >= array_value_gateway_limit {
    !error "Fixed-array gateways cross the ReadyOS word-copy slot"
}
!if array_value_stock_reu < asm_macro_text_reu | array_value_stock_reu+$400 > asm_macro_text_reu+asm_macro_text_bytes {
    !error "Fixed-array cache must stay within retired expansion text"
}
!if array_value_checkout_reu < asm_macro_text_reu | array_value_checkout_reu+$100 > asm_macro_text_reu+asm_macro_text_bytes {
    !error "Fixed-array installer seed must stay within retired expansion text"
}
!if hosted {
!ifdef native_fixed_array_admission {
    !if array_value_stock_reu+$400 > $7900 {
        !error "Fixed-array cache crosses ReadyOS immutable compiler stock"
    }
} else {
    !if array_value_checkout_reu+$100 > $7900 {
        !error "Fixed-array cache crosses ReadyOS immutable compiler stock"
    }
}
}

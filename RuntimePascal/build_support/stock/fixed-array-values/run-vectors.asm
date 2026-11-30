    !if <* <> 0 { !error "Fixed-array Run vectors must start on a page" }
    jmp snapshot_array_actual
    jmp reserve_array_result
    jmp copy_array_result
    jmp array_value_access_gate

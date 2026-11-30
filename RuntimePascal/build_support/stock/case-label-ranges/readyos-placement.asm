; Build already restores the shell packet before printing any result.
; Leave the earlier indexed-gateway loan and the shell's live code alone.
case_range_worker_ram = result
case_range_worker_limit = host_shell_end
compare_case_label = case_range_worker_ram
remember_case_label = case_range_worker_ram+$30
case_label_error = case_range_worker_ram+$85

!ifdef readyos_saved_results {
    indexed_parse_pages = 4
} else {
    indexed_parse_pages = 2
}
indexed_parse_end = indexed_parse_stage+indexed_parse_pages*$100
!if case_range_worker_ram < indexed_gateway_loan_ram+$100 { !error "case worker crosses the indexed gateway loan" }
!if indexed_parse_end > compiler_key_ram { !error "range stock staging crosses the call-key codec" }

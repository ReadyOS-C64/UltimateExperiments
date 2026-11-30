; Read each descriptor forward while writing the DMA registers backward.
!macro assignment_descriptor .cpu,.reu,.length {
    !byte .length,1,>.reu,<.reu,>.cpu,<.cpu
}
record_assignment_transfer_descriptors:
    +assignment_descriptor record_assignment_parse_ram,record_assignment_stock_reu,record_assignment_parse_limit-record_assignment_parse_ram
!ifdef native_string_header_stock {
    +assignment_descriptor record_result_fields_ram,record_assignment_stock_reu+$200,record_result_fields_bytes
    +assignment_descriptor string_compare_ram,routine_string_stock_reu,heap_state-string_compare_ram
}
    +assignment_descriptor record_assignment_emit_ram,record_assignment_stock_reu+$100,record_assignment_emit_bytes
!ifndef native_string_header_stock {
    +assignment_descriptor record_result_fields_ram,record_assignment_stock_reu+$200,record_result_fields_bytes
}

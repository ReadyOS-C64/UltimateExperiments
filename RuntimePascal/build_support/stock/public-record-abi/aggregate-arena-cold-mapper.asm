.transfer_page:
record_stock_page_transfer = .transfer_page
    txa
    cmp #record_file_pages-record_arena_packet_pages
    bcs .park_record_arena_page
    cmp #record_file_pages-record_arena_stock_pages
    bcs .park_record_field_page
    ldy #.run_count-1
-   cmp .first_page,y
    bcs +
    dey
    bpl -
+   adc .page_delta,y
    bne .destination

; Each run changes the REU page by the same amount as the file page.
.first_page:
    !byte 0
    !byte record_stock_pages,record_stock_pages+4,record_stock_pages+5
    !byte record_stock_pages+6,record_stock_pages+7
    !byte record_stock_pages+record_parameter_pages,record_stock_pages+record_parameter_pages+1
    !byte record_qualifier_file_end,record_qualifier_file_end+1
    !byte record_value_file_start,record_value_file_start+record_value_base_pages
    !byte .bounded_middle_file,.bounded_tail_file
.run_count = *-.first_page
.bounded_middle_file = record_value_file_start+record_value_base_pages+3+bounded_signature_head_pages
.bounded_tail_file = .bounded_middle_file+bounded_signature_middle_pages
!macro reu_page_delta .file_page,.reu_page {
    !byte (.reu_page-.file_page-1)&$ff
}
.page_delta:
    +reu_page_delta 0,>local_record_tool_reu
    +reu_page_delta record_stock_pages,>record_parameter_tool_reu
    +reu_page_delta record_stock_pages+4,>record_result_reu
    +reu_page_delta record_stock_pages+5,>record_external_select_reu
    +reu_page_delta record_stock_pages+6,>record_external_term_reu
    +reu_page_delta record_stock_pages+7,>record_implicit_reu
    +reu_page_delta record_stock_pages+record_parameter_pages,>schema_qualifier_reu
    +reu_page_delta record_stock_pages+record_parameter_pages+1,>(schema_qualifier_reu+schema_qualifier_packed_ram-schema_qualifier_ram)
    +reu_page_delta record_qualifier_file_end,>schema_publisher_reu
    +reu_page_delta record_qualifier_file_end+1,(>schema_publisher_reu)+schema_publisher_suffix_page
    +reu_page_delta record_value_file_start,>record_value_stock_reu
    +reu_page_delta record_value_file_start+record_value_base_pages,>record_assignment_stock_reu
    +reu_page_delta .bounded_middle_file,>bounded_signature_cold_middle_reu
    +reu_page_delta .bounded_tail_file,>bounded_signature_cold_tail_reu
    !if *-.page_delta <> .run_count { !error "Record compiler stock page tables differ" }

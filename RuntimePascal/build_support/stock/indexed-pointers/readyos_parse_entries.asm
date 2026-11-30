indexed_parse_operand = statement_code_page
indexed_parse_store = statement_code_page+$13
!ifdef indexed_pointer_results {
    indexed_parse_var_actual = statement_code_page+$21
    indexed_parse_compare = statement_code_page+$32
    indexed_parse_call_compare = statement_code_page+$3c
    indexed_parse_result = indexed_parse_argument_ram
} else {
    indexed_parse_var_actual = statement_code_page+$39
    indexed_parse_compare = statement_code_page+$4b
}

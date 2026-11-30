; Parse and Emit share the upper DLL pairs for their compiler tables.
park_compiler_tables:
    lda #>statement_workspace
    ldy #>parse_lookup_ram
    jmp park_execution_range

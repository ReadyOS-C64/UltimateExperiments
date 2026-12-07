"""Stage the low native RPOVAR veneers within standalone typed Parse."""

def replace(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"Unexpected private VAR hook in {path}: {before!r}")
    path.write_text(text.replace(before, after))


def configure_standalone_var_transport(source):
    """Keep native RHS parsing independent of typed-call checkout."""
    typed = source / "typedparse.asm"
    before = """    jsr name
    jsr indexed_parse_var_actual
    cmp #'^'
    beq .pointer
!if public_pointer_var_calls {
    cmp #'('
    beq .pointer
}
    cmp #'.'
    beq .qualified
    jsr lookup_parameter
    bcs .owned
    lda parameter_kinds,x
    eor .kind
    beq .forward
    cmp #8
    beq .frame
    jmp borrowed_element_argument
.forward:
    jmp reference_parameter_argument
.pointer:
    jmp pointer_reference_term
.owned:
"""
    after = """    jsr name
    tsx
    lda $0103,x
    ldy #0
    ldx #$8a
    jsr ordinal_compiler_scoped
    bcs .private_error
    jmp (ordinal_import_row)
.private_error:
    jmp abort
private_ordinal_var_return:
    rts
"""
    replace(typed, before, after)
    replace(typed, """.qualified:
    jmp compile_qualified_reference
.alias:
""", ".alias:\n")
    replace(typed, """.scalar_local:
    lda local_for_controls
""", """.scalar_local:
compile_validated_ordinal_local_reference = *
    lda local_for_controls
""")
    replace(typed, """.frame:
    lda #1
    jmp reference_parameter_argument
""", """.frame:
private_ordinal_native_frame = *
    lda #1
    jmp reference_parameter_argument
""")
    # Assignment can precede the first call, so use the always-mounted high Parse tool.
    replace(source / "arrayparse.asm", "parse_array_value:\n", """!zone parse_private_ordinal_reference_rhs
parse_private_ordinal_reference_rhs:
    ldy #$f8
    ldx #$8a
    jsr ordinal_compiler_scoped
    bcc parse_array_value
    jmp abort
parse_array_value:
""")
    replace(source / "parsepointer.asm", """    jsr parse_array_value
    jmp .finish
""", """    jsr parse_private_ordinal_reference_rhs
    jmp .finish
""")

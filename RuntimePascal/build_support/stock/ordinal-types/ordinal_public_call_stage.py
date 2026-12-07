"""Route native typed Parse and Generate through scoped ordinal services."""

from os import environ
from pathlib import Path
from ordinal_callable_signed_emit import replace


HERE = Path(__file__).resolve().parent


def configure_public_ordinal_arguments(source, *, scope="ordinal_compiler_scoped",
                                       veneer_in_main_parse=False,
                                       reclaim_reference_body=False,
                                       qualified_names=False, private_vars=False):
    """Install typed-call wrappers in the selected checked Parse image."""
    typed = source / "typedparse.asm"
    replace(typed, "parse_signature_arguments:\n    jsr enter_expression\n",
            "parse_signature_arguments:\n    jsr enter_public_ordinal_arguments\n")
    targets = [candidate for candidate in (typed, source / "recordparameters.asm")
               if candidate.exists() and "    jmp typed_scalar_argument\n" in candidate.read_text()]
    if len(targets) != 1:
        raise ValueError("Expected one signed ordinal scalar argument hook")
    replace(targets[0], "    jmp typed_scalar_argument\n", "    jmp parse_public_ordinal_actual\n")
    layout = source / "main.asm"
    nominal = private_vars or environ.get("SIGNED_RUNTIME_ORDINAL_NOMINAL") == "1"
    if (qualified_names and environ.get("SIGNED_RUNTIME_ORDINAL_EXTENSION") == "1"
            and "ordinal_public_parse_extension_enabled =" not in layout.read_text()):
        layout.write_text("ordinal_public_parse_extension_enabled = 1\n"
                          "stock_rpopar_page = $50\n" + layout.read_text())
    with layout.open("a") as assembler:
        assembler.write("""
; Parse only reads the registry's two-byte cells. Link can reuse the
; other validation bytes after the last active argument frame returns.
ordinal_import_gate_by_depth = ordinal_import_row+6
!if ordinal_import_gate_by_depth < typed_registry_cell+2 | ordinal_import_gate_by_depth+max_expression_depth > validation_work_end {
    !error "Ordinal call frames cross the typed registry cell or Link scratch"
}
""")
        if nominal:
            assembler.write("\nordinal_public_nominal_actual = $dbfb\n")
        if qualified_names:
            assembler.write("\nordinal_public_names = 1\n")
    if qualified_names and not reclaim_reference_body:
        loader = source / "recordstockloader.asm"
        unpack = "    and #$f8\n    sta $01\n    jsr unpack_staged_block\n"
        if unpack in loader.read_text():
            replace(loader, unpack, unpack.replace("unpack_staged_block", "unpack_two_staged_blocks"))
    name = "ordinal-public-typed-arguments.asm"
    body = (HERE / name).read_text().replace("ordinal_compiler_scoped", scope)
    if qualified_names and nominal:
        with layout.open("a") as assembler:
            assembler.write("\nordinal_public_nominal_result = $dbfc\n")
    include = f'    !source "src/{name}"\n'
    if reclaim_reference_body:
        if veneer_in_main_parse:
            raise ValueError("The ordinal Parse veneers need one execution location")
        # Record host always installs select_record_argument before revealing
        # typed Parse. Preserve its entry and the independently used pointer
        # and owned-reference continuations.
        install = (source / "localrecordvalue.asm").read_text()
        if "    lda #<select_record_argument\n    sta compile_reference_argument+1\n" not in install:
            raise ValueError("ReadyOS typed Parse requires the Record argument dispatcher")
        # Move the checked input four bytes towards the end of its in-place
        # slot. Its final fragment shares the fixed library seed partition.
        replace(layout, "host_library_token_bytes = $4ec\n",
                "host_library_token_bytes = $4f0\n")
        extent = "$165-pointer_postfix-2*public_pointer_use-2*hosted*public_pointer_use+hosted"
        replace(layout, f"typed_parse_bytes = {extent}\n", f"typed_parse_bytes = {extent}-4\n")
        state = body.index("ordinal_parse_lane_started:")
        code = body[:state]
        code = code.replace("!zone ordinal_public_parse_arguments\n",
                            "!zone ordinal_public_parse_arguments {\n", 1)
        (source / name).write_text(code + "}\n")
        typed_code = typed.read_text()
        start = typed_code.index("compile_reference_argument:\n") + len("compile_reference_argument:\n")
        end = typed_code.index(".pointer:\n", start)
        typed.write_text(typed_code[:start] + "    jmp syntax\n" +
                         include + typed_code[end:])
        replace(typed, ".qualified:\n    jmp compile_qualified_reference\n", "")
        replace(typed, ".frame:\n    lda #1\n    jmp reference_parameter_argument\n",
                ".frame:\nreadyos_frame_reference = *\n"
                "    lda #1\n    jmp reference_parameter_argument\n")
        if private_vars:
            from ordinal_private_var_stock import configure_readyos_private_var

            configure_readyos_private_var(source)
        with typed.open("a") as module:
            module.write("\n" + body[state:])
    elif veneer_in_main_parse:
        (source / name).write_text(body)
        replace(layout, "}\nend_parser:\n", include + "}\nend_parser:\n")
    else:
        (source / name).write_text(body)
        with typed.open("a") as module:
            module.write("\n" + include)

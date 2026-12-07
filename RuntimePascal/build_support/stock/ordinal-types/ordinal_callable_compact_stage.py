"""Stage signed private callable Parse without changing the private release."""

from os import environ

from ordinal_callable_parse_sizing import (
    ORDINAL_CALLABLE_SCRATCH, ORDINAL_CALLABLE_WORK, QUALIFIER_LIMIT, signed_worker,
)
from ordinal_parse_stock import LOAN_END, WORKER_RAM, replace_once
from ordinal_public_parse_extension import split_name_scanner
from ordinal_typed_loop_stage import configure_loops, endpoint_complete, endpoint_expression, route_parse
from ordinal_private_parse_stage import (
    COMPACT_WORKER_RAM, HERE, NAMED_CONSTANT, ROUTES, assemble_compact_scope, assemble_phase,
    configure_ordinal_locals,
)


SITE_RAM = 0xD230
SITE_LIMIT = 0xD270
NATIVE_RESULT_LIMIT = 0xD2A0
NATIVE_TARGETS = 0xDF5B
PUBLIC_GATE_RAM = 0xFEE0
CALLABLE_ROUTES = (
    ("callable_name_site", "read_ordinal_callable_name"),
    ("callable_formal_site", "read_ordinal_formal_type"),
    ("callable_result_site", "read_ordinal_result_type"),
    ("callable_public_site", "read_public_scalar_header"),
    ("callable_external_site", "read_external_scalar_header"),
    ("callable_body_site", "record_ordinal_callable_header"),
    ("callable_formal_operand_site", "read_ordinal_formal_operand"),
    ("callable_formal_width_site", "read_ordinal_formal_condition_type"),
    ("callable_arguments_site", "parse_ordinal_local_arguments"),
    ("callable_enter_site", "enter_ordinal_scalar_call"),
    ("callable_actual_site", "parse_ordinal_actual_expression"),
    ("callable_exit_site", "parse_ordinal_result_value"),
)
LOCAL_ROUTES = (
    ("ordinal_local_type_site", "read_ordinal_local_type"),
    ("ordinal_local_init_site", "parse_ordinal_local_initializer"),
)


def configure(source, hosted, *, with_ord=False, public_headers=False):
    def change(name, old, new):
        path = source / name
        path.write_text(replace_once(path.read_text(), old, new))

    def route(file, old, site):
        change(file, old, f"    jsr compact_ordinal_entry\n{site} = *-1\n")

    if hosted and public_headers:
        change("main.asm", "scanner_token_bytes = $362-9*public_pointer_var_calls",
               "scanner_token_bytes = $363-9*public_pointer_var_calls")
    elif not hosted:
        change("main.asm", "scanner_token_bytes = $34f-scanner_seed_reclaim\n",
               "scanner_token_bytes = $350-scanner_seed_reclaim\n")
    # Direct @ and ordinary var arguments share this scalar address path.
    # Record and array address handling branches before the descriptor check.
    change("parsescan.asm", "tya\n    jsr match_pointer_type\n    cpy #type_boolean",
           "lda variable_source_hi,x\n    bne pointer_syntax\n"
           "    tya\n    jsr match_pointer_type\n    cpy #type_boolean")
    change("parsescan.asm", "    cmp var_kinds,x\n    beq .save\n    bit value+1\n"
           "    bpl pointer_syntax\n    ora #var_reu\n    cmp var_kinds,x\n    bne pointer_syntax\n",
           "    eor var_kinds,x\n    beq .save\n    cmp #var_reu\n    bne pointer_syntax\n"
           "    bit value+1\n    bpl pointer_syntax\n")

    typed_loops = environ.get("SIGNED_RUNTIME_ORDINAL_LOOPS") == "1"
    if typed_loops or environ.get("SIGNED_RUNTIME_ORDINAL_LOCALS") == "1":
        configure_ordinal_locals(source, hosted)
    if typed_loops:
        configure_loops(source)

    if public_headers:
        path = source / "main.asm"
        with path.open("a") as layout:
            layout.write("""
ordinal_public_headers = 1
; An admitted ordinal qualifier result is consumed before another
; registry operation. Parse's live argument frames end before this row.
ordinal_import_row = validation_work
!if ordinal_import_row+5 > validation_work_end {
    !error "Ordinal qualifier row crosses checked Link scratch"
}
""")

    public = ("record_public_header_hook:\n" if hosted else "")
    change("parser.asm", "    bcs .implementation\n    jsr declaration\n" + public
           + "    jsr lookup_named_declaration\n",
           "    bcs .implementation\n    jsr declaration\n" + public
           + "    jsr compact_ordinal_entry\ncallable_public_site = *-1\n")
    route("parser.asm", "    jsr declare_external\n", "callable_external_site")
    change("parser.asm", "declaration:\n    jsr name\n",
           "declaration:\n    jsr compact_ordinal_entry\ncallable_name_site = *-1\n")
    change("parser.asm", "    jsr routine_signature\n    sta body_types,x\n",
           "    jsr routine_signature\n    jsr compact_ordinal_entry\ncallable_body_site = *-1\n")
    formal = "declaration_parameter_kind" if hosted else "declare_record_value_parameter"
    route("parser.asm", f"    jsr {formal}\n", "callable_formal_site")
    result = "declare_bounded_function_result" if hosted else "declare_function_result"
    route("typeddeclarations.asm", f"    jsr {result}\n", "callable_result_site")
    operand = "parameter_operand" if hosted else "record_parameter_operand"
    route("parser.asm", f"    jmp {operand}\n", "callable_formal_operand_site")
    width = "reference_parameter_type" if hosted else "record_parameter_width"
    route("conditionwidth.asm", f"    jsr {width}\n", "callable_formal_width_site")
    route("parser.asm", "    jsr call_arguments\n", "callable_arguments_site")
    if with_ord:
        change("parser.asm", "named_call_fallback:\n    jsr lookup_routine\n",
               "named_call_fallback:\n    jsr compact_ordinal_entry\nordinal_ord_site = *-1\n")
    route("refparse.asm", "    jsr enter_expression\n", "callable_enter_site")
    change("refparse.asm", "    lda term_count\n    pha\n    jsr parse_expression\n",
           "    lda term_count\n    pha\n    jsr compact_ordinal_entry\ncallable_actual_site = *-1\n")
    result = "parse_result_expression" if hosted else "parse_pascal_record_result"
    route("parseexit.asm", f"    jsr {result}\n", "callable_exit_site")
    if hosted:
        for site, opcode, target in (
            ("record_parameter_kind_hook", "$20", "declare_record_value_parameter"),
            ("record_parameter_operand_hook", "$4c", "record_value_operand"),
            ("record_parameter_width_hook", "$20", "record_value_width"),
            ("record_result_exit_hook", "$20", "parse_pascal_record_result"),
        ):
            change("recordparameterhooks.asm", f"+record_patch {site},{opcode},{target}\n",
                   f"+record_patch {site},$20,compact_ordinal_entry\n")


def callable_dispatch(folder, *, with_ord=False):
    source = (HERE / "ordinal-parse-compact-dispatch.asm").read_text()
    source = replace_once(source, "    bne .aborted\n", "    jmp .aborted\n")
    source = replace_once(source, ".select:\n    lda #0\n", ".select:\n    tya\n    asl\n")
    source = replace_once(source, ".tail:\n    lda #1\n", ".tail:\n    ora #1\n")
    source = replace_once(source, ".return_tail:\n    lda #0\n    beq .resume\n",
                          ".return_tail:\n    lda #0\n    lsr\n    bcc .resume\n")
    source = replace_once(source, "    cpy #compact_ordinal_constant_tail\n    bne .save_tail\n",
                          """    cpy #compact_ordinal_constant_tail
    beq .tail
    cpy #compact_ordinal_formal_tail
    bne .save_tail
""")
    source = replace_once(source, """    dey
    tya
    asl
    sty .triple+1
    clc
.triple:
    adc #0
    ldy #>ordinal_parse_worker_ram
    bne .route
""", """    dey
    tya
    cpy #compact_ordinal_private_routes
    bcc .private
    sbc #compact_ordinal_private_routes
    tay
    asl
    sty .callable_triple+1
    clc
.callable_triple:
    adc #0
    adc #<ordinal_callable_worker_ram
    ldy #>ordinal_callable_worker_ram
    bne .route
.private:
    asl
    sty .triple+1
    clc
.triple:
    adc #0
    ldy #>ordinal_parse_worker_ram
    bne .route
""")
    if with_ord:
        route = "    tya\n    beq .counted\n    dey\n"
        source = replace_once(source, route, """    cpy #compact_ordinal_ord_site
    bne .usual_route
    lda #<parse_ordinal_ord
    ldy #>parse_ordinal_ord
    bne .route
.usual_route:
""" + route)
    path = folder / "ordinal-callable-compact-dispatch.asm"
    path.write_text(source)
    return path


def assemble_callable_scope(folder, layout, acme, *, public_headers=False):
    """Assemble the signed private and callable paths together."""
    baseline_layout = {name: value for name, value in layout.items() if name != "ordinal_public_names"}
    parse_extension = "ordinal_public_parse_extension_enabled" in layout
    private_vars = "ordinal_var_stock" in layout
    assemble_compact_scope(folder, baseline_layout, acme)
    path = folder / "native-ordinal-compact-routing.asm"
    source = path.read_text()
    delimiter = "!macro punctuation"
    bound = source.index(delimiter)
    source = source[bound:]
    private_sites = ("compact_counted_site", *(name + "_site" for name in (*ROUTES, NAMED_CONSTANT)))
    with_ord = "ordinal_ord_site" in layout
    locals_enabled = "ordinal_local_variables" in layout
    sites_ram = SITE_RAM + ("ordinal_loop_shared_scope" in layout)
    sites_end = SITE_LIMIT + 2 if locals_enabled else SITE_LIMIT
    routes = CALLABLE_ROUTES + (LOCAL_ROUTES if locals_enabled else ())
    sites = (*private_sites, *(name for name, _ in routes))
    if with_ord:
        sites += ("ordinal_ord_site",)
    lo = ",".join("<" + site for site in sites)
    hi = ",".join(">" + site for site in sites)
    table_start = source.index("compact_ordinal_sites_lo:")
    table_end = source.index("end_dispatch:", table_start)
    source = source[:table_start] + source[table_end:]
    source = replace_once(source, f"compact_ordinal_route_count = {len(private_sites)}\n",
                          f"compact_ordinal_route_count = {len(sites)}\n"
                          f"compact_ordinal_private_routes = {len(private_sites) - 1}\n"
                          f"compact_ordinal_formal_tail = {sites.index('callable_formal_operand_site')}\n")
    original = HERE / "ordinal-parse-compact-dispatch.asm"
    dispatch = callable_dispatch(folder, with_ord=with_ord)
    source = replace_once(source, f'!source "{original}"', f'!source "{dispatch}"')
    source = replace_once(source, "end_dispatch:\n", """compact_ordinal_native_resume:
compact_native_resume_x = *+1
    ldx #0
compact_native_resume_y = *+1
    ldy #0
compact_native_resume_port = *+1
    lda #0
    jmp compact_ordinal_return
end_dispatch:
""")
    source = replace_once(source, "+compact_ordinal_native_type_handoff\n", "")
    source = replace_once(source, "    jmp saved_result_or_constant\n", "    jmp compact_ordinal_native_reader\n")
    source = replace_once(source, f"* = ${WORKER_RAM:04x}\n    jmp ordinal_parse_start\n",
                          f"""* = ${sites_ram:04x}
compact_ordinal_sites_lo: !byte {lo}
compact_ordinal_sites_hi: !byte {hi}
end_callable_sites:
!if * > ${sites_end:04x} {{ !error "Callable return sites cross the counted-loop tail" }}
* = ${sites_end:04x}
!source "{HERE / 'ordinal-callable-native-result.asm'}"
end_callable_low:
!if * > ${NATIVE_RESULT_LIMIT:04x} {{ !error "Native result handoff crosses the ReadyOS Emit suffix" }}
* = ${WORKER_RAM:04x}
    jmp reset_ordinal_callable_parse
""")
    path = folder / "ordinal-assignment-parse.asm"
    assignment = path.read_text()
    for feature in ("parse_ordinal_result_value", "parse_ordinal_flow_value", "read_nominal_ordinal_formal"):
        assignment = replace_once(assignment, f"!ifdef {feature} {{",
                                  "!ifdef signed_ordinal_callable_parse {")
    for target in ("parse_pascal_record_result", "named_variable_operand"):
        assignment = replace_once(assignment, f"    jmp {target}\n", "    jmp compact_ordinal_native_reader\n")
    if locals_enabled:
        tail_start = assignment.index("; Primitive expressions may read numeric subranges.")
        constant_start = assignment.index("!zone parse_ordinal_constant_operand", tail_start)
        for_start = assignment.index("; An address or an implicit loop increment", tail_start)
        assignment_tail = assignment[tail_start:constant_start]
        for_reader = assignment[for_start:]
        if "ordinal_typed_loops" in layout:
            for_reader = route_parse(for_reader)
        assignment = assignment[:tail_start] + assignment[constant_start:for_start]
    private_flow = ""
    if private_vars:
        start = assignment.index("parse_nominal_ordinal_value:\n")
        end = assignment.index("; Consume one name", start)
        # Keep the low entry and the linked name reader addresses stable.
        assignment = assignment[:start] + """parse_nominal_ordinal_value:
    jmp parse_private_nominal_ordinal_value
    !fill 14,0
""" + assignment[end:]
        private_flow = f'!source "{HERE / "ordinal-private-var-flow.asm"}"'
    path.write_text(assignment)
    hosted = bool(layout["hosted"])
    for name, targets in (
        ("ordinal-condition-parse.asm", ("parse_comparison", "infer_expression_type", "parse_generated_assignment")),
        ("ordinal-declarations.asm", ("pointer_or_scalar_type",)),
    ):
        path = folder / name
        worker = path.read_text()
        for target in targets:
            worker = replace_once(worker, f"    jmp {target}\n", "    jmp compact_ordinal_native_reader\n")
        if name == "ordinal-condition-parse.asm" and private_vars:
            worker = replace_once(worker, "    jsr read_nominal_ordinal_name\n    bcc .restore\n",
                                  "    jsr read_private_nominal_ordinal_root\n    bcc .restore\n")
        if name == "ordinal-declarations.asm":
            worker = replace_once(worker, "    sta ordinal_var_refs,x\n",
                                  "    sta ordinal_var_refs,x\n"
                                  "    ; Private ordinal storage has no external-state source.\n"
                                  "    sta variable_source_hi,x\n")
            count = "    lda ordinal_candidate+ordinal_enum_count\n"
            worker = replace_once(worker, count + "    sec\n    sbc #1\n"
                                  "    sta ordinal_candidate+ordinal_upper\n" + count,
                                  count + "    tax\n    dex\n    stx ordinal_candidate+ordinal_upper\n")
        if name == "ordinal-declarations.asm" and parse_extension:
            before, _, after = split_name_scanner(worker)
            worker = before + """scan_ordinal_name:
    ldx #$80
    jsr call_extended_ordinal_parse
    bcc +
    cmp #0
    beq +
    jmp abort
+   rts

""" + after
        path.write_text(worker)

    public_nominal = "ordinal_public_nominal_actual" in layout
    public_results = "ordinal_public_nominal_result" in layout
    callables = signed_worker(hosted, public_headers=public_headers, public_nominal=public_nominal,
                              public_results=public_results, private_vars=private_vars)
    # Share space with the private worker before the qualifier must refill
    # the callable page. This reader needs no callable executable state.
    begin = callables.index("ordinal_header_used:\n")
    end = callables.index("\n; An implementation of a forward declaration", begin)
    callables = callables[:begin] + callables[end:]
    source = replace_once(source, "end_worker:\n", """ordinal_header_used:
    ldy #3
    lda #0
-   ora ordinal_header_refs,y
    dey
    bpl -
    tay
    rts
end_worker:
""")
    if parse_extension:
        source = replace_once(source, "end_worker:\n",
                              f'!source "{HERE / "ordinal-public-flow-gateway.asm"}"\nend_worker:\n')
        if "ordinal_step_stock" in layout:
            gateway = (HERE / "ordinal-public-flow-gateway.asm").read_text()
            gateway = replace_once(gateway, "    ldx #$82\n    jsr call_extended_ordinal_parse\n",
                                   "    ldx #$82\n    jsr parse_step_nominal_route\n")
            staged_gateway = folder / "ordinal-step-flow-gateway.asm"
            staged_gateway.write_text(gateway)
            source = replace_once(source, str(HERE / "ordinal-public-flow-gateway.asm"), str(staged_gateway))
    vectors = "".join(f"    jmp {name}\n" for _, name in routes)
    local_source = f'!source "{HERE / "ordinal-local-parse.asm"}"\n' if locals_enabled else ""
    local_init = "+ordinal_local_initialize\n" if locals_enabled else ""
    source += f"""
{local_source}
* = ${LOAN_END:04x}
{vectors}{callables}
+compact_ordinal_native_type_handoff
{local_init}
{private_flow}
end_callable_worker:
!if * > ${QUALIFIER_LIMIT:04x} {{ !error "Signed callable worker crosses the qualifier loan" }}
!if ordinal_case_owners+max_nesting+1 <> ordinal_callable_work | ordinal_callable_end > ordinal_scratch {{
    !error "Signed callable metadata crosses ordinal Parse state"
}}
"""
    if with_ord:
        if locals_enabled:
            if "ordinal_typed_loops" in layout:
                source += endpoint_expression()
            source += f"""
* = $df00
{for_reader}
"""
        source += f"""
* = $df10
!source "{HERE / ('ordinal-step-native-parse.asm' if 'ordinal_step_stock' in layout else 'ordinal-ord-parse.asm')}"
"""
    native = {
        "ordinal_read_var_type_site": "pointer_or_scalar_type",
        "ordinal_assignment_site": "parse_pascal_record_result",
        "ordinal_variable_operand_site": "named_variable_operand",
        "ordinal_comparison_site": "parse_comparison",
        "ordinal_case_type_site": "infer_expression_type",
        "ordinal_case_selector_site": "parse_generated_assignment",
        "ordinal_named_constant_site": "saved_result_or_constant",
        "callable_formal_site": "declare_record_value_parameter",
        "callable_result_site": "declare_bounded_function_result" if hosted else "declare_function_result",
        "callable_external_site": "declare_external",
        "callable_formal_operand_site": "record_value_operand" if hosted else "record_parameter_operand",
        "callable_formal_width_site": "record_value_width" if hosted else "record_parameter_width",
        "callable_arguments_site": "call_arguments",
        "callable_actual_site": "parse_expression",
        "callable_exit_site": "parse_pascal_record_result",
    }
    if locals_enabled:
        native["ordinal_local_type_site"] = "local_declared_kind"
    # Only the final tail can be omitted. Unused interior slots preserve the
    # dispatch index carried on the existing frame.
    last_native = "ordinal_local_type_site" if locals_enabled else "callable_exit_site"
    native_sites = sites[:sites.index(last_native)+1]
    def native_table(part):
        return ",".join(f"{part}({native[site]}-1)" if site in native else "0" for site in native_sites)
    source += f"""
!if * > ${NATIVE_TARGETS:04x} {{ !error "Ord crosses the native Parse targets" }}
* = ${NATIVE_TARGETS:04x}
compact_native_targets_lo: !byte {native_table('<')}
compact_native_targets_hi: !byte {native_table('>')}
"""
    if locals_enabled:
        if not with_ord:
            source += for_reader
        source += "+ordinal_local_parse\n" + assignment_tail
    if public_nominal:
        if not public_results:
            source += f'!source "{HERE / "ordinal-public-nominal-parse.asm"}"\n'
        source += '''!if ordinal_public_nominal_actual <> ordinal_callable_end | ordinal_callable_end >= ordinal_scratch {
    !error "Public nominal argument would overlap callable metadata"
}
'''
    if public_results:
        source += '''!if ordinal_public_nominal_result <> ordinal_callable_end+1 | ordinal_public_nominal_result >= ordinal_scratch {
    !error "Public nominal result would overlap callable metadata"
}
'''
    if "ordinal_public_names" in layout and not parse_extension:
        source += f'!source "{HERE / "ordinal-public-name-parse.asm"}"\n'
    source += 'end_ordinal_callable_stock:\n!if * > $e000 { !error "Native Parse targets cross the I/O shadow" }\n'
    bindings = dict(layout)
    if "ordinal_typed_loops" in layout:
        site_marker = f"* = ${sites_ram:04x}\n"
        source = replace_once(source, site_marker, endpoint_complete() + site_marker)
    bindings.pop("compact_ordinal_worker")
    baseline = (folder / "native-ordinal-compact-routing.sym").read_text()
    # These are the independent fixture constants supplied by the
    # private compiler, not labels allocated by assembling its workers.
    for line in baseline.splitlines():
        field = line.split()
        if len(field) >= 3 and field[0] in {
            "ordinal_buffer", "ordinal_candidate", "ordinal_parse_work", "ordinal_source",
            "ordinal_target", "ordinal_parse_worker_ram", "infer_expression_type",
        }:
            bindings[field[0]] = int(field[2][1:], 16)
    bindings.update(ordinal_callable_worker_ram=LOAN_END, ordinal_callable_work=ORDINAL_CALLABLE_WORK,
                    ordinal_scratch=ORDINAL_CALLABLE_SCRATCH, signed_ordinal_callable_parse=1)
    if parse_extension:
        bindings["call_extended_ordinal_parse"] = (
            PUBLIC_GATE_RAM if hosted else layout["ordinal_compiler_scoped"]
        )
        if public_results:
            bindings["ordinal_public_term_gateway"] = PUBLIC_GATE_RAM
    if locals_enabled:
        bindings["ordinal_locals_parse_storage"] = 1
    if with_ord:
        bindings.update(ordinal_ord_compact_lookup=1, compact_ordinal_tail_slot=0x0105,
                        compact_ordinal_ord_site=sites.index("ordinal_ord_site"))
    image, labels = assemble_phase(folder, "native-ordinal-callable-routing", bindings, source, acme)
    if "ordinal_step_stock" in layout:
        from ordinal_step_stage import build_step_packet

        build_step_packet(folder, layout, labels, acme)
    ranges = (
        ("compact_ordinal_worker", "end_dispatch"),
        ("ordinal_loop_complete" if "ordinal_typed_loops" in layout else "compact_ordinal_sites_lo", "end_callable_low"),
        ("ordinal_parse_worker_ram", "end_worker"),
        ("ordinal_callable_worker_ram", "end_ordinal_callable_stock"),
    )
    return tuple((labels[start], image[labels[start]-COMPACT_WORKER_RAM:labels[end]-COMPACT_WORKER_RAM])
                 for start, end in ranges), labels

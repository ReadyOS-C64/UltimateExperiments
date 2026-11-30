"""Stage signed private callable Parse without changing the private release."""

from ordinal_callable_parse_sizing import (
    ORDINAL_CALLABLE_SCRATCH, ORDINAL_CALLABLE_WORK, QUALIFIER_LIMIT, signed_worker,
)
from ordinal_parse_stock import LOAN_END, WORKER_RAM, replace_once
from ordinal_private_parse_stage import (
    COMPACT_WORKER_RAM, HERE, NAMED_CONSTANT, ROUTES, assemble_compact_scope, assemble_phase,
)


SITE_RAM = 0xD230
SITE_LIMIT = 0xD270
NATIVE_RESULT_LIMIT = 0xD2A0
NATIVE_TARGETS = 0xDF5B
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


def configure(source, hosted, *, with_ord=False):
    def change(name, old, new):
        path = source / name
        path.write_text(replace_once(path.read_text(), old, new))

    def route(file, old, site):
        change(file, old, f"    jsr compact_ordinal_entry\n{site} = *-1\n")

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
    assemble_compact_scope(folder, layout, acme)
    path = folder / "native-ordinal-compact-routing.asm"
    source = path.read_text()
    delimiter = "!macro punctuation"
    bound = source.index(delimiter)
    source = source[bound:]
    private_sites = ("compact_counted_site", *(name + "_site" for name in (*ROUTES, NAMED_CONSTANT)))
    with_ord = "ordinal_ord_site" in layout
    sites = (*private_sites, *(name for name, _ in CALLABLE_ROUTES))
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
                          f"""* = ${SITE_RAM:04x}
compact_ordinal_sites_lo: !byte {lo}
compact_ordinal_sites_hi: !byte {hi}
end_callable_sites:
!if * > ${SITE_LIMIT:04x} {{ !error "Callable return sites cross the counted-loop tail" }}
* = ${SITE_LIMIT:04x}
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
    path.write_text(assignment)
    for name, targets in (
        ("ordinal-condition-parse.asm", ("parse_comparison", "infer_expression_type", "parse_generated_assignment")),
        ("ordinal-declarations.asm", ("pointer_or_scalar_type",)),
    ):
        path = folder / name
        worker = path.read_text()
        for target in targets:
            worker = replace_once(worker, f"    jmp {target}\n", "    jmp compact_ordinal_native_reader\n")
        path.write_text(worker)

    hosted = bool(layout["hosted"])
    callables = signed_worker(hosted, public_headers=public_headers)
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
    vectors = "".join(f"    jmp {name}\n" for _, name in CALLABLE_ROUTES)
    source += f"""
* = ${LOAN_END:04x}
{vectors}{callables}
+compact_ordinal_native_type_handoff
end_callable_worker:
!if * > ${QUALIFIER_LIMIT:04x} {{ !error "Signed callable worker crosses the qualifier loan" }}
!if ordinal_case_owners+max_nesting+1 <> ordinal_callable_work | ordinal_callable_end > ordinal_scratch {{
    !error "Signed callable metadata crosses ordinal Parse state"
}}
"""
    if with_ord:
        source += f"""
* = $df10
!source "{HERE / 'ordinal-ord-parse.asm'}"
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
    # Only the final tail can be omitted. Unused interior slots preserve the
    # dispatch index carried on the existing frame.
    native_sites = sites[:sites.index("callable_exit_site")+1]
    def native_table(part):
        return ",".join(f"{part}({native[site]}-1)" if site in native else "0" for site in native_sites)
    source += f"""
!if * > ${NATIVE_TARGETS:04x} {{ !error "Ord crosses the native Parse targets" }}
* = ${NATIVE_TARGETS:04x}
compact_native_targets_lo: !byte {native_table('<')}
compact_native_targets_hi: !byte {native_table('>')}
end_ordinal_callable_stock:
!if * > $e000 {{ !error "Native Parse targets cross the I/O shadow" }}
"""
    bindings = dict(layout)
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
    if with_ord:
        bindings.update(ordinal_ord_compact_lookup=1, compact_ordinal_tail_slot=0x0105,
                        compact_ordinal_ord_site=sites.index("ordinal_ord_site"))
    image, labels = assemble_phase(folder, "native-ordinal-callable-routing", bindings, source, acme)
    ranges = (
        ("compact_ordinal_worker", "end_dispatch"),
        ("compact_ordinal_sites_lo", "end_callable_low"),
        ("ordinal_parse_worker_ram", "end_worker"),
        ("ordinal_callable_worker_ram", "end_ordinal_callable_stock"),
    )
    return tuple((labels[start], image[labels[start]-COMPACT_WORKER_RAM:labels[end]-COMPACT_WORKER_RAM])
                 for start, end in ranges), labels

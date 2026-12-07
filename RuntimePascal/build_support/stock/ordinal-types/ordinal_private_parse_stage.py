"""Wire the staged signed Parse hooks for private ordinal variables."""

from pathlib import Path
from re import MULTILINE, compile, findall
from struct import pack
from subprocess import run

from ordinal_parse_stock import (
    CANDIDATE, DESCRIPTORS, ENTRIES, SCRATCH, WORK, WORKER_RAM, encode_stock, replace_once,
)
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
GATE_RAM = 0x8500
SOURCE_DMA_OFFSET = 0xB5

ROUTES = (
    "ordinal_reset", "ordinal_type_decl", "ordinal_plain_alias",
    "ordinal_read_var_type", "ordinal_var_record", "ordinal_var_init",
    "ordinal_init_value", "ordinal_assignment", "ordinal_variable_operand",
    "ordinal_constant_operand", "ordinal_unit_control", "ordinal_comparison",
    "ordinal_case_type", "ordinal_case_selector", "ordinal_case_label",
)
NAMED_CONSTANT = "ordinal_named_constant"
COMPACT_WORKER_RAM = 0xD000
CASE_LABEL_RETURN_OFFSET = 0x1D
RECORD_COMPACT_HOOKS = {
    "record_shape_hook": "store_record_pointer_shape",
    "record_result_assignment_hook": "parse_pascal_record_result",
    "record_qualifier_reset_hook": "reset_qualified_parse",
    "record_qualifier_type_hook": "read_qualified_type_declaration",
}
READY_COMPACT_GATE_OFFSETS = {
    "compact_counted_site": 2,
    "compact_ordinal_entry": 4,
    "compact_ordinal_return": 17,
    "ordinal_parse_dma_entry": 22,
}


def configure_ordinal_locals(source, hosted):
    locals_source = source / "routinelocals.asm"
    body = locals_source.read_text()
    ordinary_type = "pointer_named_kind" if hosted else "local_declared_kind"
    for old, new in (
        (f"    jsr {ordinary_type}\n",
         "    jsr compact_ordinal_entry\nordinal_local_type_site = *-1\n"),
        ("    jsr parse_initializer\n",
         "    jsr compact_ordinal_entry\nordinal_local_init_site = *-1\n"),
    ):
        body = replace_once(body, old, new)
    frame = source / "framerecordcopy.asm"
    frame.write_text(replace_once(frame.read_text(), "    tya\n    jsr select_found_local_assignment\n",
                                  "    tya\n    and #$ff-(ordinal_local_storage|var_string)\n"
                                  "    jsr select_found_local_assignment\n"))
    if hosted:
        operands = source / "localarray.asm"
        operands.write_text(replace_once(operands.read_text(), """    tya
!if hosted { and #var_pointer }
    jmp ordinary_local_operand
""", """    tya
    and #$ff-ordinal_local_storage
!if hosted {
    tay
    and #var_pointer
}
    jmp ordinary_local_operand
"""))
        hooks = source / "recordparameterhooks.asm"
        hooks.write_text(replace_once(hooks.read_text(),
                                     "+record_patch record_local_decl_type_hook,$20,local_declared_kind",
                                     "+record_patch record_local_decl_type_hook,$20,compact_ordinal_entry"))
        layout = source / "main.asm"
        # Early links do not emit the Record checkout body. The complete
        # Record stock builder checks this entry against that linked body.
        layout.write_text(replace_once(layout.read_text(), "    mount_bounded_signatures = $7ae4\n",
                                       "    mount_bounded_signatures = $7ae9\n"))
    else:
        body = replace_once(body, "    tya\n    jsr require_operand_type\nstack_local_term:",
                            "    tya\n    and #$ff-ordinal_local_storage\n"
                            "    jsr require_operand_type\nstack_local_term:")
        layout = source / "main.asm"
        text = layout.read_text()
        phase_budget = next(line for line in text.splitlines() if line.startswith("phase_token_budget = "))
        layout.write_text(replace_once(text, phase_budget + "\n", phase_budget + "+1\n"))
    locals_source.write_text(body)
    with (source / "main.asm").open("a") as layout:
        layout.write("\nordinal_local_variables = 1\nordinal_local_storage = var_external\n")


def configure(source, hosted, *, visible=GATE_RAM):
    edits = {}

    def change(name, before, after):
        path = source / name
        edits[path] = replace_once(edits.get(path, path.read_text()), before, after)

    defines = tuple(ROUTES) + (NAMED_CONSTANT,)
    bindings = "".join(f"{key} = ${visible + 3*index:04x}\n"
                       for index, key in enumerate(defines))
    main = source / "main.asm"
    edits[main] = f"ordinal_parse_dma_entry = ${visible + SOURCE_DMA_OFFSET:04x}\n" + bindings + main.read_text()
    reset = "park_compiler_tables" if hosted else "reset_qualified_parse"
    change("parser.asm", f"    jsr {reset}\n", "    jsr ordinal_reset\n")
    ordinary_type = ("record_qualifier_type_hook:\n    jsr read_type_declaration\n"
                     if hosted else "    jsr read_qualified_type_declaration\n")
    keep_hook = "record_qualifier_type_hook:\n" if hosted else ""
    change("declarations.asm", ordinary_type + "    jsr finish_named_declaration\n",
           keep_hook + "    jsr ordinal_type_decl\n    !fill 3,$ea\n")
    change("parselookup.asm", "    jsr read_named_type_kind\n", "    jsr ordinal_plain_alias\n")
    change("stateexports.asm", "    jsr pointer_or_scalar_type\n    cmp #var_array\n",
           "    jsr ordinal_read_var_type\n    cmp #var_array\n")
    change("stateexports.asm", "    jsr parse_initializer\n    +punctuation ';'\n",
           "    jsr ordinal_var_init\n    +punctuation ';'\n")
    shape = "record_shape_hook:\n" if hosted else ""
    change("stateexports.asm", f"    ldx var_count\n{shape}    sta var_kinds,x\n",
           f"    ldx var_count\n{shape}    jsr ordinal_var_record\n")
    change("stateexports.asm", "    jsr parse_scalar_value\n.initialized:\n",
           "    jsr ordinal_init_value\n.initialized:\n")
    assignment = "parse_result_expression" if hosted else "parse_pascal_record_result"
    change("parseflow.asm", f"    jsr {assignment}\n}} else {{\n    jsr parse_expression\n}}\n    jmp .save",
           "    jsr ordinal_assignment\n} else {\n    jsr parse_expression\n}\n    jmp .save")
    change("parser.asm", "+   jsr expression_constant\n", "+   jsr ordinal_constant_operand\n")
    change("parser.asm", "    jmp named_variable_operand\n.parameter:",
           "    jmp ordinal_variable_operand\n.parameter:")
    change("parser.asm", ".constant:\n    jmp saved_result_or_constant\n",
           ".constant:\n    jmp ordinal_named_constant\n")
    change("localfor.asm", "    jsr lookup_unit_variable\n", "    jsr ordinal_unit_control\n")
    change("parsebool.asm", "    jsr parse_comparison\n", "    jsr ordinal_comparison\n")
    for old, new in (("infer_case_selector_width", "ordinal_case_type"),
                     ("parse_generated_assignment", "ordinal_case_selector")):
        change("parsecase.asm", f"    jsr {old}\n", f"    jsr {new}\n")
    change("case-range-compare.asm", "    jsr parse_scalar_value\n", "    jsr ordinal_case_label\n")
    if hosted:
        change("parsearena.asm", "    lda #$91\n    jsr dma\n.mapped_tail:",
               "    lda #$91\n    jsr ordinal_parse_dma_entry\n.mapped_tail:")
    else:
        change("recordpublicseed.asm", "    lda #$91\n    jmp dma\n",
               "    lda #$91\n    jmp ordinal_parse_dma_entry\n")
        change("recordexternseed.asm", "    jsr dma\n    jmp park_compiler_tables\n",
               "    jsr ordinal_parse_dma_entry\n    jmp park_compiler_tables\n")

    for path, text in edits.items():
        path.write_text(text)


def configure_compact(source, hosted=False):
    """Install return-site routes in the existing counted-step veneer."""
    configure(source, hosted)
    key = (*ROUTES, NAMED_CONSTANT)
    sites = {name: 0 for name in key}
    tail_routes = set()
    route = compile(r"^([+ \t]*)(jsr|jmp) (" + "|".join(key) + r")\b([^\n]*)$", flags=MULTILINE)

    def site(match):
        spaces, operation, target, suffix = match.groups()
        sites[target] += 1
        if operation == "jmp":
            tail_routes.add(target)
        label = f"{target}_site"
        if hosted and target == "ordinal_case_label":
            # ReadyOS links the checked Case worker separately from main.
            check = f'!if *-1 <> {label} {{ !error "Ordinal Case return site moved" }}'
            return f"{spaces}jsr compact_ordinal_entry{suffix}\n{check}"
        return f"{spaces}jsr compact_ordinal_entry{suffix}\n{label} = *-1"

    for path in source.glob("*.asm"):
        content = path.read_text()
        updated = route.sub(site, content)
        if updated != content:
            path.write_text(updated)
    if any(count != 1 for count in sites.values()):
        raise ValueError(f"Unexpected compact ordinal call sites {sites}")
    if tail_routes != {"ordinal_variable_operand", NAMED_CONSTANT}:
        raise ValueError(f"Unexpected compact ordinal tail sites {tail_routes}")

    main = source / "main.asm"
    contents = main.read_text()
    names = {"ordinal_parse_dma_entry", *key}
    contents = "".join(line for line in contents.splitlines(keepends=True)
                       if line.split(" = ", 1)[0] not in names)
    bindings = f"compact_ordinal_worker = ${COMPACT_WORKER_RAM:04x}\n"
    if hosted:
        bindings += f"ordinal_case_label_site = compare_case_label+${CASE_LABEL_RETURN_OFFSET:x}\n"
        hooks = source / "recordparameterhooks.asm"
        text = hooks.read_text()
        for caller, target in RECORD_COMPACT_HOOKS.items():
            text = replace_once(text, f"+record_patch {caller},$20,{target}\n",
                                f"+record_patch {caller},$20,compact_ordinal_entry\n")
        hooks.write_text(text)
    main.write_text(bindings + contents)
    parser = source / "parsefor.asm"
    if hosted:
        # ReadyOS installs the veneer from the checked Record field page.
        # Keep raw mid-RAM zeroed and assert these offsets when packing it.
        placeholders = "".join(f"{name} = ordinal_gateway_ram+{offset}\n"
                               for name, offset in READY_COMPACT_GATE_OFFSETS.items())
        parser.write_text(replace_once(parser.read_text(), "    !fill ordinal_gateway_bytes,0",
                                      placeholders + "    !fill ordinal_gateway_bytes,0"))
    else:
        parser.write_text(replace_once(parser.read_text(), '!source "src/counted-step-gateway.asm"',
                                      '!source "src/ordinal-parse-compact-veneer.asm"'))
    (source / "ordinal-parse-compact-veneer.asm").write_bytes(
        (HERE / "ordinal-parse-compact-veneer.asm").read_bytes())


def worker_sources(folder, hosted, *, compact=False):
    """Reuse ordinal workers and preserve the signed scalar fallback entries."""
    sources = ("ordinal-descriptor.asm", "ordinal-declarations.asm",
               "ordinal-assignment-parse.asm", "ordinal-condition-parse.asm")
    copies = {}
    for name in sources:
        copies[name] = (HERE / name).read_text()
    descriptor = copies["ordinal-descriptor.asm"]
    begin = descriptor.index("; A/X are the respective descriptor lengths.")
    end = descriptor.index("; A/X is the unsigned scalar value.", begin)
    copies["ordinal-descriptor.asm"] = descriptor[:begin] + descriptor[end:]
    decl = copies["ordinal-declarations.asm"]
    if not hosted or compact:
        decl = replace_once(decl, "    jsr park_compiler_tables\n", "    jsr reset_qualified_parse\n")
        decl = replace_once(decl, "    jsr read_type_declaration\n", "    jsr read_qualified_type_declaration\n")
    if compact:
        decl = replace_once(decl, "    jsr read_qualified_type_declaration\n    jmp finish_named_declaration\n",
                            "    jmp compact_ordinal_native_type\n")
    decl = replace_once(decl, "    cmp #ordinal_alias_word\n    beq .bad\n    rts\n",
                        "    cmp #ordinal_alias_word\n    beq .bad\n    jmp read_named_type_kind\n")
    if hosted and compact:
        decl = replace_once(decl, """    sta var_kinds,x
    lda ordinal_var_type
    sta ordinal_var_refs,x
    rts
""", """    pha
    lda ordinal_var_type
    sta ordinal_var_refs,x
    pla
    jmp store_record_pointer_shape
""")
    else:
        decl = replace_once(decl, "    sta ordinal_var_refs,x\n    rts\n",
                            "    sta ordinal_var_refs,x\n    lda var_kinds,x\n    rts\n")
    decl = replace_once(decl, "parse_ordinal_variable_initializer:\n    jsr parse_initializer\n",
                        """parse_ordinal_variable_initializer:
    ldx variable_group_type
    cpx #type_byte
    beq +
    cpx #type_word
    beq +
    ldx #0
    stx ordinal_var_type
+   jsr parse_initializer
""")
    copies["ordinal-declarations.asm"] = decl
    assign = copies["ordinal-assignment-parse.asm"]
    fallback = "parse_result_expression" if hosted and not compact else "parse_pascal_record_result"
    assign = replace_once(assign, ".ordinary:\n    jmp parse_expression\n",
                          f".ordinary:\n    jmp {fallback}\n")
    copies["ordinal-assignment-parse.asm"] = assign
    for name, text in copies.items():
        (folder / name).write_text(text)
    assert len(ROUTES) == len(ENTRIES)
    return copies


def assemble_scope(folder, layout, acme, hosted, *, visible=GATE_RAM):
    """Assemble the Parse scope, companion, and worker against linked addresses."""
    copies = worker_sources(folder, hosted)
    bindings = dict(layout)
    bindings.update(ordinal_buffer=DESCRIPTORS, ordinal_candidate=CANDIDATE,
                    ordinal_parse_work=WORK, ordinal_scratch=SCRATCH,
                    ordinal_source=layout["ptr"], ordinal_target=layout["aux"],
                    ordinal_parse_worker_ram=WORKER_RAM,
                    infer_expression_type=layout["infer_case_selector_width"])
    vectors = "".join(f"    jmp {entry}\n" for entry in (*ENTRIES, "stage_ordinal_named_constant"))
    includes = "".join(f'!source "{folder / name}"\n' for name in copies)
    source = f"""
!macro punctuation .char {{
    lda #.char
    jsr expect_char
}}
* = ${visible:04x}
ordinal_parse_vectors:
    !for ordinal_route_index,1,{len(ROUTES)+1} {{
        jsr ordinal_parse_gateway
    }}
!source "{HERE / 'ordinal-parse-gateway.asm'}"
end_scope:
!if ordinal_parse_dma <> ordinal_parse_dma_entry {{ !error "Private Parse DMA entry moved" }}
!if * > ${visible+256:04x} {{ !error "Private Parse scope crosses the fixture loan" }}
* = $d000
!zone stage_ordinal_named_constant
stage_ordinal_named_constant:
    jsr lookup_constant
    bcs .ordinary
    ldy ordinal_decl_refs,x
    bne .bad
.ordinary:
    jmp saved_result_or_constant
.bad:
    jmp syntax_at_name
end_named_constant:
* = ${WORKER_RAM:04x}
{vectors}{includes}
end_worker:
!if * > ordinal_buffer {{ !error "Signed private worker crosses the descriptor arena" }}
"""
    path = folder / "native-ordinal-routing.asm"
    binary = path.with_suffix(".bin")
    symbols = path.with_suffix(".sym")
    path.write_text("!cpu 6510\n" + "".join(f"{name} = ${address:x}\n"
                    for name, address in bindings.items()) + source)
    run([acme, "--strict-segments", "-f", "plain", "-l", symbols, "-o", binary, path],
        cwd=folder, check=True)
    image = binary.read_bytes()
    labels = {name: int(address, 16) for name, address in
              findall(r"\b(\w+)\s*=\s*\$(\w+)", symbols.read_text())}
    slices = (("ordinal_parse_vectors", "end_scope"),
              ("stage_ordinal_named_constant", "end_named_constant"),
              ("ordinal_parse_worker_ram", "end_worker"))
    regions = tuple((labels[start], image[labels[start]-visible:labels[end]-visible])
                    for start, end in slices)
    return regions, labels


def assemble_compact_scope(folder, layout, acme):
    """Build the compact dispatch and private Parse worker for the linked host."""
    if layout["compact_ordinal_worker"] != COMPACT_WORKER_RAM:
        raise ValueError("The compact ordinal worker has moved")
    if layout["ordinal_loop_ram"] != COMPACT_WORKER_RAM + 256:
        raise ValueError("The counted-loop worker must follow compact ordinal dispatch")
    hosted = bool(layout.get("hosted"))
    copies = worker_sources(folder, hosted, compact=True)
    bindings = {name: value for name, value in layout.items() if name != "compact_ordinal_worker"}
    bindings.update(ordinal_buffer=DESCRIPTORS, ordinal_candidate=CANDIDATE,
                    ordinal_parse_work=WORK, ordinal_scratch=SCRATCH,
                    ordinal_source=layout["ptr"], ordinal_target=layout["aux"],
                    ordinal_parse_worker_ram=WORKER_RAM,
                    infer_expression_type=layout["infer_case_selector_width"])
    vectors = "".join(f"    jmp {entry}\n" for entry in (*ENTRIES, "stage_ordinal_named_constant"))
    includes = "".join(f'!source "{folder / name}"\n' for name in copies)
    sites = ("compact_counted_site", *(f"{name}_site" for name in (*ROUTES, NAMED_CONSTANT)))
    low = ",".join("<" + name for name in sites)
    high = ",".join(">" + name for name in sites)
    source = f"""
!macro punctuation .char {{
    lda #.char
    jsr expect_char
}}
compact_ordinal_route_count = {len(sites)}
compact_ordinal_variable_tail = {sites.index("ordinal_variable_operand_site")}
compact_ordinal_constant_tail = {sites.index(NAMED_CONSTANT+"_site")}
* = ${COMPACT_WORKER_RAM:04x}
!source "{HERE / 'ordinal-parse-compact-dispatch.asm'}"
compact_ordinal_sites_lo: !byte {low}
compact_ordinal_sites_hi: !byte {high}
end_dispatch:
!if * > ordinal_loop_ram {{ !error "Compact ordinal dispatch crosses the counted-loop worker" }}
* = ${WORKER_RAM:04x}
{vectors}{includes}
!zone stage_ordinal_named_constant
stage_ordinal_named_constant:
    jsr lookup_constant
    bcs .ordinary
    ldy ordinal_decl_refs,x
    bne .bad
.ordinary:
    jmp saved_result_or_constant
.bad:
    jmp syntax_at_name
+compact_ordinal_native_type_handoff
end_worker:
!if * > ordinal_buffer {{ !error "Signed private worker crosses the descriptor arena" }}
"""
    image, labels = assemble_phase(folder, "native-ordinal-compact-routing", bindings, source, acme)
    slices = (("compact_ordinal_worker", "end_dispatch"), ("ordinal_parse_worker_ram", "end_worker"))
    regions = tuple((labels[start], image[labels[start]-COMPACT_WORKER_RAM:labels[end]-COMPACT_WORKER_RAM])
                    for start, end in slices)
    return regions, labels


def assemble_phase(folder, name, bindings, source, acme):
    path = folder / (name + ".asm")
    binary = path.with_suffix(".bin")
    symbols = path.with_suffix(".sym")
    path.write_text("!cpu 6510\n" + "".join(f"{key} = ${address:x}\n"
                    for key, address in bindings.items()) + source)
    run([acme, "--strict-segments", "-f", "plain", "-l", symbols, "-o", binary, path],
        cwd=folder, check=True)
    labels = {key: int(address, 16) for key, address in
              findall(r"\b(\w+)\s*=\s*\$(\w+)", symbols.read_text())}
    return binary.read_bytes(), labels


def encode_scope_stock(regions, *, scope_destination=None):
    """Pack the selected scope and companion behind the last worker block."""
    scope, companion, worker = regions
    if worker[0] != WORKER_RAM:
        raise ValueError("Private ordinal worker differs from the checked Parse origin")
    pages, sizes = encode_stock(worker[1])
    if scope_destination is not None:
        scope = scope_destination, scope[1]
    wire = bytearray(pages[-1][:sizes[-1]])
    for address, code in (scope, companion):
        start = len(wire)
        wire.extend(pack("<H", address))
        wire.extend(pack_block(code))
        decoded, end = unpack_stream_block(wire, start + 2)
        if bytes(decoded) != code or end != len(wire):
            raise ValueError("Private ordinal scope changes during checked packing")
    pages[-1] = checked_header(bytes(wire), 256, 0)
    if rolling_sum(pages[-1]) != (0, 0):
        raise ValueError("Invalid private ordinal scope packet checksum")
    return pages, [*sizes[:-1], len(wire)]


def encode_compact_scope(regions):
    """Seal the compact dispatcher after the seven private worker pages."""
    dispatcher, worker = regions
    if dispatcher[0] != COMPACT_WORKER_RAM or worker[0] != WORKER_RAM:
        raise ValueError("Compact ordinal Parse workers moved")
    pages, sizes = encode_stock(worker[1])
    wire = pack("<H", dispatcher[0]) + pack_block(dispatcher[1])
    decoded, used = unpack_stream_block(wire, 2)
    if bytes(decoded) != dispatcher[1] or used != len(wire):
        raise ValueError("Compact ordinal dispatcher changes during packing")
    # ReadyOS always attempts three blocks in a checked compiler page.
    packet = checked_header(wire + bytes(4), 256, 0)
    if rolling_sum(packet) != (0, 0):
        raise ValueError("Invalid compact ordinal dispatcher checksum")
    return [*pages, packet], [*sizes, len(wire)]

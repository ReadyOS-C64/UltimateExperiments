"""Size the private callable Parse worker against the signed host maps."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from counted_step_probe import read_symbols
from ordinal_callable_probe import ENTRIES
from ordinal_parse_stock import LOAN_END, replace_once
from ordinal_private_parse_stage import HERE, assemble_phase
from phase_codec import pack_block


ORDINAL_CALLABLE_WORK = 0xDBC1
ORDINAL_CALLABLE_SCRATCH = 0xDC08
QUALIFIER_LIMIT = 0xDF00


def signed_worker(hosted, *, public_headers=False, public_nominal=False, public_results=False,
                  private_vars=False):
    source = (HERE / "ordinal-callable-parse.asm").read_text()
    # Generate can reconstruct an argument's descriptor from the call
    # term and remaining arity. The archive needs no separate term lane.
    source = replace_once(source, """    ldx #max_terms
-   dex
    sta ordinal_actual_refs,x
    bne -
""", "")
    if public_nominal:
        entries = 2 if public_results else 1
        source = replace_once(source, "    ldx #ordinal_callable_end-ordinal_callable_work\n",
                              f"""!ifdef ordinal_step_stock {{
    ldx #ordinal_step_pending_root+1-ordinal_callable_work
}} else {{
    ldx #ordinal_callable_end+{entries}-ordinal_callable_work
}}
""")
    source = replace_once(source, "    ldx term_count\n    sta ordinal_actual_refs,x\n", "")
    source = replace_once(source, """read_ordinal_formal_type:
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
!ifdef ordinal_public_names {
    ldy ordinal_decl_root
""", """read_ordinal_formal_type:
    jsr scan_ordinal_name
    bcs .ordinary
    cmp #ordinal_constant_candidate
    beq .ordinary
    bit header_by_value
    bpl reject_ordinal_callable_header
!ifdef ordinal_public_names {
    ldy ordinal_decl_root
""")
    source = replace_once(source, "    lda declaration_arity\n    sec\n    sbc #1\n    tax\n",
                          "    ldx declaration_names_count\n")
    source = replace_once(source, """    lda parameter_grouped
    sta ordinal_callable_lane
    tya
.group:
    sta ordinal_header_refs,x
    dex
    dec ordinal_callable_lane
    bpl .group
    lda #type_word              ; physical slot is one ordinary word
""", """    tya
.group:
    dex
    sta ordinal_header_refs,x
    cpx parameter_grouped
    bne .group
    lda #typed_argument_word
""")
    for target in ("parameter_declaration_type", "scalar_kind", "parameter_operand", "reference_parameter_type"):
        source = replace_once(source, f"    jmp {target}\n", "    jmp compact_ordinal_native_reader\n")
    source = replace_once(source, "    beq .parse\n    iny\n    sty ordinal_pending_call\n.parse:\n",
                          "    beq .native\n    iny\n    sty ordinal_pending_call\n")
    source = replace_once(source, "    sta ordinal_call_depths+1,x\n    pla\n    rts\n.bad:\n",
                          "    sta ordinal_call_depths+1,x\n    pla\n    rts\n"
                          ".native:\n    pla\n    jmp compact_ordinal_native_reader\n.bad:\n")
    nominal = ("    lda ordinal_public_nominal_actual\n    beq +\n"
               "    jmp parse_public_nominal_actual\n+\n") if public_nominal else ""
    source = replace_once(source, ".ordinary:\n    jmp parse_expression\n\n; Use the active body's",
                          ".ordinary:\n" + nominal +
                          "    jmp compact_ordinal_native_reader\n\n; Use the active body's")
    if public_results:
        source = replace_once(source, """parse_ordinal_flow_value:
    jsr probe_ordinal_result_call
    bcc .call
    jmp parse_nominal_ordinal_value
.call:
    lda #0
    jmp term
""", """parse_ordinal_flow_value:
    jmp parse_extended_ordinal_flow
""")
    public_route = """read_public_scalar_header:
    jsr ordinal_header_used
    bne reject_ordinal_callable_header
    jmp lookup_named_declaration
"""
    if public_headers:
        public_route = """read_public_scalar_header:
    ; Keep a row for ordinary headers too. An implementation with an
    ; ordinal of the same scalar width must not change a plain export.
    ldx m_exports
    jsr record_ordinal_header_rows
    jmp lookup_named_declaration
"""
    source = replace_once(source, """read_public_scalar_header:
    jsr declaration
    jmp require_plain_callable_header
""", public_route)
    source = replace_once(source, """read_external_scalar_header:
    jsr require_plain_callable_header
    jmp declare_external

!zone require_plain_callable_header
require_plain_callable_header:
    jsr ordinal_header_used
    bne .bad
    rts
.bad:
    jmp syntax_at_name
""", """read_external_scalar_header:
    jsr ordinal_header_used
    bne reject_ordinal_callable_header
    jmp compact_ordinal_native_reader

reject_ordinal_callable_header:
    jmp syntax_at_name
""")
    if public_results:
        source = replace_once(source, """read_external_scalar_header:
    jsr ordinal_header_used
    bne reject_ordinal_callable_header
    jmp compact_ordinal_native_reader
""", """read_external_scalar_header:
    ldx #$83
    jsr call_extended_ordinal_parse
    bcc +
    jmp abort
+   jmp compact_ordinal_native_reader
""")
    source = replace_once(source, """    stx ordinal_header_body
    lda declared_type
    sta body_types,x
    jsr ordinal_header_used
    beq .index
    lda declared_array
    ora assembly_source
""", """    sta body_types,x
record_ordinal_header_rows:
    stx ordinal_header_body
    jsr ordinal_header_used
    beq .index
    lda header_typed
    ora declared_array
    ora assembly_source
""")
    source = replace_once(source, """    sta statement_mid,x
    rts
.ordinary:
    jmp parse_expression
""", """    sta statement_mid,x
    rts
.ordinary:
    jmp compact_ordinal_native_reader
""")
    if private_vars:
        return private_var_worker(source)
    start = "; A is the common nonzero length from two already validated rows."
    end = "; A/X is the unsigned scalar value."
    codec = (HERE / "ordinal-descriptor.asm").read_text()
    codec = codec[codec.index(start):codec.index(end)]
    return source + "\n!zone ordinal_callable_compare\n" + codec


def private_var_worker(source):
    source = replace_once(source, "    bit header_by_value\n    bpl reject_ordinal_callable_header\n", "")
    source = replace_once(source, """    tya
.group:
    dex
    sta ordinal_header_refs,x
    cpx parameter_grouped
    bne .group
    lda #typed_argument_word
    clc
""", """    tya
    ldx #$8a
    jsr call_extended_ordinal_parse
    bcs abort_scoped_ordinal_parse
""")
    source = replace_once(source, "    bcc +\n    jmp abort\n+   jmp compact_ordinal_native_reader\n",
                          "    bcc +\nabort_scoped_ordinal_parse:\n    jmp abort\n+   jmp compact_ordinal_native_reader\n")
    header = source.index("record_ordinal_callable_header:\n")
    next_reader = source.index("; X identifies a formal", header)
    source = source[:header] + """record_ordinal_callable_header:
    sta body_types,x
    cpx m_exports
    bcc record_ordinal_header_rows
    lda #$ff                    ; private implementation
    bne .record
record_ordinal_header_rows:
    lda #$fe                    ; public declaration or implementation
.record:
    stx ordinal_header_body
    tay
    ldx #$8a
    jsr call_extended_ordinal_parse
    bcs abort_scoped_ordinal_parse
    ldx ordinal_header_body
    rts

""" + source[next_reader:]
    source = replace_once(source, "    stx ordinal_callable_lane\n    lda active_body\n",
                          "    lda active_body\n")
    source = replace_once(source, "    ora ordinal_callable_lane\n", "    ora parameter_index\n")
    nominal = source.index("read_nominal_ordinal_formal:\n")
    numeric = source.index("!zone read_ordinal_formal_operand\n", nominal)
    source = source[:nominal] + """read_nominal_ordinal_formal:
    lda #0
    tay
    ldx #$8a
    jsr call_extended_ordinal_parse
    ldx last_error
    beq +
    jmp abort
+   rts

""" + source[numeric:]
    source = replace_once(source, "    bne .bad\n    jsr ordinal_scalar_width\n", """    bne .bad
    lda parameter_kinds,x
    cmp #typed_argument_var_word
    bcs .ordinary
    jsr ordinal_scalar_width
""")
    return replace_once(source, """.plain_result:
    lda #0
    sta ordinal_nominal_call
    lda ordinal_callable_rows,y
""", """.plain_result:
    lda #0
    sta ordinal_nominal_call
    pla
    pha
    cmp #typed_body_marker
    bcs .native
    lda ordinal_callable_rows,y
""")


def measure(folder, symbols, acme):
    layout = read_symbols(symbols)
    hosted = bool(layout["hosted"])
    bindings = {name: value for name, value in layout.items()
                if name not in (*ENTRIES, "end_worker", "ordinal_scratch")}
    bindings.update(ordinal_callable_work=ORDINAL_CALLABLE_WORK, ordinal_scratch=ORDINAL_CALLABLE_SCRATCH)
    bindings["compact_ordinal_native_reader"] = 0xD270
    work = signed_worker(hosted)
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source = f"""* = ${LOAN_END:04x}
{vectors}{work}
end_callable_worker:
!if ordinal_case_owners+max_nesting+1 <> ordinal_callable_work {{
    !error "Callable metadata intersects the Case owner stack"
}}
!if ordinal_callable_end > ordinal_scratch {{
    !error "Callable metadata intersects descriptor scratch"
}}
!if ordinal_scratch+8 <> ${LOAN_END:04x} {{
    !error "Descriptor scratch intersects the qualified materializer loan"
}}
"""
    image, labels = assemble_phase(folder, "ordinal-callable-parse-sizing", bindings, source, acme)
    if LOAN_END + len(image) > QUALIFIER_LIMIT:
        raise ValueError(f"Callable size exceeds the materializer loan by {LOAN_END + len(image) - QUALIFIER_LIMIT} bytes")
    packed = len(pack_block(image))
    return len(image), packed, labels["ordinal_callable_end"]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("standalone_symbols", type=Path)
    parser.add_argument("readyos_symbols", type=Path)
    parser.add_argument("--acme", default="acme")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-callable-parse-sizing-") as temporary:
        for host, symbols in (("standalone", args.standalone_symbols), ("ReadyOS", args.readyos_symbols)):
            path = Path(temporary) / host
            path.mkdir()
            decoded, packed, work_end = measure(path, symbols, args.acme)
            print(f"{host} callable Parse needs {decoded} decoded and {packed} packed bytes. "
                  f"Work ends at ${work_end:04x}.")


if __name__ == "__main__":
    main()

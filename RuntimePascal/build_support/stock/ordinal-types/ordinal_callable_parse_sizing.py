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


def signed_worker(hosted, *, public_headers=False):
    source = (HERE / "ordinal-callable-parse.asm").read_text()
    # Generate can reconstruct an argument's descriptor from the call
    # term and remaining arity. The archive needs no separate term lane.
    source = replace_once(source, """    ldx #max_terms
-   dex
    sta ordinal_actual_refs,x
    bne -
""", "")
    source = replace_once(source, "    ldx term_count\n    sta ordinal_actual_refs,x\n", "")
    source = replace_once(source, """    cmp #ordinal_constant_candidate
    beq .ordinary
    ldy ordinal_decl_refs,x
    lda declaration_arity
""", """    cmp #ordinal_constant_candidate
    beq .ordinary
    bit header_by_value
    bpl reject_ordinal_callable_header
    ldy ordinal_decl_refs,x
    lda declaration_arity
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
    source = replace_once(source, ".ordinary:\n    jmp parse_expression\n\n; Use the active body's",
                          ".ordinary:\n    jmp compact_ordinal_native_reader\n\n; Use the active body's")
    public_route = """read_public_scalar_header:
    jsr ordinal_header_used
    bne reject_ordinal_callable_header
    jmp lookup_named_declaration
"""
    if public_headers:
        public_route = """!zone read_public_scalar_header
read_public_scalar_header:
    jsr ordinal_header_used
    beq .ordinary
    ldx m_exports
    cpx #max_exports
    bcs .ordinary
    jsr record_ordinal_header_rows
.ordinary:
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
    start = "; A is the common nonzero length from two already validated rows."
    end = "; A/X is the unsigned scalar value."
    codec = (HERE / "ordinal-descriptor.asm").read_text()
    codec = codec[codec.index(start):codec.index(end)]
    return source + "\n!zone ordinal_callable_compare\n" + codec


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

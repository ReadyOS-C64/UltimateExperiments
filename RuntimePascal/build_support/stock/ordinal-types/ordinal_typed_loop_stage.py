"""Stage checked ordinal endpoints in the native counted-loop path."""

from pathlib import Path
from re import sub

from ordinal_callable_signed_emit import assemble, definitions
from ordinal_parse_stock import edit
from pack_boot import checked_header


HERE = Path(__file__).resolve().parent
PARSE_RAM = 0xFC00
EMIT_SEED = 0xFCB4
EMIT_RAM = 0xFCC0
LOOP_RAM_END = 0xFD50
SYNTAX_RAM_END = 0xFF00
SWAP_RAM = 0xFEE0
COMBINED_SCOPE_BYTES = LOOP_RAM_END - PARSE_RAM
D_SCOPE_RAM = 0xDEFA
COUNTED_ENDPOINT = 0xD226


def configure_loops(source):
    controls = source / "localfor.asm"
    controls.write_text("""; Checked loops use one signed caller site.
!zone checked_for_parse
resolve_for_control:
    lda #0
checked_for_parse_entry:
    jsr compact_ordinal_entry
ordinal_unit_control_site = *-1
    rts
activate_for_control:
    lda #2
    bne checked_for_parse_entry
checked_for_endpoint:
    tax
    lda #1
    bne checked_for_parse_entry

!source "src/ordinal-loop-typed-emit-gate.asm"
""")
    (source / "ordinal-loop-typed-emit-gate.asm").write_bytes(
        (HERE / "ordinal-loop-typed-emit-gate.asm").read_bytes())

    loops = source / "parsefor.asm"
    for source_value in ("    lda .control\n", "    sta var_kinds,x\n    txa\n"):
        edit(loops, source_value + "    jsr .assignment\n",
             source_value + "    jsr checked_for_endpoint\n")
    edit(loops, "    jsr resolve_for_control\n    sta expression_type\n    sta .control_type\n",
         "    jsr resolve_for_control\n    bcc +\n    jmp syntax_at_name\n+\n")
    edit(loops, "    jsr parse_expression\n    pla\n    tax\n.end_terms:",
         "    jsr parse_expression\nordinal_loop_resume_expression = *\n    pla\n    tax\n.end_terms:")
    edit(loops, "    sta statement_target,x\n    rts\n.variable:\n",
         "    sta statement_target,x\n    lda #0\n    sta statement_mid,x\n    rts\n.variable:\n"
         "    and #$ff-local_word_tag\n")
    shrink_counted_worker(source / "ordinal-loop-worker.asm")
    edit(source / "emitflow.asm", "    jmp emit_for_compare\n", "    jmp emit_checked_for_gateway\n")

    main = source / "main.asm"
    main.write_text("ordinal_typed_loops = 1\n" + main.read_text())
    with main.open("a") as layout:
        layout.write(f"\nordinal_loop_parse_ram = ${PARSE_RAM:x}\n"
                     f"ordinal_loop_emit_seed = ${EMIT_SEED:x}\nordinal_loop_emit_ram = ${EMIT_RAM:x}\n"
                     f"ordinal_syntax_swap = ${SWAP_RAM:x}\n"
                     f"ordinal_loop_complete = ${COUNTED_ENDPOINT:x}\n"
                     f"ordinal_loop_endpoint_expression = ${D_SCOPE_RAM:x}\n")


def configure_shared_scope(main):
    main.write_text(f"ordinal_loop_shared_scope = ${SWAP_RAM:x}\n"
                    f"ordinal_syntax_swap_bytes = ${COMBINED_SCOPE_BYTES:x}\n"
                    + main.read_text())


def shrink_counted_worker(worker):
    edit(worker, "    jsr .distance_test\n    jmp .update\n",
         "    jsr .distance_test\n    bne .update\n")
    edit(worker, """    cmp #1
    beq .clear_step                 ; use the ordinary one-step lowering
.keep_magnitude:
    ldx nesting
    lda value
    sta for_step_lo,x
    lda value+1
    sta for_step_hi,x
    clc
    rts
.clear_step:
    ldx nesting
    lda #0
    sta for_step_lo,x
    sta for_step_hi,x
    clc
    rts
""", """    cmp #1
    bne .keep_magnitude
.clear_step:
    lda #0
    tay
    beq .commit
.keep_magnitude:
    ldy value+1
    lda value
.commit:
    ldx nesting
    sta for_step_lo,x
    tya
    sta for_step_hi,x
    clc
    rts
""")
    text = worker.read_text()
    literal = "\n.literal:\n    lda #term_literal\n    jmp ordinal_loop_term\n"
    if literal in text:
        worker.write_text(sub(r"(?m)^([+ ]+)jsr \.literal$", r"\1lda #term_literal\n    jsr ordinal_loop_term",
                              text.replace(literal, "\n")))


def endpoint_complete():
    return """
* = ordinal_loop_complete
    bcc +
    jmp compiler_window_limit
+ !ifdef ordinal_loop_shared_scope {
    lda aux+1
} else {
    txa
}
    pha
    jmp ordinal_loop_endpoint_expression
"""


def route_parse(assignment):
    old = "!zone lookup_nonordinal_unit_variable\nlookup_nonordinal_unit_variable:\n"
    start = assignment.index(old)
    end = assignment.find("\n!zone ", start + len(old))
    if end < 0:
        end = len(assignment)
    return assignment[:start] + """
!zone ordinal_loop_prepare_bridge
lookup_nonordinal_unit_variable:
!ifdef ordinal_loop_shared_scope {
    stx aux+1
    ldx #$84
    jsr ordinal_loop_shared_scope
    bmi .expression
    ldx aux+1
} else {
    jsr ordinal_syntax_swap
    jsr ordinal_loop_parse_ram
    jsr ordinal_syntax_swap
    bmi .expression
}
    rts
.expression:
    jmp ordinal_loop_complete
""" + assignment[end:]


def endpoint_expression():
    return """
!if * > ordinal_loop_endpoint_expression { !error "Private callables cross typed endpoint continuation", * }
* = ordinal_loop_endpoint_expression
    jsr parse_ordinal_assignment
    jmp ordinal_loop_resume_expression
"""


def build_loop_helpers(folder, layout, labels, acme):
    """Build the contiguous syntax image admitted once by RPSTAGE."""
    if "ordinal_typed_loops" not in layout:
        return
    if "stock_rposyn_page" not in layout:
        raise ValueError("Typed loops require boot-admitted syntax stock")
    fields = dict(layout) | {name: labels[name] for name in ("ordinal_var_refs", "ordinal_callable_end",
                                                           "ordinal_scratch", "parse_ordinal_assignment")}
    code, entries = assemble(folder, "ordinal-typed-loop", definitions(fields) + f"""
* = ordinal_loop_parse_ram
!source "{HERE / 'ordinal-loop-typed-parse.asm'}"
ordinal_loop_descriptor = ordinal_callable_end+3
!if ordinal_loop_descriptor >= ordinal_scratch {{ !error "Counted Parse scratch overlaps the codec" }}
!if * > ordinal_loop_emit_seed {{ !error "Typed Parse overlaps Emit entry" }}
* = ordinal_loop_emit_seed
    ldx emit_stmt
    lda statement_mid,x
    jmp ordinal_loop_emit_ram
* = ordinal_loop_emit_ram
!source "{HERE / 'ordinal-loop-typed-emit.asm'}"
end_loop_emit:
* = ordinal_syntax_swap
!source "{HERE / 'ordinal-syntax-swap.asm'}"
""", acme)
    if entries["end_loop_emit"] > LOOP_RAM_END or len(code) != SYNTAX_RAM_END - PARSE_RAM:
        raise ValueError("Checked ordinal loop worker crosses its KERNAL-shadow checkout")
    prefix = code[:entries["end_loop_emit"] - PARSE_RAM]
    bridge = bytes(256) if "ordinal_loop_shared_scope" in layout else code[512:]
    (folder / "ordinal-syntax.bin").write_bytes(checked_header(prefix, 512, 0) + bridge)

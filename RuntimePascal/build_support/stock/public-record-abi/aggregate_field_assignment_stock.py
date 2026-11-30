"""Install the whole-field assignment parser in the Publish bank's Parse loan."""

from os import environ
from pathlib import Path
from re import findall
from subprocess import run

from aggregate_fields import replace_once


HERE = Path(__file__).resolve().parent
ENTRIES = """record_field_copy_ram = bounded_publisher_ram
record_whole_result_fields = 1
stmt_record_field_write = stmt_call|$20
record_field_copy_stage = record_field_copy_ram+3
copy_field_kind = record_field_copy_ram+6
capture_record_copy_origin = record_field_copy_ram+8
mark_record_run_use = record_field_copy_ram+21
record_read_assignment_copy_path = record_field_copy_ram+$24
record_append_field_copy_endpoint = record_field_copy_ram+$27
record_copy_ordinary_unit = $81
record_copy_ordinary_frame = $83
record_copy_ordinary_word_frame = $85
bounded_parse_record_field_copy = $f1
"""


def configure(stage, readyos):
    source = stage / "src"
    rows = source / "rowrecordcopy.asm"
    text = rows.read_text()
    start = text.index("!zone try_record_copy_statement\n")
    end = text.index("!zone emit_record_assignment\n" if readyos else '!source "src/recordcopypath.asm"\n', start)
    extent = "$5e" if readyos else "$60"
    rows.write_text(text[:start] + f'!source "{HERE / "aggregate-field-copy-gates.asm"}"\n'
                    f"    !fill try_record_copy_statement+{extent}-*,0\n\n" + text[end:])

    path = source / "recordcopypath.asm"
    text = replace_once(path.read_text(), "read_copy_path:\n", "read_record_copy_path:\n")
    text = replace_once(text, """.shape:
    jsr select_record_path
    cmp #var_record|type_byte
    bne .not_record
""", """.shape:
    jmp select_record_copy_shape
    !fill 4,0
record_copy_nominal_shape:
""")
    if not readyos:
        text = replace_once(text, ".owner: !byte 0\n", """.owner: !byte 0
copy_path_owner = .owner
copy_path_kind = .kind
""")
        loan = source / "localrecordloan.asm"
        loan.write_text(replace_once(loan.read_text(), "    jsr parse_private_record_values\n",
                                     "    jsr run_with_record_publisher_parked\n"))
        seed = source / "recordpublicseed.asm"
        marker = "!fill stage_assembly_publisher_loader-*,0\n"
        seed.write_text(replace_once(seed.read_text(), marker, marker + """    lda #$92
    jsr transfer_banked_record_publisher
"""))
    path.write_text(text)
    emit = source / "emitflow.asm"
    emit.write_text(replace_once(emit.read_text(), "    cmp #stmt_assign\n    beq .assign\n",
                                "    and #$ff-stmt_boolean_atom\n    beq .assign\n"))
    probe = source / "stringexpressionprobe.asm"
    text = replace_once(probe.read_text(), "    jsr note_ordinal_name\n", """    lda #bounded_parse_record_string_probe
    jsr bounded_actual_veneer
    bne .managed_string
    jsr note_ordinal_name
""")
    probe.write_text(replace_once(text, "    lda .marks\n    ora #1                      ; force the append path",
                                 ".managed_string:\n    lda .marks\n    ora #1                      ; force the append path"))


def build_packet(stage, symbols, arena_symbols, definitions, boot):
    routes = {name: int(value, 16) for name, value in
              findall(r"\b(\w+)\s*=\s*\$(\w+)", arena_symbols.read_text())}
    linked = ("append_record_field_copy_row", "append_aggregate_row_handle", "append_record_pointer_projection",
              "select_ordinary_field_endpoint",
              "select_record_result_field",
              "record_row_projection_mode", "record_field_string_copy", "record_field_array_copy")
    source = stage / "record-field-copy-compiler.asm"
    output = source.with_suffix(".bin")
    source.write_text(definitions + "".join(f"{name} = ${routes[name]:x}\n" for name in linked)
                      + f'!source "{HERE / "aggregate-field-copy-statement.asm"}"\n'
                      + f'!source "{HERE / "aggregate-field-copy-parse.asm"}"\n'
                      + '!if * > record_frame_compiler_ram { !error "Whole-field parser crosses the frame worker" }\n')
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", output, source],
        cwd=stage, check=True)
    raw = output.read_bytes()
    wire = symbols["record_field_copy_ram"].to_bytes(2, "little") + boot["pack_block"](raw)
    if boot["unpack_stream_block"](wire, 2) != (raw, len(wire)):
        raise ValueError("Whole-field compiler changes during packing")
    return raw, wire

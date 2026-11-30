"""Link checked ordinal experiments against the signed host layouts."""

from pathlib import Path
from shutil import copyfile


HERE = Path(__file__).resolve().parent
RELOCATION = 0x90


def replace(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence in {path}: {old!r}")
    path.write_text(text.replace(old, new))


def configure_guard_link(stage, readyos, *, probe=False, split=False):
    src = stage / "src"
    main = src / "main.asm"
    replace(main, "rel_second_page = $40", f"rel_ordinal_guard = ${RELOCATION:02x}\n"
            "rel_second_page = $40")
    replace(main, "    object_typed_end = object_record_aggregate+2\n",
            "    object_ordinal_types = object_record_aggregate+2\n"
            "    object_ordinal_guard = object_ordinal_types\n"
            "    object_typed_end = object_ordinal_types+2\n"
            "    native_ordinal_guard_run = 1\n"
            "    ordinal_runtime_gate = end_buffer_access\n"
            "    err_ordinal_range = err_assembly_pending+1\n")
    validator = src / "validate.asm"
    if split:
        configure_split_validator(main, validator)
        if not readyos:
            replace(src / "linkvalidate.asm", "link_validator_token_bytes = $400-8*hosted\n",
                    "link_validator_token_bytes = $410\n")
            with main.open("a") as stream:
                stream.write("\n!if link_validator_reu+link_validator_token_bytes > typed_parse_seed_reu {"
                             ' !error "ordinal Link stock crosses typed Parse backing" }\n')
    else:
        replace(main, '    !source "src/validatestate.asm"\n',
                '    !source "src/validatestate.asm"\n'
                '    !source "src/ordinal-guard-validate.asm"\n')
        copyfile(HERE / "ordinal-guard-validate.asm", src / "ordinal-guard-validate.asm")
        replace(validator, "    jmp .image_relocation\n", "    jmp validate_ordinal_or_image\n")
        replace(validator, ".image_relocation:\n",
                ".image_relocation:\nordinal_fixture_image_relocation = *\n")
        replace(validator, ".advance:\n    inx\n    inx\n",
                ".advance:\nordinal_fixture_next_relocation = *\n    inx\n    inx\n")
    linker = src / ("linklookup.asm" if readyos else "linker.asm")
    if probe:
        replace(linker, ".begin_relocation:\n", ".begin_relocation:\nordinal_probe_relocate = *\n")
        replace(linker, ".cache:\n", ".cache:\nordinal_probe_relocated = *\n")
    replace(linker, ".local:\n    ldy #1\n", ".local:\n    iny\n")
    # Bring the arithmetic dispatcher inside branch range. The saved bytes
    # cover the new vectors within the fixed standalone/ReadyOS boundaries.
    text = linker.read_text()
    start, finish = text.index("\n.arithmetic:\n"), text.index("\narithmetic_lo:")
    dispatch = text[start:finish]
    linker.write_text(text[:start] + text[finish:])
    replace(linker, "\n.far_var:\n", dispatch + "\n.far_var:\n")
    replace(linker, "    cmp #rel_multiply\n    bcc +\n    jmp .arithmetic\n+\n",
            "    cmp #rel_multiply\n    bcs .arithmetic\n")
    for operator in ("<", ">"):
        replace(linker, f"{operator}allocate_packed_frame\n",
                f"{operator}allocate_packed_frame,{operator}ordinal_runtime_gate\n")
    if readyos:
        resident = src / "resident.asm"
        replace(resident, "    !byte provider_record_aggregate_demand\n",
                "    !byte provider_record_aggregate_demand,provider_record_aggregate_demand\n")
        # Keep the total and the following typed backing address fixed.
        snapshot = src / "readyos_resident.asm"
        replace(snapshot, "host_resident_head_bytes = $d0d", "host_resident_head_bytes = $d0f")
        replace(snapshot, "host_resident_tail_bytes = $cfb", "host_resident_tail_bytes = $cf9")


def configure_split_validator(main, validator):
    # Tighten the relocation branches without moving either public entry.
    # The Catalog variant applies its prefix patch to these same sources.
    replace(main, "    ordinal_runtime_gate = end_buffer_access\n",
            "    ordinal_runtime_gate = end_buffer_access\n"
            "    ordinal_link_gate = $54e0\n")
    with main.open("a") as stream:
        stream.write('\n!if typed_abi_ram+typed_abi_size > ordinal_link_gate {'
                     ' !error "ordinal Link gate crosses active typed validation" }\n')
    replace(validator, """    lda magic
    cmp #'R'
    beq +
    sec
    rts
+
    lda magic+1
    cmp #'P'
    beq +
    sec
    rts
+\n""", """    lda magic
    cmp #'R'
    bne .header_bad
    lda magic+1
    cmp #'P'
    bne .header_bad
""")
    replace(validator, """    cmp #rel_local_call
    bne +
    jmp .call
+   cmp #rel_jump""", """    cmp #rel_local_call
    beq .call
    cmp #rel_jump""")
    text = validator.read_text()
    ordinary, call, jump = (text.index(f"\n.{label}:\n") for label in ("ordinary", "call", "jump"))
    validator.write_text(text[:ordinary] + text[call:jump] + text[ordinary:call] + text[jump:])
    replace(validator, """    lda canonical_high
    beq +
    jmp .invalid
+\n""", """    lda canonical_high
    beq +
    sec
    rts
+\n""")
    replace(validator, """    cmp #rel_modulo+1
    bcc +
    jmp .invalid
+\n""", """    cmp #rel_modulo+1
    bcc +
    rts
+\n""")
    replace(validator, """.image_relocation:
    cmp #rel_state_reference
    beq .state_reference
    tay
""", """.image_relocation:
    cmp #rel_state_reference
    beq .state_reference
    cmp #rel_ordinal_guard
    bne +
    lda magic+2
    cmp #object_ordinal_guard
    bcc .late_bad
    ldy #<reserve_operand
    jsr ordinal_link_gate
    bcc .advance
    rts
+   tay
""")
    with validator.open("a") as stream:
        stream.write('\n!if >reserve_operand <> $4c { !error "ordinal operand reserve changes page" }\n')

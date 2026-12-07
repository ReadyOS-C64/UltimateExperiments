"""Stage and pack the native counted-loop compiler overlay."""

from os import environ
from pathlib import Path
from re import sub
from struct import pack
from subprocess import run

from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent

WORKER_RAM = 0xD100
WORKER_LIMIT = 0xD300

BORROWED_LABELS = ("control_type", "control", "entry_test", "step_test",
                   "end_terms", "store", "variable", "term")


def configure_banked_loop(folder):
    parser = folder / "src/parser.asm"
    text = parser.read_text()
    old = """    pha
    lda expression_type
    sta literal_type
    pla
    cmp #'0'
    bcs .decimal
    jsr prefixed_number
    jmp .signed
"""
    new = """    ldx expression_type
    stx literal_type
    bcc .decimal                 ; radix prefix matches enter with carry set
    jsr prefixed_number
    beq .signed                  ; width validation leaves Z set
"""
    assert text.count(old) == 1
    parser.write_text(text.replace(old, new))

    source = folder / "src/parsefor.asm"
    text = source.read_text()
    text = text.replace(
        "for_step_lo = case_selectors\nfor_step_hi = case_labels\n",
        "for_step_lo = ordinal_loop_limit-2*(max_nesting+1)\n"
        "for_step_hi = for_step_lo+max_nesting+1\n")
    prepare_start = text.index("    jsr .read_step\n")
    prepare_end = prepare_start + len("    jsr .read_step\n")
    finish_start = text.index("    ; Continue reaches the strict test.")
    finish_end = text.index("    lda #stmt_jump\n", finish_start)
    finish = "    ldy .entry_test\n" + text[finish_start:finish_end]
    helpers_start = text.index("\n.read_step:\n")
    helpers_end = text.index("\nenter_nesting:\n", helpers_start)
    helpers = text[helpers_start:helpers_end]
    prepare_mark = "    bcs .step_done\n"
    begin = helpers.index(prepare_mark) + len(prepare_mark)
    optional = """    +try_kw key_step
    lda #<prepare_ordinal_loop
    bcc +
    lda #<clear_ordinal_loop
+   jsr .with_ordinal
"""
    helpers = "\n.read_step:\n" + helpers[begin:]
    helpers = helpers.replace("beq .step_done", "beq .clear_step")
    helpers = helpers.replace(".step_done:\n    rts", """    clc
    rts
.clear_step:
    ldx nesting
    lda #0
    sta for_step_lo,x
    sta for_step_hi,x
    clc
    rts""")

    text = (text[:helpers_start]
            + '\n!source "src/counted-step-gateway.asm"\n'
            + text[helpers_end:])
    text = (text[:finish_start] + "    lda #<finish_ordinal_loop\n    jsr .with_ordinal\n\n"
            + text[finish_end:])
    text = text[:prepare_start] + optional + text[prepare_end:]
    text += "\n"
    # Export the existing per-loop state and term builders from their zone.
    aliases_at = text.index("\n!source \"src/counted-step-gateway.asm\"\n")
    aliases = "".join(f"ordinal_loop_{name} = .{name}\n" for name in BORROWED_LABELS)
    text = text[:aliases_at] + "\n" + aliases + text[aliases_at:]
    text = (
        f"ordinal_loop_ram = ${WORKER_RAM:04x}\n"
        f"ordinal_loop_limit = ${WORKER_LIMIT:04x}\n"
        "prepare_ordinal_loop = ordinal_loop_ram\n"
        "finish_ordinal_loop = ordinal_loop_ram+3\n"
        "clear_ordinal_loop = ordinal_loop_ram+6\n\n"
        + text)
    source.write_text(text)
    (folder / "src/counted-step-gateway.asm").write_text(
        (HERE / "counted-step-gateway.asm").read_text())

    worker = (
        "!zone ordinal_loop_worker\n"
        "    jmp .read_step\n"
        "    jmp .finish\n"
        "    jmp .clear_step\n"
        ".finish:\n"
        + finish +
        "    clc\n    rts\n"
        + helpers
    )
    for name in BORROWED_LABELS:
        worker = sub(r"\." + name + r"\b", "ordinal_loop_" + name, worker)
    (folder / "src/ordinal-loop-worker.asm").write_text(worker)


def assemble_worker(folder, layout, acme):
    output = folder / "ordinal-loop-worker.bin"
    glue = folder / "ordinal-loop-layout.asm"
    symbols = "\n".join(f"{name} = ${value:x}" for name, value in layout.items())
    glue.write_text(f"""!cpu 6510
{symbols}
* = ordinal_loop_ram
!macro kw .word {{
    ldx #(.word-keywords)
    jsr expect_word
}}
!macro try_kw .word {{
    ldx #(.word-keywords)
    jsr match_word
}}
!source "src/ordinal-loop-worker.asm"
!if * > for_step_lo {{ !error "counted-loop worker overlaps its nesting scratch" }}
""")
    run([acme, "-f", "plain", "--strict-segments", "-o", str(output), glue.name],
        cwd=folder, check=True)
    return output.read_bytes()


def checked_ordinal_stock(worker, *, end_markers=0):
    tokens = pack("<H", WORKER_RAM) + pack_block(worker)
    decoded, end = unpack_stream_block(tokens, 2)
    assert decoded == worker and end == len(tokens)
    packet = checked_header(tokens + bytes(2 * end_markers), 0x100, 0)
    assert rolling_sum(packet) == (0, 0)
    return packet, len(tokens)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected ordinal integration hook {old!r}")
    return text.replace(old, new)


def edit(path, old, new):
    path.write_text(replace_once(path.read_text(), old, new))


def configure(stage, readyos):
    run(["patch", "--quiet", "-p1", "-i", str(HERE / "counted-step.patch")],
        cwd=stage, check=True)
    configure_banked_loop(stage)
    if readyos:
        configure_readyos(stage)
    else:
        configure_standalone(stage)


def configure_readyos(stage):
    reader = stage / "native-bounded-stock-read.asm"
    text = reader.read_text()
    prefix = text.index("    ldy #0\n")
    part = text.index(".part:\n", prefix)
    text = text[:prefix] + """    ldy #0
.next:
    jsr .part
    bcs .done
    ldy .seal_index+1
    iny
    cpy #.seal_low-.end_page
    bne .next
    clc
.done:
    rts
""" + text[part:]
    text = replace_once(text, ".bad:\n    sec\n.done:\n    rts\n",
                        ".bad:\n    sec\n    rts\n")
    for previous, ordinal in (
        (">record_field_copy_packet_end", ">ordinal_loop_packet_end"),
        ("record_field_copy_seal_low", "ordinal_loop_seal_low"),
        ("record_field_copy_seal_high", "ordinal_loop_seal_high"),
    ):
        text = replace_once(text, previous + " }", previous + "," + ordinal + " }")
    reader.write_text(text)
    worker = stage / "src/ordinal-loop-worker.asm"
    text = worker.read_text()
    text = replace_once(text, "\n.literal:\n    lda #term_literal\n    jmp ordinal_loop_term\n", "\n")
    worker.write_text(text.replace("jsr .literal\n", "jsr append_ordinal_literal\n"))
    parser = stage / "src/parsefor.asm"
    edit(parser, '!source "src/counted-step-gateway.asm"\n', """ordinal_gateway_ram = *
ordinal_gateway_bytes = 47
.with_ordinal = ordinal_gateway_ram
    !fill ordinal_gateway_bytes,0
""")
    with parser.open("a") as parser:
        parser.write("""
append_ordinal_literal:
    lda #term_literal
    jmp ordinal_loop_term
""")


def configure_standalone(stage):
    source = stage / "src"
    edit(source / "parser.asm",
         "    beq .signed                  ; width validation leaves Z set\n.decimal:\n",
         "    beq .signed                  ; width validation leaves Z set\n"
         "    !byte $ea                   ; keep the linked parser tail at its old addresses\n.decimal:\n")
    main = source / "main.asm"
    text = replace_once(main.read_text(),
                        "bounded_signature_stock_pages+fixed_array_compiler_pages+record_arena_stock_pages\n",
                        "bounded_signature_stock_pages+fixed_array_compiler_pages+record_arena_stock_pages+1\n")
    text = replace_once(text, "phase_token_budget = $2214-scanner_seed_reclaim",
                        "phase_token_budget = $2217-scanner_seed_reclaim")
    text = replace_once(text,
        "record_publisher_backup_reu = bounded_signature_stock_reu+record_arena_packet_pages*$100\n",
        """ordinal_arena_pages = record_arena_packet_pages+1
ordinal_arena_stage = record_arena_stage_ram-$100
record_publisher_backup_reu = bounded_signature_stock_reu+ordinal_arena_pages*$100
""")
    text = replace_once(text, "record_arena_packet_pages+3", "ordinal_arena_pages+3")
    main.write_text(text)

    stock = source / "recordstockloader.asm"
    text = stock.read_text()
    arena = HERE.parent / "public-record-abi"
    cold_mapper = arena / "aggregate-arena-cold-mapper.asm"
    mapper = cold_mapper.read_text()
    stock_pages = "record_file_pages-record_arena_stock_pages"
    mapper = replace_once(mapper, "cmp #" + stock_pages, "cmp #" + stock_pages + "-1")
    mapper = replace_once(mapper, "cmp #record_file_pages-record_arena_packet_pages",
                          "cmp #record_file_pages-ordinal_arena_pages")
    path = source / "ordinal-record-cold-mapper.asm"
    path.write_text(mapper)
    text = replace_once(text, f'!source "{cold_mapper}"', '!source "src/ordinal-record-cold-mapper.asm"')
    text = replace_once(text,
        "adc #(>record_arena_stage_ram)-(record_file_pages-record_arena_packet_pages)-1",
        "adc #(>ordinal_arena_stage)-(record_file_pages-ordinal_arena_pages)-1")
    text = replace_once(text,
        "adc #(>record_field_copy_ram)-(record_file_pages-record_arena_stock_pages)-1",
        "adc #(>record_field_copy_ram)-(record_file_pages-record_arena_stock_pages)")
    stock.write_text(text)

    original_mount = arena / "aggregate-arena-mount.asm"
    text = replace_once(original_mount.read_text(), "    jmp unpack_two_staged_blocks\n",
                        "    jmp install_ordinal_and_arena\n")
    text = replace_once(text, "!word record_arena_stage_ram, record_arena_stock_reu",
                        "!word ordinal_arena_stage, record_arena_stock_reu")
    text = replace_once(text, "!word record_arena_packet_pages*$100", "!word ordinal_arena_pages*$100")
    mount = stage / "ordinal-arena-mount.asm"
    mount.write_text(text)
    edit(stage / "native-string-signatures.asm", f'!source "{original_mount}"', f'!source "{mount}"')
    edit(source / "parsefor.asm", "\n.assignment:\n", """
; The existing Record veneer keeps IRQs masked and restores the entry
; mapping. Hide I/O only after DMA, then skip the sealed ordinal page.
install_ordinal_and_arena:
    dec $01
    jsr unpack_staged_block
    inc dma_c64+1
    jmp unpack_two_staged_blocks

.assignment:
""")


def build_ordinal_stock(stage, layout, *, hosted=False):
    code = assemble_worker(stage, layout, environ.get("ACME", "acme"))
    if "ordinal_emit_suffix_ram" in layout and layout["ordinal_loop_ram"] + len(code) > layout["ordinal_emit_suffix_ram"]:
        raise ValueError("Counted-loop worker overlaps the ReadyOS Emit suffix")
    packet, size = checked_ordinal_stock(code, end_markers=2 if hosted else 0)
    (stage / "ordinal-loop-stock.bin").write_bytes(packet)
    raw = (stage / "app.raw.prg").read_bytes()
    low = layout["seed_for_parser"] - int.from_bytes(raw[:2], "little") + 2
    (stage / "ordinal-loop-low.bin").write_bytes(raw[low:low + layout["for_parser_size"]])
    print(f"Ordinal Parse stock uses {len(code)} decoded and {size} packed bytes.", flush=True)
    return packet


def readyos_ordinal_packet(stage, layout):
    packet = build_ordinal_stock(stage, layout, hosted=True)
    return packet, (
        f"ordinal_loop_packet_end = ${layout['bounded_compiler_stage']+len(packet):04x}\n"
        f"ordinal_loop_seal_low = {packet[-2]}\n"
        f"ordinal_loop_seal_high = {packet[-1]}\n"
    )


def assemble_readyos_ordinal_gateway(stage, layout, acme=None):
    source = stage / "ordinal-gateway.asm"
    image = source.with_suffix(".bin")
    gateway_ram = layout["ordinal_gateway_ram"]
    gateway_size = layout["ordinal_gateway_bytes"]
    if "compact_ordinal_worker" in layout:
        from ordinal_private_parse_stage import READY_COMPACT_GATE_OFFSETS

        bindings = "".join(f"{name} = ${layout[name]:x}\n"
                           for name in ("ordinal_gateway_ram", "ordinal_gateway_bytes",
                                        "dma", "compact_ordinal_worker"))
        if "ordinal_typed_loops" in layout:
            bindings += "ordinal_typed_loops = 1\n"
        checks = "".join(f'!if {name} <> ${layout[name]:x} {{ !error "Ordinal gateway {name} moved" }}\n'
                         for name in READY_COMPACT_GATE_OFFSETS)
        source.write_text(f"""!cpu 6510
{bindings}
* = ordinal_gateway_ram
!zone ordinal_gateway
!source "src/ordinal-parse-compact-veneer.asm"
{checks}
""")
    else:
        source.write_text(f"""!cpu 6510
!source "app.sym"
* = ordinal_gateway_ram
!zone ordinal_gateway
!source "src/counted-step-gateway.asm"
!if *-ordinal_gateway_ram <> ordinal_gateway_bytes {{
    !error "Ordinal gateway crosses its restored BASIC RAM slot"
}}
""")
    run([acme or environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
         "-o", str(image), source.name], cwd=stage, check=True)
    veneer = image.read_bytes()
    if len(veneer) != gateway_size:
        raise ValueError("Ordinal gateway crosses its restored BASIC RAM slot")
    return veneer


def readyos_ordinal_gateway(stage, layout, copy_stock, boot):
    veneer = assemble_readyos_ordinal_gateway(stage, layout)
    _, selector_end = boot["unpack_stream_block"](copy_stock, 2)
    _, field_end = boot["unpack_stream_block"](copy_stock, selector_end + 2)
    block = pack("<H", layout["ordinal_gateway_ram"]) + boot["pack_block"](veneer)
    return boot["checked_header"](copy_stock[:field_end] + block, len(copy_stock), 0)


def standalone_ordinal_packet(stage, layout, compiler_stock):
    cold_stage = layout["ordinal_arena_stage"]
    if (cold_stage != layout["record_arena_packet_ram"] or
            cold_stage + layout["ordinal_arena_pages"] * 256 != layout["asm_bounded_stock_end"]):
        raise ValueError("Ordinal and Record staging escapes its CPU loan")
    packet = build_ordinal_stock(stage, layout)
    tail = layout["record_arena_packet_pages"] * 256
    return compiler_stock[:-tail] + packet + compiler_stock[-tail:]

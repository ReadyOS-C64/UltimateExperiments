"""Stage the opt-in checked Pascal ordinal Parse worker."""

from os import environ
from pathlib import Path
from re import findall
from struct import pack
from subprocess import run

from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
WORKER_RAM = 0xD300
DESCRIPTORS = 0xDA00
CANDIDATE = 0xDB00
WORK = 0xDB96
SCRATCH = 0xDBD6
LOAN_END = 0xDC10
REU_PAGE = 0x08
PACKET_PAGES = 7
COMPACT_PACKET_PAGES = PACKET_PAGES + 1
ENTRIES = (
    "ordinal_parse_start", "declare_ordinal_or_ordinary_type", "read_ordinary_alias_kind",
    "read_ordinal_variable_type", "record_ordinal_variable", "parse_ordinal_variable_initializer",
    "parse_ordinal_initializer_value", "parse_ordinal_assignment", "parse_ordinal_variable_operand",
    "parse_ordinal_constant_operand", "lookup_nonordinal_unit_variable", "parse_ordinal_comparison",
    "infer_ordinal_case_type", "parse_ordinal_case_selector", "read_ordinal_case_label",
)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected ordinal Parse stock hook {old!r}")
    return text.replace(old, new)


def edit(path, old, new):
    path.write_text(replace_once(path.read_text(), old, new))


def assemble_worker(folder, layout, acme):
    definitions = {name: value for name, value in layout.items() if name not in ENTRIES}
    definitions.update(
        infer_expression_type=layout["infer_case_selector_width"],
        ordinal_buffer=DESCRIPTORS,
        ordinal_candidate=CANDIDATE,
        ordinal_parse_work=WORK,
        ordinal_scratch=SCRATCH,
        ordinal_source=layout["ptr"],
        ordinal_target=layout["aux"],
    )
    source = folder / "ordinal-parse-worker.asm"
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source.write_text("!cpu 6510\n" + "".join(f"{key} = ${value:x}\n" for key, value in definitions.items())
                      + f"""
!macro punctuation .char {{
    lda #.char
    jsr expect_char
}}
* = ${WORKER_RAM:x}
{vectors}
!source "{HERE / 'ordinal-descriptor.asm'}"
!source "{HERE / 'ordinal-declarations.asm'}"
!source "{HERE / 'ordinal-assignment-parse.asm'}"
!source "{HERE / 'ordinal-condition-parse.asm'}"
!if * > ordinal_buffer {{ !error "Ordinal Parse worker crosses its descriptor arena" }}
!if ordinal_candidate+ordinal_enum_members+ordinal_max_enum_members*ordinal_name_bytes > ordinal_parse_work {{
    !error "Ordinal candidate crosses the Parse work area"
}}
!if ordinal_scratch+8 > ${LOAN_END:x} {{ !error "Ordinal Parse work crosses the qualifier materializer" }}
""")
    image = source.with_suffix(".bin")
    symbols = source.with_suffix(".sym")
    run([acme, "--strict-segments", "-f", "plain", "-l", symbols, "-o", image, source],
        cwd=folder, check=True)
    layout = {name: int(address, 16) for name, address in
              findall(r"\b(\w+)\s*=\s*\$(\w+)", symbols.read_text())}
    return image.read_bytes(), layout


def encode_stock(worker):
    offset = 0
    pages = []
    sizes = []
    while offset < len(worker):
        end = min(offset + 320, len(worker))
        target = pack("<H", WORKER_RAM + offset)
        while True:
            wire = target + pack_block(worker[offset:end])
            if len(wire) <= 250:  # the ReadyOS decoder reads three blocks
                break
            end -= 1
        page = checked_header(wire + bytes(4), 256, 0)
        decoded, used = unpack_stream_block(page, 2)
        if bytes(decoded) != worker[offset:end] or used != len(wire) or rolling_sum(page) != (0, 0):
            raise ValueError("Ordinal Parse page changes during checked packing")
        pages.append(page)
        sizes.append(len(wire))
        offset = end
    if len(pages) != PACKET_PAGES:
        raise ValueError(f"Ordinal Parse stock needs {len(pages)} pages with {PACKET_PAGES} reserved")
    return pages, sizes


def configure(stage, readyos, *, compact=False):
    source = stage / "src"
    main = source / "main.asm"
    pages = COMPACT_PACKET_PAGES if readyos and compact else PACKET_PAGES
    main.write_text(f"""native_ordinal_parse_stock = 1
ordinal_parse_worker_ram = ${WORKER_RAM:x}
ordinal_parse_worker_end = ${DESCRIPTORS:x}
ordinal_parse_stock_pages = {pages}
""" + main.read_text())
    if readyos:
        reader = stage / "native-bounded-stock-read.asm"
        text = reader.read_text()
        for suffix, symbol in (
            ("packet_end", ">ordinal_loop_packet_end"), ("seal_low", "ordinal_loop_seal_low"),
            ("seal_high", "ordinal_loop_seal_high"),
        ):
            prefix = ">" if suffix == "packet_end" else ""
            refs = ",".join(f"{prefix}ordinal_parse_{index}_{suffix}" for index in range(pages))
            text = replace_once(text, f"{symbol} }}", f"{symbol},{refs} }}")
        reader.write_text(text)
    else:
        configure_standalone(source, main)


def configure_standalone(source, main):
    edit(main, "record_arena_stock_pages+1\n", "record_arena_stock_pages+1+ordinal_parse_stock_pages\n")
    edit(main, "        typed_abi_reu = $50e0\n", "        typed_abi_reu = $5138\n")
    edit(main, "phase_token_budget = $2217-scanner_seed_reclaim",
         "phase_token_budget = $2218-scanner_seed_reclaim")
    mapper = source / "ordinal-record-cold-mapper.asm"
    text = replace_once(mapper.read_text(), "    !byte .bounded_middle_file,.bounded_tail_file\n",
                        "    !byte .bounded_middle_file,.bounded_tail_file,.ordinal_first_file_page\n")
    text = replace_once(text, ".bounded_tail_file = .bounded_middle_file+bounded_signature_middle_pages\n",
                        ".bounded_tail_file = .bounded_middle_file+bounded_signature_middle_pages\n"
                        ".ordinal_first_file_page = record_file_pages-record_arena_stock_pages-1-ordinal_parse_stock_pages\n")
    text = replace_once(text, "    !if *-.page_delta <> .run_count",
                        "    +reu_page_delta .ordinal_first_file_page,ordinal_parse_stock_reu_page\n"
                        "    !if *-.page_delta <> .run_count")
    mapper.write_text(text)
    loader = source / "recordstockloader.asm"
    mount = (HERE / "ordinal-parse-standalone-mount.asm").read_text()
    loader.write_text(f"ordinal_parse_stock_reu_page = ${REU_PAGE:x}\n" + mount + "\n"
                      + loader.read_text())
    edit(source / "localrecordloan.asm",
         "    lda record_stock_loaded\n    bne .ready\n",
         "")


def configure_standalone_emit_backing(stage, *, compact=False):
    from ordinal_private_emit_transport import ASSET_PAGES

    parse_pages = COMPACT_PACKET_PAGES if compact else PACKET_PAGES
    emit_page = REU_PAGE + parse_pages
    source = stage / "src"
    main = source / "main.asm"
    edit(main, "record_arena_stock_pages+1+ordinal_parse_stock_pages\n",
         "record_arena_stock_pages+1+ordinal_parse_stock_pages+ordinal_emit_stock_pages\n")
    edit(main, f"ordinal_parse_stock_pages = {PACKET_PAGES}\n",
         f"ordinal_parse_stock_pages = {parse_pages}\nordinal_emit_stock_pages = {ASSET_PAGES}\n")
    edit(main, "        typed_abi_reu = $5138\n", "        typed_abi_reu = $513a\n")
    edit(main, "phase_token_budget = $2218-scanner_seed_reclaim",
         "phase_token_budget = $2268-scanner_seed_reclaim")
    saved_page = emit_page + ASSET_PAGES
    edit(main, "saved_result_parse_reu = main_seed_size\n",
         f"saved_result_parse_reu = ${saved_page:02x}00\nsaved_result_parse_bank = 1\n")
    edit(main, "saved_result_boot_bytes = cache_first_page*$100-saved_result_parse_reu\n",
         "saved_result_boot_bytes = $200\n")
    mapper = source / "ordinal-record-cold-mapper.asm"
    edit(mapper, ",.ordinal_first_file_page\n", ",.ordinal_first_file_page,.ordinal_emit_file_page\n")
    edit(mapper, "-1-ordinal_parse_stock_pages\n",
         "-1-ordinal_parse_stock_pages-ordinal_emit_stock_pages\n"
         ".ordinal_emit_file_page = .ordinal_first_file_page+ordinal_parse_stock_pages\n")
    edit(mapper, "    !if *-.page_delta <> .run_count",
         "    +reu_page_delta .ordinal_emit_file_page,ordinal_emit_stock_reu_page\n"
         "    !if *-.page_delta <> .run_count")
    return emit_page


def build_pages(stage, layout, acme=None):
    compact = "compact_ordinal_worker" in layout
    expected_pages = COMPACT_PACKET_PAGES if compact else PACKET_PAGES
    if (layout["ordinal_loop_limit"] != WORKER_RAM or
            layout["aggregate_qualifier_materializer_ram"] != LOAN_END or
            layout["ordinal_parse_stock_pages"] != expected_pages):
        raise ValueError("Ordinal Parse stock crosses another signed compiler loan")
    acme = acme or environ.get("ACME", "acme")
    if compact:
        from ordinal_private_parse_stage import assemble_compact_scope, encode_compact_scope

        regions, labels = assemble_compact_scope(stage, layout, acme)
        (address, dispatch), (worker_address, code) = regions
        if worker_address != WORKER_RAM or address != layout["compact_ordinal_worker"]:
            raise ValueError("Private ordinal stock changes its linked address")
        pages, sizes = encode_compact_scope(regions)
        (stage / "ordinal-parse-worker.bin").write_bytes(code)
        (stage / "ordinal-parse-dispatch.bin").write_bytes(dispatch)
        (stage / "ordinal-parse-worker.sym").write_text(
            "".join(f"{name} = ${address:x}\n" for name, address in labels.items()))
    else:
        code, _ = assemble_worker(stage, layout, acme)
        pages, sizes = encode_stock(code)
    (stage / "ordinal-parse-stock.bin").write_bytes(b"".join(pages))
    print(f"Ordinal language Parse stock uses {len(code)} decoded bytes and "
          f"{sum(sizes)} encoded bytes across {len(pages)} checked pages.", flush=True)
    return pages


def readyos_packet(stage, layout):
    pages = build_pages(stage, layout)
    fields = "".join(
        f"ordinal_parse_{index}_packet_end = ${layout['bounded_compiler_stage']+256:04x}\n"
        f"ordinal_parse_{index}_seal_low = {page[-2]}\n"
        f"ordinal_parse_{index}_seal_high = {page[-1]}\n"
        for index, page in enumerate(pages)
    )
    return b"".join(pages), fields


def standalone_packet(stage, layout, compiler_stock):
    emit_pages = layout.get("ordinal_emit_stock_pages", 0)
    parse_end = REU_PAGE + layout["ordinal_parse_stock_pages"]
    if (parse_end + emit_pages) * 256 > layout["indexed_boot_stock_reu"]:
        raise ValueError("Ordinal compiler stock crosses checked indexed backing")
    packet = b"".join(build_pages(stage, layout))
    if emit_pages:
        from ordinal_private_emit_transport import build_native_emit_stock

        if layout["ordinal_emit_stock_reu_page"] != parse_end:
            raise ValueError("Private Generate stock crosses checked Parse pages")
        emit_end = (parse_end + emit_pages) * 256
        saved_parse_end = layout["saved_result_parse_reu"] + layout["saved_result_boot_bytes"]
        if not emit_end <= layout["saved_result_parse_reu"] < saved_parse_end <= layout["indexed_boot_stock_reu"]:
            raise ValueError("Saved-result Parse backup crosses checked compiler stock")
        emit_packet = build_native_emit_stock(stage, layout, environ.get("ACME", "acme"))
        if len(emit_packet) != emit_pages * 256:
            raise ValueError("Private Generate packet changed its cold mapper extent")
        packet += emit_packet
    tail = (layout["record_arena_stock_pages"] + 1) * 256
    return compiler_stock[:-tail] + packet + compiler_stock[-tail:]

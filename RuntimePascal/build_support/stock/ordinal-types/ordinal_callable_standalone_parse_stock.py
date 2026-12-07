"""Pack the direct-local callable Parse stage in standalone compiler backing."""

from os import environ
from struct import pack

from ordinal_callable_compact_stage import assemble_callable_scope, configure
from ordinal_parse_stock import COMPACT_PACKET_PAGES, replace_once
from ordinal_typed_loop_stage import build_loop_helpers
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


PARSE_PAGE = 0x14
PARSE_PAGES = 12
PAGE_BYTES = 256


def configure_stock(stage, *, public_headers=False):
    source = stage / "src"
    main = source / "main.asm"
    main.write_text(replace_once(
        main.read_text(), f"ordinal_parse_stock_pages = {COMPACT_PACKET_PAGES}\n",
        f"ordinal_parse_stock_pages = {PARSE_PAGES}\nordinal_callable_parse_reu_page = ${PARSE_PAGE:x}\n",
    ))
    loader = source / "recordstockloader.asm"
    loader.write_text(replace_once(
        loader.read_text(), "ordinal_parse_stock_reu_page = $8\n",
        "ordinal_parse_stock_reu_page = ordinal_callable_parse_reu_page\n",
    ))
    configure(source, False, with_ord=True, public_headers=public_headers)
    if ("ordinal_local_variables = 1" in main.read_text()
            or environ.get("SIGNED_RUNTIME_ORDINAL_NOMINAL") == "1"):
        loader.write_text(replace_once(
            loader.read_text(), "    and #$f8\n    sta $01\n    jsr unpack_staged_block\n",
            "    and #$f8\n    sta $01\n    jsr unpack_two_staged_blocks\n",
        ))

    if "ordinal_typed_loops = 1" in main.read_text():
        main.write_text(replace_once(main.read_text(),
            "array_reference_ram = $a200", "array_reference_ram = $a202"))
        content = main.read_text()
        phase_budget = next(line for line in content.splitlines() if line.startswith("phase_token_budget = "))
        main.write_text(replace_once(content, phase_budget + "\n", phase_budget + "+1\n"))
        loader.write_text(replace_once(loader.read_text(), """
.destination:
    sta dma_reu+1
    lda #>load_stage
    sta dma_c64+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
    lda #1
    sta dma_len+1
    sta dma_reu+2
    lda #$90
    jmp dma
""", """
.destination:
    jsr source_reu_setup
    lda #>load_stage
    sta dma_c64+1
    inc dma_len+1
    inc dma_reu+2
    lda #$90
    jmp dma
"""))
        loader.write_text(replace_once(loader.read_text(), '.name: !text "RPRSTJ,S"\n.name_end:\n', ''))
        loader.write_text(replace_once(loader.read_text(), """    sta dma_reu+1
    lda #>load_stage
    sta dma_c64+1
    lda #1
    sta dma_reu+2
    sta dma_len+1
    lda #0
    sta dma_c64
    sta dma_reu
    sta dma_len
""", """    jsr source_reu_setup
    inc dma_reu+2
    lda #>load_stage
    sta dma_c64+1
    inc dma_len+1
"""))
        loader.write_text(replace_once(
            loader.read_text(), "    dex\n    bne .page\n    clc\n.done:\n",
            """    dex
    bne .page
    ; Call-name records are empty before Parse. Verify the immutable
    ; worker there before checking out any live fixed-array rows.
    lda #stock_rposyn_page
    jsr source_reu_setup
    lda #ordinal_stock_bank
    sta dma_reu+2
    lda #>call_names
    sta dma_c64+1
    lda #2
    sta dma_len+1
    lda #$91
    jsr dma
    ldx #>(call_names+$200)
    jsr checksum_through_page
    cmp #1                       ; carry reports a nonzero seal
.done:
""",
        ))


def encode_region(address, region, *, limit=PAGE_BYTES-2):
    offset = 0
    while offset < len(region):
        end = min(len(region), offset + 320)
        wire = pack("<H", address + offset) + pack_block(region[offset:end])
        while len(wire) > limit:
            end -= 1
            wire = wire[:2] + pack_block(region[offset:end])
        if unpack_stream_block(wire, 2) != (region[offset:end], len(wire)):
            raise ValueError("Callable Parse page did not round trip")
        yield wire
        offset = end


def build_parse_stock(stage, layout, acme):
    if layout["hosted"] or layout["ordinal_parse_stock_pages"] != PARSE_PAGES:
        raise ValueError("Callable Parse needs the standalone compact stock reservation")
    start = layout["ordinal_callable_parse_reu_page"] * PAGE_BYTES
    end = start + PARSE_PAGES * PAGE_BYTES
    saved_end = layout["saved_result_parse_reu"] + layout["saved_result_boot_bytes"]
    if not saved_end <= start < end <= layout["indexed_boot_stock_reu"]:
        raise ValueError("Callable Parse crosses standalone saved-result or indexed backing")
    regions, labels = assemble_callable_scope(
        stage, layout, acme, public_headers=bool(layout.get("ordinal_public_headers")),
    )
    build_loop_helpers(stage, layout, labels, acme)
    dispatch, sites, local, callables = regions
    loop_end = layout["ordinal_loop_ram"] + (stage / "ordinal-loop-worker.bin").stat().st_size
    if sites[0] < loop_end:
        raise ValueError("Callable return sites overlap the counted-loop worker")
    if any(name in layout for name in
           ("ordinal_local_variables", "ordinal_public_nominal_actual", "ordinal_public_names")):
        # Pair the return sites with the short private Parse tail. The
        # final callable page also carries the visible nominal gate when used.
        dispatch_wire, site_wire, private_wire, callable_wire = (
            list(encode_region(*region, limit=PAGE_BYTES-4)) for region in regions)
        if len(dispatch_wire) != 1 or len(site_wire) != 1:
            raise ValueError("Standalone ordinal dispatch needs one block per region")
        double = site_wire[0] + private_wire.pop()
        gateway = bytes(2)
        if "ordinal_public_nominal_result" in layout or "ordinal_loop_shared_scope" in layout:
            from ordinal_callable_readyos_parse_stock import public_gateway_block

            gateway = public_gateway_block(stage, layout)
        pages = [checked_header(dispatch_wire[0] + bytes(2), PAGE_BYTES, 0),
                 checked_header(double, PAGE_BYTES, 0)]
        pages.extend(checked_header(wire + bytes(2), PAGE_BYTES, 0)
                     for wire in private_wire + callable_wire[:-1])
        pages.append(checked_header(callable_wire[-1] + gateway, PAGE_BYTES, 0))
    else:
        pages = [checked_header(wire, PAGE_BYTES, 0)
                 for region in regions for wire in encode_region(*region)]
    if any(rolling_sum(page) != (0, 0) for page in pages):
        raise ValueError("Standalone ordinal Parse packet has an invalid seal")
    if len(pages) != PARSE_PAGES:
        raise ValueError(f"Callable Parse uses {len(pages)} pages with {PARSE_PAGES} reserved")
    stock = b"".join(pages)
    (stage / "ordinal-parse-stock.bin").write_bytes(stock)
    (stage / "ordinal-parse-dispatch.bin").write_bytes(dispatch[1])
    (stage / "ordinal-parse-worker.bin").write_bytes(local[1])
    (stage / "ordinal-parse-worker.sym").write_text(
        "".join(f"{name} = ${address:x}\n" for name, address in labels.items()))
    print(f"Standalone callable Parse uses {len(callables[1])} decoded callable bytes and "
          f"{len(pages)} checked pages at ${start:04x}.", flush=True)
    return stock

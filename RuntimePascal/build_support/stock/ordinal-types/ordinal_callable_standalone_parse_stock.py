"""Pack the direct-local callable Parse stage in standalone compiler backing."""

from struct import pack

from ordinal_callable_compact_stage import assemble_callable_scope, configure
from ordinal_parse_stock import COMPACT_PACKET_PAGES, replace_once
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


PARSE_PAGE = 0x14
PARSE_PAGES = 12
PAGE_BYTES = 256


def configure_stock(stage):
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
    configure(source, False, with_ord=True)


def encode_region(address, region):
    offset = 0
    while offset < len(region):
        end = min(len(region), offset + 320)
        wire = pack("<H", address + offset) + pack_block(region[offset:end])
        while len(wire) > PAGE_BYTES - 2:
            end -= 1
            wire = wire[:2] + pack_block(region[offset:end])
        page = checked_header(wire, PAGE_BYTES, 0)
        if rolling_sum(page) != (0, 0) or unpack_stream_block(page, 2) != (region[offset:end], len(wire)):
            raise ValueError("Callable Parse page did not round trip")
        yield page
        offset = end


def build_parse_stock(stage, layout, acme):
    if layout["hosted"] or layout["ordinal_parse_stock_pages"] != PARSE_PAGES:
        raise ValueError("Callable Parse needs the standalone compact stock reservation")
    start = layout["ordinal_callable_parse_reu_page"] * PAGE_BYTES
    end = start + PARSE_PAGES * PAGE_BYTES
    saved_end = layout["saved_result_parse_reu"] + layout["saved_result_boot_bytes"]
    if not saved_end <= start < end <= layout["indexed_boot_stock_reu"]:
        raise ValueError("Callable Parse crosses standalone saved-result or indexed backing")
    regions, labels = assemble_callable_scope(stage, layout, acme)
    dispatch, sites, local, callables = regions
    loop_end = layout["ordinal_loop_ram"] + (stage / "ordinal-loop-worker.bin").stat().st_size
    if sites[0] < loop_end:
        raise ValueError("Callable return sites overlap the counted-loop worker")
    pages = [page for address, data in regions for page in encode_region(address, data)]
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

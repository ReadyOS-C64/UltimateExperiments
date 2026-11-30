"""Stage the checked ReadyOS callable refill at the native qualifier handback."""

from pathlib import Path
from struct import pack

from ordinal_parse_stock import LOAN_END, edit
from pack_boot import checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
CALLABLE_LIMIT = 0xDF00


def configure_refill(stage):
    edit(stage / "src" / "main.asm", "    qualified_stock_pages = 9\n",
         "    qualified_stock_pages = 10\n    ordinal_readyos_callable_refill = 1\n")


def refill_pages(stock):
    packet = stock[-768:]
    if len(packet) != 768 or rolling_sum(packet) != (0, 0):
        raise ValueError("Callable refill could not find the checked final Parse packet")
    start = LOAN_END
    offset = 0
    pages = []
    for _ in range(3):
        address = int.from_bytes(packet[offset:offset + 2], "little")
        if address != start or start >= CALLABLE_LIMIT:
            raise ValueError("The final Parse packet does not contain the complete callable worker")
        data, offset = unpack_stream_block(packet, offset + 2)
        data = data[:CALLABLE_LIMIT - address]
        start += len(data)
        wire = pack("<H", address) + pack_block(bytes(data))
        page = checked_header(wire, 256, 0)
        if unpack_stream_block(page, 2) != (data, len(wire)) or rolling_sum(page) != (0, 0):
            raise ValueError("Callable refill changed during checked packing")
        pages.append(page)
    if start != CALLABLE_LIMIT:
        raise ValueError("Callable refill does not cover the complete qualifier image")
    return pages


def prepare_refill(stage, products):
    pages = refill_pages((stage / "ordinal-parse-stock.bin").read_bytes())
    source = stage / "src"
    qualifier = source / "qualifiedimage.asm"
    hook = '!source "src/ordinal-readyos-qualifier-refill.asm"\n'
    if hook not in qualifier.read_text():
        edit(qualifier, "* = qualified_tool_ram\n    jmp import_qualified_record\n",
             "* = qualified_tool_ram\n    jmp enter_readyos_qualifier\n"
             '!source "src/ordinal-readyos-qualifier-reload.asm"\n')
        edit(qualifier, "    txa\n    pha\n    lda #$91\n    jsr transfer_qualified_candidate\n",
             """    txa
    pha
    jsr refill_readyos_callable_parse
    bcc .restore_candidate
    ; Return through the native lower-window swap. Its final RTS
    ; enters the native Parse abort if the callable image is missing.
    tsx
    lda #err_reu
    sta $0102,x
    lda $0103,x
    ora #1
    sta $0103,x
    lda #<(abort-1)
    sta $0106,x
    lda #>(abort-1)
    sta $0107,x
.restore_candidate:
    lda #$91
    jsr transfer_qualified_candidate
""")
        marker = '!if * > record_schema_work { !error "qualified record code overlaps scratch" }'
        edit(qualifier, marker, hook + marker)
    reload = "ordinal-readyos-qualifier-reload.asm"
    (source / reload).write_bytes((HERE / reload).read_bytes())
    helper = (HERE / "ordinal-readyos-qualifier-refill.asm").read_text()
    (source / "ordinal-readyos-qualifier-refill.asm").write_text(
        f"ordinal_callable_refill_pages = {len(pages)}\n"
        + helper
        + "ordinal_callable_refill_seal_lo: !byte " + ",".join(str(page[-2]) for page in pages) + "\n"
        + "ordinal_callable_refill_seal_hi: !byte " + ",".join(str(page[-1]) for page in pages) + "\n"
    )
    (products / "probe.ordinal-callable-refill").write_bytes(b"".join(pages))

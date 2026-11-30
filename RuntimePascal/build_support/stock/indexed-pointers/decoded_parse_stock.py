"""Build the signed ReadyOS decoded Parse cache and checked tail."""

from subprocess import run


def build_decoded_parse_stock(stage, output, tool, boot, layout, pieces, stock):
    stage_ram = layout["decoded_parse_stage"]
    backing = layout["indexed_parse_cache_reu"]
    tail_reu = layout["decoded_parse_tail_reu"]
    if stage_ram & 255 or tail_reu != backing + len(stock) or tail_reu + 256 > 0x10000:
        raise ValueError("Decoded Parse stock needs aligned staging and contiguous REU pages")
    if any(target < stage_ram + 256 and stage_ram < target + len(contents)
           for target, contents in pieces):
        raise ValueError("Decoded Parse tail staging overlaps a compiler destination")
    first_size = len(stock) - 2
    decoded = b"".join(contents for _, contents in pieces)
    tail = decoded[first_size:]
    if not 0 < len(tail) <= layout["decoded_parse_warm"] - stage_ram:
        raise ValueError("Decoded Parse data does not fit the checked tail's data area")
    head = boot["checked_header"](decoded[:first_size], len(stock), 0)
    destinations = []
    offset = 0
    for target, contents in pieces:
        length = len(contents)
        before_seal = max(0, min(first_size - offset, length))
        if before_seal:
            destinations.append((target, backing + offset, before_seal))
        if before_seal != length:
            destinations.append((target + before_seal, backing + offset + before_seal + 2, length - before_seal))
        offset += length
    lines = ["decoded_parse_descriptors:"]
    lines.extend(f"    !word ${cpu:04x},${reu:04x}, {length}" for cpu, reu, length in destinations)
    lines.append(f"    !word decoded_parse_head_seal, ${backing + first_size:04x}, 2")
    lines.append("decoded_parse_descriptors_end:")
    lines.append("decoded_parse_head_seal:")
    lines.append(f"    !byte ${head[-2]:02x},${head[-1]:02x}")
    (stage / "decoded-parse-descriptors.asm").write_text("\n".join(lines) + "\n")

    driver = stage / "indexed-parse-driver.asm"
    driver_symbols = driver.with_suffix(".sym")

    def assemble_driver(tail_seal):
        driver.write_text(f'''!source "record-stock.sym"
indexed_parse_seed_sum = ${stock[-2]:02x}
indexed_parse_seed_rolling = ${stock[-1]:02x}
decoded_parse_tail_sum = ${tail_seal[0]:02x}
decoded_parse_tail_rolling = ${tail_seal[1]:02x}
!source "readyos_decoded_parse_driver.asm"
''')
        run([*tool, "-f", "plain", "-o", driver.with_suffix(".bin"),
             "-l", driver_symbols, driver.name], cwd=stage, check=True)

    assemble_driver(b"\0\0")
    helper = stage / "decoded-parse-tail.asm"
    helper.write_text(f'''!source "indexed-parse-driver.sym"
decoded_parse_head_sum = ${head[-2]:02x}
decoded_parse_head_rolling = ${head[-1]:02x}
!source "readyos_decoded_parse_tail.asm"
''')
    run([*tool, "-f", "plain", "-o", helper.with_suffix(".bin"), helper.name], cwd=stage, check=True)
    worker = helper.with_suffix(".bin").read_bytes()
    sealed_tail = boot["checked_header"](tail.ljust(layout["decoded_parse_warm"] - stage_ram, b"\0")
                                         + worker, 256, 0)
    assemble_driver(sealed_tail[-2:])
    cache = stage / "indexed-parse-cache-driver.asm"
    cache.write_text('''!source "indexed-parse-driver.sym"
!source "readyos_decoded_parse_cache_driver.asm"
''')
    run([*tool, "-f", "plain", "-o", cache.with_suffix(".bin"), cache.name], cwd=stage, check=True)
    transfer = stage / "decoded-parse-transfer.asm"
    transfer.write_text('''!source "app.sym"
!source "readyos_decoded_parse_transfer.asm"
''')
    run([*tool, "-f", "plain", "-o", transfer.with_suffix(".bin"), transfer.name], cwd=stage, check=True)
    (output / "probe.index-parse-file").write_bytes(stock + sealed_tail)
    (output / "probe.index-parse-decoded").write_bytes(head + sealed_tail)
    print(f"Decoded Parse stock uses {len(decoded)} data bytes and {len(worker)} checked worker bytes.")

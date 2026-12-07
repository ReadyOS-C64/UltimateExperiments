"""Lay out the signed system-code packets for boot-time REU admission."""

from argparse import ArgumentParser
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from pack_boot import rolling_sum


PAGE_SIZE = 256
HEADER_SIZE = 16
ENTRY_SIZE = 10
MAGIC = b"RPSC"
VERSION = 1
MACRO_PACKET_NAMES = ("RPUML1", "RPUML2")
MACRO_PACKET_PAGES = 4
MACRO_FILE_SIZE = (MACRO_PACKET_PAGES - 1) * PAGE_SIZE
MACRO_PACKETS = tuple((name, MACRO_PACKET_PAGES) for name in MACRO_PACKET_NAMES)
DECODED_PHASES = (("RPPRAW", "seed_parser", "seed_emitter", "parser_size", 16),
                  ("RPERAW", "seed_emitter", "seed_disk", "emitter_size", 17))
DECODED_PACKETS = tuple((name, pages) for name, _, _, _, pages in DECODED_PHASES)
MACRO_CONTROL_PACKET = ("RPAMCT", 8)
ENCODER_PACKET = ("RPAENC", 7)
OPCODE_PACKET = ("RPAOPS", 5)
RECORD_WORKSPACE_PACKETS = (("RPRGAT", 2), ("RPRWKS", 14), ("RPRARY", 1))
# Keep the two hosts independent. Some same-purpose packets encode
# different CPU destinations and must never be admitted to the other host.
# RPSLINK and RPTOOLS already have cold-only readers that place their
# contents directly in REU. Neither needs a second serialized copy here.
PROFILES = {
    "standalone": (0, "rpstks", (
        ("RPRSTJ", 92), ("RPCATS", 6), ("RPSCAN", 5),
        ("RPAVS", 17), ("RPINDS", 5), ("RPARRS", 4), ("RPAGGS", 4), ("RPAGLS", 3),
    ) + MACRO_PACKETS + (MACRO_CONTROL_PACKET, ENCODER_PACKET, OPCODE_PACKET)),
    "readyos": (1, "rpstkh", (
        ("RPCMPZ", 27), ("RPNEST2", 16), ("RPSCOMP", 12),
        ("RPSCOMN", 17), ("RPTYPE", 10), ("RPNABI", 1), ("RPCATH", 6),
        ("RPMACR", 8), ("RPPARH", 5), ("RPVALH", 50), ("RPVALEH", 8),
        ("RPCLH", 3), ("RPSCNR", 5), ("RPSIGN", 4), ("RPAVH", 17),
        ("RPINDH", 5), ("RPARRH", 4), ("RPAGGH", 4), ("RPAGLH", 3), ("RPSAGH", 9),
    ) + MACRO_PACKETS + DECODED_PACKETS),
    "readyos_assembly": (2, "rpasmh", (MACRO_CONTROL_PACKET,) + RECORD_WORKSPACE_PACKETS + (ENCODER_PACKET,)),
}
# Keep the phase workers in a separately owned stock bank. ReadyOS's
# primary directory and its 256-page archive are both full.
ORDINAL_PRODUCTS = {
    "RPOLNK": ("link", 5),
    "RPOQLF": ("qualify", 4),
    "RPOCOR": ("coordinator", 10),
    "RPOPUB": ("publish", 6),
    "RPORPT": ("report", 2),
    "RPOSCP": ("scope", 1),
}
ORDINAL_PACKETS = tuple((name, pages) for name, (_, pages) in ORDINAL_PRODUCTS.items() if name != "RPOSCP")
ORDINAL_PROFILES = {
    "standalone_ordinal": (3, "rpords", ORDINAL_PACKETS),
    "readyos_ordinal": (4, "rpordh", ORDINAL_PACKETS + (("RPOSCP", 1),)),
}
NAMED_ORDINAL_PRODUCTS = {
    "RPOQLN": ("named", 0x2B, 5),
    "RPOPAR": ("parse-extension", 0x50, 10),
}
ORDINAL_GATEWAY_PACKET = ("RPORDG", 0x3A, 1)
ARRAY_DOMAIN_PACKET = ("RPOARR", 0x5A, 10)
ORDINAL_STEP_PACKET = ("RPOSTP", 0x64, 10)
ORDINAL_VAR_PACKET = ("RPOVAR", 0x6E, 10)
RECORD_SELECTOR_PACKET = ("RPRSEL", 0x3B, 1)
RECORD_SELECTOR_SCRATCH_PAGES = (0x3C, 0x3D)
ORDINAL_SYNTAX_PACKET = "RPOSYN"
ORDINAL_SYNTAX_PAGES = 3
ARCHIVES = PROFILES | ORDINAL_PROFILES
# The supplemental directory starts at $11, above the live Parse helpers.
# The named-string and Edit caches start at $32 and $33 in this bank.
ARCHIVE_START = {"readyos_assembly": 0x11}
MIRROR_BANK_OFFSET = 10
RECORD_INSTALLER_PAGES = 2
NESTED_MIRROR_PAGE = 0x40


def assemble_loader(source, output, *, record_stock=None, nested_stock=None,
                    ordinal_archives=False, named_ordinals=False, ordinal_gateway=False,
                    ordinal_syntax=False, record_selectors=False, ordinal_arrays=False, ordinal_steps=False, ordinal_var=False):
    use_auxiliary = ordinal_archives or ordinal_syntax or record_selectors
    syntax_bridge = ordinal_syntax and not named_ordinals
    definitions = [f"-Dordinal_archives={int(use_auxiliary)}", f"-Dordinal_syntax={int(syntax_bridge)}"]
    profiles = ARCHIVES if use_auxiliary else PROFILES
    for profile in profiles:
        layout = tuple(packet_layout(profile, named_ordinals=named_ordinals, ordinal_gateway=ordinal_gateway,
                                     public_ordinals=ordinal_archives, ordinal_syntax=ordinal_syntax,
                                     record_selectors=record_selectors, ordinal_arrays=ordinal_arrays,
                                     ordinal_steps=ordinal_steps, ordinal_var=ordinal_var))
        end = max(page + pages for _, page, pages in layout)
        definitions.extend((f"-D{profile}_archive_pages={end}",
                            f"-D{profile}_archive_packets={len(layout)}",
                            f"-D{profile}_archive_start={ARCHIVE_START.get(profile, 0)}"))
        if syntax_bridge and profile in ORDINAL_PROFILES:
            syntax_page = next(page for name, page, _ in layout if name == ORDINAL_SYNTAX_PACKET)
            definitions.append(f"-D{profile}_syntax_page={syntax_page}")
    _, record_page, record_pages = next(row for row in packet_layout("readyos") if row[0] == "RPVALH")
    total = rolling = 0
    if record_stock is not None:
        if len(record_stock) != record_pages * PAGE_SIZE:
            raise ValueError("ReadyOS Record stock has the wrong extent")
        total, rolling = rolling_sum(record_stock[RECORD_INSTALLER_PAGES * PAGE_SIZE:])
    _, nested_page, nested_pages = next(row for row in packet_layout("readyos") if row[0] == "RPNEST2")
    nested_sum = nested_rolling = 0
    if nested_stock is not None:
        if len(nested_stock) != nested_pages * PAGE_SIZE:
            raise ValueError("ReadyOS nested Record stock has the wrong extent")
        nested_sum, nested_rolling = rolling_sum(nested_stock)
    workspace_pages = {name: (page + ARCHIVE_START["readyos_assembly"], pages)
                       for name, page, pages in packet_layout("readyos_assembly")}
    work_page, work_pages = workspace_pages["RPRWKS"]
    array_page, array_pages = workspace_pages["RPRARY"]
    if max(work_page, record_page + RECORD_INSTALLER_PAGES) < min(array_page + array_pages,
                                                               record_page + record_pages):
        raise ValueError("ReadyOS work and Record stock overlap in the mirror bank")
    if not array_page + array_pages <= NESTED_MIRROR_PAGE <= record_page - nested_pages:
        raise ValueError("Nested Record mirror overlaps ReadyOS compiler stock")
    definitions.extend((f"-Dmirror_bank_offset={MIRROR_BANK_OFFSET}",
                        f"-Drecord_nested_first_page={nested_page}",
                        f"-Drecord_nested_end_page={nested_page + nested_pages}",
                        f"-Drecord_nested_mirror_delta={NESTED_MIRROR_PAGE - nested_page}",
                        f"-Drecord_nested_sum={nested_sum}", f"-Drecord_nested_rolling={nested_rolling}",
                        f"-Drecord_first_page={record_page + RECORD_INSTALLER_PAGES}",
                        f"-Drecord_end_page={record_page + record_pages}",
                        f"-Drecord_payload_sum={total}", f"-Drecord_payload_rolling={rolling}",
                        f"-Drecord_work_page={work_page}", f"-Drecord_work_end={work_page + work_pages}",
                        f"-Drecord_array_page={array_page}", f"-Drecord_array_end={array_page + array_pages}"))
    subprocess.run([os.environ.get("ACME", "acme"), *definitions, "-f", "cbm", "--strict-segments",
                    "-o", output, source], check=True)
    return output.read_bytes()


def packet_layout(profile, *, named_ordinals=False, ordinal_gateway=False,
                  public_ordinals=True, ordinal_syntax=False, record_selectors=False, ordinal_arrays=False,
                  ordinal_steps=False, ordinal_var=False):
    page = 1
    auxiliary = profile in ORDINAL_PROFILES
    entries = () if auxiliary and not public_ordinals else ARCHIVES[profile][2]
    for name, pages in entries:
        yield name, page, pages
        page += pages
    if auxiliary:
        if ordinal_syntax:
            yield ORDINAL_SYNTAX_PACKET, page, ORDINAL_SYNTAX_PAGES
            page += ORDINAL_SYNTAX_PAGES
        extra = [(name, start, pages) for name, (_, start, pages) in NAMED_ORDINAL_PRODUCTS.items()
                 if named_ordinals]
        if ordinal_gateway and profile == "readyos_ordinal":
            extra.append(ORDINAL_GATEWAY_PACKET)
        if ordinal_arrays:
            extra.append(ARRAY_DOMAIN_PACKET)
        if ordinal_steps:
            extra.append(ORDINAL_STEP_PACKET)
        if ordinal_var:
            extra.append(ORDINAL_VAR_PACKET)
        if record_selectors:
            if not public_ordinals:
                extra.append(("RPORPT", 0x1A, ORDINAL_PRODUCTS["RPORPT"][1]))
            extra.append(RECORD_SELECTOR_PACKET)
            if (page > min(RECORD_SELECTOR_SCRATCH_PAGES)
                    or any(start <= scratch < start + pages for _, start, pages in extra
                           for scratch in RECORD_SELECTOR_SCRATCH_PAGES)):
                raise ValueError("Auxiliary stock overlaps the Record selector checkout scratch")
        yield from sorted(extra, key=lambda packet: packet[1])


def write_layout(profile, output, *, ordinal_archives=False, named_ordinals=False, ordinal_gateway=False,
                 ordinal_syntax=False, record_selectors=False):
    lines = ["; Signed stock pages, generated by tools/stock_cache.py.", "stock_cache_enabled = 1"]
    for name, page, pages in packet_layout(profile):
        symbol = f"stock_{name.lower()}"
        lines.extend((f"{symbol}_page = ${page:02x}", f"{symbol}_pages = {pages}"))
    if profile == "readyos":
        lines.append(f"stock_mirror_bank_offset = {MIRROR_BANK_OFFSET}")
        lines.append(f"stock_nested_mirror_page = ${NESTED_MIRROR_PAGE:02x}")
        for name, page, pages in packet_layout("readyos_assembly"):
            symbol = f"stock_{name.lower()}"
            lines.extend((f"{symbol}_page = ${ARCHIVE_START['readyos_assembly'] + page:02x}",
                          f"{symbol}_pages = {pages}"))
    if ordinal_archives or ordinal_syntax or record_selectors:
        lines.append(f"ordinal_archive_profile = {ORDINAL_PROFILES[profile + '_ordinal'][0]}")
        if named_ordinals:
            lines.append("ordinal_public_parse_extension_enabled = 1")
        for name, page, pages in packet_layout(profile + "_ordinal", named_ordinals=named_ordinals,
                                               ordinal_gateway=ordinal_gateway, public_ordinals=ordinal_archives,
                                               ordinal_syntax=ordinal_syntax, record_selectors=record_selectors):
            symbol = f"stock_{name.lower()}"
            lines.extend((f"{symbol}_page = ${page:02x}", f"{symbol}_capacity = {pages}"))
    output.write_text("\n".join(lines) + "\n")


def write_decoded_phases(raw, symbols, output):
    """Copy the linked CPU images unchanged into page-aligned stock packets."""
    origin = int.from_bytes(raw[:2], "little") - 2
    for name, start_symbol, end_symbol, size_symbol, pages in DECODED_PHASES:
        start = symbols[start_symbol] - origin
        end = symbols[end_symbol] - origin
        capacity = pages * PAGE_SIZE
        if not 2 <= start < end <= len(raw) or end - start != symbols[size_symbol] or end - start > capacity:
            raise ValueError(f"{name} cannot hold the linked phase image")
        (output / f"probe.{name.lower()}").write_bytes(raw[start:end].ljust(capacity, b"\0"))


def build_archive(profile, packets, *, named_ordinals=False, ordinal_gateway=False,
                  public_ordinals=True, ordinal_syntax=False, record_selectors=False, ordinal_arrays=False,
                  ordinal_steps=False, ordinal_var=False):
    host = ARCHIVES[profile][0]
    layout = tuple(packet_layout(profile, named_ordinals=named_ordinals, ordinal_gateway=ordinal_gateway,
                                 public_ordinals=public_ordinals, ordinal_syntax=ordinal_syntax,
                                 record_selectors=record_selectors, ordinal_arrays=ordinal_arrays,
                                 ordinal_steps=ordinal_steps, ordinal_var=ordinal_var))
    if packets.keys() != {name for name, _, _ in layout}:
        raise ValueError(f"{profile} stock packet inventory does not match the signed profile")
    if HEADER_SIZE + len(layout) * ENTRY_SIZE > PAGE_SIZE:
        raise ValueError("The stock directory exceeds its REU page")

    directory = bytearray(PAGE_SIZE)
    payload = bytearray()
    for index, (name, start, pages) in enumerate(layout):
        packet = packets[name]
        if len(packet) != pages * PAGE_SIZE:
            raise ValueError(f"{name} must occupy exactly {pages} stock cache pages")
        if start + pages > PAGE_SIZE or ARCHIVE_START.get(profile, 0) + start + pages > PAGE_SIZE:
            raise ValueError(f"{profile} stock exceeds one REU bank")
        offset = HEADER_SIZE + index * ENTRY_SIZE
        directory[offset:offset+8] = name.encode("ascii").ljust(8, b"\0")
        directory[offset+8:offset+10] = bytes((start, pages))
        gap = (start - 1) * PAGE_SIZE - len(payload)
        if gap < 0:
            raise ValueError(f"{name} overlaps another {profile} stock packet")
        payload.extend(bytes(gap))
        payload.extend(packet)

    # A zero page count encodes a full, 256-page REU bank.
    page_count = (1 + len(payload) // PAGE_SIZE) & 255
    directory[:8] = MAGIC + bytes((VERSION, host, page_count, len(layout)))
    directory[MIRROR_BANK_OFFSET] = 255
    # The checksum fields are treated as zero during admission.
    image = directory + payload
    image[8:10] = bytes(rolling_sum(image))
    return bytes(image)


def macro_packet(name, source):
    name = name.upper()
    if not re.fullmatch(r"[A-Z0-9._-]{1,16}", name):
        raise ValueError(f"Invalid Assembly macro library filename {name!r}")
    text = source.read_bytes().replace(b"\r\n", b"\r").replace(b"\n", b"\r").replace(b"\t", b" ")
    if not 0 < len(text) <= MACRO_FILE_SIZE:
        raise ValueError(f"{name} must contain 1 to {MACRO_FILE_SIZE} normalized bytes")
    if any(byte != 13 and not 32 <= byte < 127 for byte in text):
        raise ValueError(f"{name} contains unsupported macro source characters")
    header = bytes((len(name),)) + len(text).to_bytes(2, "little") + name.encode("ascii")
    return header.ljust(PAGE_SIZE, b"\0") + text.ljust(MACRO_FILE_SIZE, b"\0")


def macro_inputs(specifications):
    files = {}
    for specification in specifications:
        name, separator, filename = specification.partition("=")
        if not separator or not filename:
            raise ValueError("Expected --macro-library NAME=FILE")
        key = name.upper()
        if key in files:
            raise ValueError(f"Duplicate Assembly macro library {key!r}")
        files[key] = Path(filename)
    if len(files) > len(MACRO_PACKET_NAMES):
        raise ValueError("At most two Assembly macro libraries can be staged")
    return files


def archive_disk(disk, output, profiles=PROFILES, *, macro_files=None, decoded_products,
                 named_ordinals=False, ordinal_gateway=False, public_ordinals=True, ordinal_syntax=False,
                 record_selectors=False, ordinal_arrays=False, ordinal_steps=False, ordinal_var=False):
    macro_data = tuple(macro_packet(name, path) for name, path in (macro_files or {}).items())
    if len(macro_data) > len(MACRO_PACKET_NAMES):
        raise ValueError("At most two Assembly macro libraries can be staged")
    empty = bytes(MACRO_PACKET_PAGES * PAGE_SIZE)
    user_packets = dict.fromkeys(MACRO_PACKET_NAMES, empty)
    user_packets.update(zip(MACRO_PACKET_NAMES, macro_data))
    with TemporaryDirectory(prefix="rp-stock-cache-") as temporary:
        folder = Path(temporary)
        for profile in profiles:
            _, name, _ = ARCHIVES[profile]
            packets = {}
            for entry, _, pages in packet_layout(profile, named_ordinals=named_ordinals,
                                                 ordinal_gateway=ordinal_gateway, public_ordinals=public_ordinals,
                                                 ordinal_syntax=ordinal_syntax, record_selectors=record_selectors,
                                                 ordinal_arrays=ordinal_arrays, ordinal_steps=ordinal_steps, ordinal_var=ordinal_var):
                if entry == ORDINAL_VAR_PACKET[0]:
                    host = profile.removesuffix("_ordinal")
                    worker = (decoded_products[host] / "probe.ordinal-var").read_bytes()
                    if len(worker) != pages * PAGE_SIZE or rolling_sum(worker) != (0, 0):
                        raise ValueError(f"{host} private ordinal reference stock has the wrong extent or seal")
                    packets[entry] = worker
                    continue
                if entry == ORDINAL_STEP_PACKET[0]:
                    host = profile.removesuffix("_ordinal")
                    worker = (decoded_products[host] / "probe.ordinal-step").read_bytes()
                    if len(worker) != pages * PAGE_SIZE or rolling_sum(worker) != (0, 0):
                        raise ValueError(f"{host} ordinal step stock has the wrong extent or seal")
                    packets[entry] = worker
                    continue
                if entry == ARRAY_DOMAIN_PACKET[0]:
                    host = profile.removesuffix("_ordinal")
                    worker = (decoded_products[host] / "probe.ordinal-array-domains").read_bytes()
                    if len(worker) != pages * PAGE_SIZE or rolling_sum(worker) != (0, 0):
                        raise ValueError(f"{host} ordinal array stock has the wrong extent or seal")
                    packets[entry] = worker
                    continue
                if entry == ORDINAL_GATEWAY_PACKET[0]:
                    owned_gateway = (decoded_products["readyos"] / "probe.index-owned").read_bytes()
                    if len(owned_gateway) < PAGE_SIZE or len(owned_gateway) % PAGE_SIZE:
                        raise ValueError("ReadyOS indexed gateway stock has the wrong extent")
                    gateway = owned_gateway[-PAGE_SIZE:]
                    if rolling_sum(gateway) != (0, 0):
                        raise ValueError("ReadyOS indexed gateway stock has an invalid seal")
                    packets[entry] = gateway
                    continue
                if entry in ORDINAL_PRODUCTS or entry in NAMED_ORDINAL_PRODUCTS:
                    host = profile.removesuffix("_ordinal")
                    kind = (ORDINAL_PRODUCTS[entry][0] if entry in ORDINAL_PRODUCTS
                            else NAMED_ORDINAL_PRODUCTS[entry][0])
                    product = decoded_products[host] / f"probe.ordinal-{kind}"
                    if not product.is_file():
                        raise ValueError(f"Missing {host} ordinal stock product {product.name}")
                    worker = product.read_bytes()
                    if not worker or len(worker) % PAGE_SIZE or len(worker) > pages * PAGE_SIZE:
                        raise ValueError(f"{entry} does not fit its {pages}-page checked stock extent")
                    packets[entry] = worker.ljust(pages * PAGE_SIZE, b"\0")
                    continue
                if entry == ORDINAL_SYNTAX_PACKET:
                    host = profile.removesuffix("_ordinal")
                    syntax = (decoded_products[host] / "probe.ordinal-syntax").read_bytes()
                    if len(syntax) != pages * PAGE_SIZE or rolling_sum(syntax[:2 * PAGE_SIZE]) != (0, 0):
                        raise ValueError(f"{host} ordinal syntax stock has the wrong extent or seal")
                    packets[entry] = syntax
                    continue
                if entry == RECORD_SELECTOR_PACKET[0]:
                    host = profile.removesuffix("_ordinal")
                    selector = (decoded_products[host] / "probe.record-selector").read_bytes()
                    if len(selector) != PAGE_SIZE or rolling_sum(selector) != (0, 0):
                        raise ValueError(f"{host} Record selector stock has the wrong extent or seal")
                    packets[entry] = selector
                    continue
                if entry in user_packets:
                    packets[entry] = user_packets[entry]
                    continue
                if (entry, pages) in DECODED_PACKETS:
                    packets[entry] = (decoded_products["readyos"] / f"probe.{entry.lower()}").read_bytes()
                    continue
                if (entry, pages) in (MACRO_CONTROL_PACKET, ENCODER_PACKET, OPCODE_PACKET):
                    host = "standalone" if profile == "standalone" else "readyos"
                    packets[entry] = (decoded_products[host] / f"probe.{entry.lower()}").read_bytes()
                    continue
                if (entry, pages) in RECORD_WORKSPACE_PACKETS:
                    packets[entry] = (decoded_products["readyos"] / f"probe.{entry.lower()}").read_bytes()
                    continue
                path = folder / entry
                subprocess.run([os.environ.get("C1541", "c1541"), disk,
                                "-read", entry.lower() + ",s", path],
                               check=True, stdout=subprocess.DEVNULL)
                packets[entry] = path.read_bytes()
            path = output / name
            path.write_bytes(build_archive(profile, packets, named_ordinals=named_ordinals,
                                           ordinal_gateway=ordinal_gateway, public_ordinals=public_ordinals,
                                           ordinal_syntax=ordinal_syntax, record_selectors=record_selectors,
                                           ordinal_arrays=ordinal_arrays, ordinal_steps=ordinal_steps, ordinal_var=ordinal_var))
            yield path


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("disk", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--macro-library", action="append", default=[], metavar="NAME=FILE")
    parser.add_argument("--standalone-products", type=Path, required=True)
    parser.add_argument("--readyos-products", type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(parents=True, exist_ok=True)
    try:
        macros = macro_inputs(options.macro_library)
    except ValueError as error:
        parser.error(str(error))
    products = {"standalone": options.standalone_products, "readyos": options.readyos_products}
    for path in archive_disk(options.disk, options.output, macro_files=macros, decoded_products=products):
        print(f"{path.name}: {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()

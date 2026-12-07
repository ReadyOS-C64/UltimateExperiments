"""Prepare checked ordinal Link and qualifier stock for the signed host maps."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from re import findall
from struct import pack
from subprocess import run

from pack_boot import checked_header
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
ARENA = 0xDA00
WORK_START = 0xD980
RECORD_NAMES = {
    "standalone": {"link": "rpolks", "qualify": "rpoqs"},
    "readyos": {"link": "rpolkh", "qualify": "rpoqh"},
}
PHASE_ENTRIES = {
    "link": (
        ("ordinal_link_open_entry", "open_signed_ordinal_trailer"),
        ("ordinal_link_admit_entry", "validate_signed_ordinal_trailer"),
        ("ordinal_link_find_entry", "find_ordinal_annex_lane"),
        ("ordinal_link_compare_entry", "compare_ordinal_annex_lanes"),
    ),
    "qualify": (
        ("ordinal_qualify_lane_entry", "materialize_ordinal_annex_lane"),
        ("ordinal_qualify_descriptor_entry", "materialize_ordinal_descriptor"),
    ),
}
PHASE_SOURCES = {
    "link": ("ordinal-annex.asm", "ordinal-signed-trailer.asm"),
    "qualify": ("ordinal-annex.asm", "ordinal-annex-materialize.asm"),
}


def symbols(path):
    return {name: int(value, 16)
            for name, value in findall(r"\b(\w+)\s*=\s*\$(\w+)", path.read_text())}


def bindings(values):
    return "".join(f"{name} = ${value:x}\n" for name, value in values.items())


def descriptor_validation_slice(target):
    data = (HERE / "ordinal-descriptor.asm").read_text()
    first = data[:data.index("; A is source length and X is capacity")]
    compare_start = data.index("compare_validated_ordinal_descriptors:\n")
    end = data.index("; A/X is the unsigned scalar value.", compare_start)
    target.write_text(first + "!zone compare_validated_ordinal_descriptors\n" + data[compare_start:end])


def build_ordinal_link_stock(host_symbols, products, acme="acme"):
    layout = symbols(host_symbols)
    start = layout["ordinal_loop_limit"]
    if start != 0xD300 or layout["app_high_end"] > start:
        raise ValueError("The signed Link bank crosses existing CPU code")
    names = ("ptr", "aux", "magic", "object_code_page", "m_exports", "m_imports",
             "meta", "exports", "typed_candidate_descriptor")
    version = layout["object_record_aggregate"] + 2
    definitions = bindings({name: layout[name] for name in names} | {
        "ordinal_source": layout["ptr"],
        "ordinal_target": layout["aux"],
        "object_ordinal_types": version,
        "ordinal_buffer": ARENA,
        # Keep the temporary lane map with the banked Link checkout so
        # native descriptor and adjacent parser pages are undisturbed.
        "ordinal_annex_lanes": WORK_START - 0x80,
        "ordinal_wire_work": WORK_START,
        "ordinal_scratch": WORK_START + 0x12,
        "ordinal_materialize_work": WORK_START + 0x1A,
        "ordinal_annex_work": WORK_START + 0x28,
        "ordinal_descriptor_count": layout.get("ordinal_parse_work", 0xDB96),
    })
    stock_work = products / "ordinal-link"
    stock_work.mkdir(parents=True, exist_ok=True)
    common = stock_work / "ordinal-link-descriptor.asm"
    descriptor_validation_slice(common)
    exported = {}
    variants = ("link", "qualify")
    if layout.get("ordinal_public_named_types"):
        variants += ("named",)
    for variant in variants:
        phase = "qualify" if variant == "named" else variant
        sources = PHASE_SOURCES[phase]
        stem = f"ordinal-{variant}-worker"
        source = stock_work / f"{stem}.asm"
        image = source.with_suffix(".bin")
        labels = source.with_suffix(".sym")
        vectors = PHASE_ENTRIES[phase]
        phase_definitions = definitions
        if phase == "qualify":
            phase_definitions += "ordinal_annex_trusted_only = 1\n"
            if "ordinal_import_row" in layout:
                phase_definitions += bindings({name: layout[name]
                                               for name in ("ordinal_import_row", "typed_body_marker")})
                sources += ("ordinal-public-import.asm",)
                vectors += (("ordinal_qualify_export_entry", "materialize_ordinal_export_row"),)
                if variant == "named":
                    phase_definitions += bindings(
                        {"ordinal_public_named_types": 1, "import_name": layout["import_name"]})
        entries = "".join(f"{name}:\n    jmp {worker}\n" for name, worker in vectors)
        includes = "".join(f'!source "{HERE / name}"\n' for name in sources)
        limit = "ordinal_annex_lanes" if phase == "link" else "ordinal_wire_work"
        source.write_text(phase_definitions + f"""* = ${start:04x}
{entries}
!source "{common}"
{includes}
!if * > {limit} {{ !error "Ordinal worker reaches its banked scratch" }}
!if ordinal_annex_work_end > ordinal_buffer {{ !error "Ordinal scratch reaches the Parse arena" }}
""")
        run([acme, "--strict-segments", "-f", "plain", "-l", labels, "-o", image, source],
            cwd=stock_work, check=True)
        raw = image.read_bytes()
        wire = pack("<H", start) + pack_block(raw)
        if unpack_stream_block(wire, 2) != (raw, len(wire)):
            raise ValueError("Ordinal stock changes during checked encoding")
        pages = (len(wire) + 257) // 256
        maximum = (layout["link_validator_end"] - layout["link_validator_ram"]) // 256
        if not 0 < pages <= maximum:
            raise ValueError("Ordinal stock exceeds the Link packet loan")
        packet = checked_header(wire, pages * 256, 0)
        product = products / f"probe.ordinal-{variant}"
        product.write_bytes(packet)
        layout_worker = symbols(labels)
        exported.update({name: layout_worker[name] for name, _ in vectors})
        exported.update({
            f"ordinal_{variant}_stock_pages": pages,
            f"ordinal_{variant}_stock_seal": int.from_bytes(packet[-2:], "little"),
        })
        print(f"Ordinal {variant} stock ${start:04x}–${start + len(raw) - 1:04x} "
              f"uses {len(wire) + 2} checked bytes in {pages} pages.")
    (products / "probe.ordinal-entries").write_text(bindings(exported))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("host_symbols", type=Path, help="final probe.sym or retained app.sym")
    parser.add_argument("products", type=Path)
    args = parser.parse_args()
    build_ordinal_link_stock(args.host_symbols.resolve(), args.products.resolve(), environ.get("ACME", "acme"))


if __name__ == "__main__":
    main()

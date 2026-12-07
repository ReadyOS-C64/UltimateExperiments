"""Build and seal the public ordinal export and trailer worker."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from struct import pack

from ordinal_callable_signed_emit import SOURCE_SHADOW, assemble, definitions, read_symbols, replace
from ordinal_signed_link_stock import descriptor_validation_slice
from pack_boot import check_in_place, checked_header, rolling_sum
from phase_codec import pack_block, unpack_stream_block


HERE = Path(__file__).resolve().parent
PUBLISH_RAM = 0xD000
MAX_PAGES = 6
WORK = {
    "ordinal_scratch": 0xD800,
    "ordinal_wire_work": 0xD808,
    "ordinal_signed_publish_work": 0xD81C,
    "ordinal_annex_work": 0xD830,
    "ordinal_publish_work": 0xD890,
    "ordinal_annex_lanes": 0xD900,
    "ordinal_publish_lane_refs": 0xD980,
    "ordinal_buffer": 0xDA00,
    "ordinal_descriptor_count": 0xDB96,
    "ordinal_callable_rows": 0xDBC1,
}


def configure_ordinal_public_emit(source):
    """Route the native Pascal finalizer through the visible scoped bridge."""
    replace(source / "emitter.asm", "    jsr finalize_candidate\n",
            "    jsr ordinal_finalize_scoped\n")


def build_ordinal_publish_stock(host_symbols, products, acme="acme"):
    layout = read_symbols(host_symbols)
    names = (
        "ptr", "aux", "object", "magic", "m_exports", "m_imports", "code_page",
        "put_byte", "array_image_length", "object_ordinal_types", "exports",
        "signature_type_mask", "signature_arity_mask", "typed_result_boolean",
        "header_low", "header_high", "body_argument_words", "typed_body_marker",
        "meta", "typed_argument_byte", "typed_argument_word",
    )
    bindings = {name: layout[name] for name in names} | WORK
    bindings.update(ordinal_source=layout["ptr"], ordinal_target=layout["aux"],
                    ordinal_annex_publish_only=1, ordinal_signed_publish_only=1,
                    ordinal_source_shadow=SOURCE_SHADOW)
    work = products.resolve() / "ordinal-publish"
    work.mkdir(parents=True, exist_ok=True)
    codec = work / "ordinal-publish-descriptor.asm"
    descriptor_validation_slice(codec)
    prepare, prepare_symbols = assemble(work, "ordinal-public-prepare", definitions(bindings) + f"""
ordinal_word_range = 3
ordinal_annex_import_bit = $40
ordinal_annex_lane_count = $80
* = ${PUBLISH_RAM:04x}
ordinal_publish_promote_entry:
    jmp promote_ordinal_exports
ordinal_publish_lanes_entry:
    jmp prepare_ordinal_public_lanes
!source "{HERE / 'ordinal-public-export.asm'}"
""", acme)
    includes = "".join(f'!source "{HERE / source}"\n' for source in (
        "ordinal-annex.asm", "ordinal-annex-publisher.asm", "ordinal-signed-trailer.asm",
        "ordinal-signed-publish.asm", "ordinal-public-emit-append.asm",
    ))
    writer, writer_symbols = assemble(work, "ordinal-public-emit", definitions(bindings) + f"""
* = ${PUBLISH_RAM:04x}
ordinal_publish_append_entry:
    jmp emit_public_ordinal_trailer
!source "{codec}"
{includes}
end_ordinal_public_emit:
!if * > ordinal_source_shadow {{ !error "Ordinal publisher crosses the saved editor source" }}
!if ordinal_wire_work_end > ordinal_signed_publish_work | ordinal_signed_publish_work_end > ordinal_annex_work {{
    !error "Ordinal publisher footer scratch overlaps its planner"
}}
!if ordinal_annex_work_end > ordinal_publish_work | ordinal_publish_work_end > ordinal_annex_lanes {{
    !error "Ordinal publisher planner overlaps the lane maps"
}}
""", acme)
    symbols = prepare_symbols | writer_symbols
    entries = {name: value for name, value in symbols.items()
               if name.startswith("ordinal_publish_") and name.endswith("_entry")}
    entries.update(ordinal_source_shadow=SOURCE_SHADOW,
                   ordinal_callable_rows=WORK["ordinal_callable_rows"],
                   ordinal_publish_lane_refs=WORK["ordinal_publish_lane_refs"])
    payload = bytearray()
    for name, image in (("prepare", prepare), ("append", writer)):
        wire = pack("<H", PUBLISH_RAM) + pack_block(image)
        capacity = (len(wire) + 257) & ~255
        padding = capacity - len(wire) - 2
        staging = SOURCE_SHADOW - capacity
        # Start the stream late enough for forward in-place expansion.
        packet = checked_header(bytes(padding) + wire, capacity, 0)
        if (rolling_sum(packet) != (0, 0)
                or unpack_stream_block(packet, padding + 2) != (image, padding + len(wire))
                or check_in_place(wire, staging + padding, PUBLISH_RAM) != image):
            raise ValueError(f"The public ordinal {name} worker changes during checked packing")
        prefix = f"ordinal_publish_{name}_stock"
        entries[prefix + "_offset"] = len(payload) // 256
        entries[prefix + "_pages"] = capacity // 256
        entries[prefix + "_stage"] = staging
        entries[prefix + "_wire"] = staging + padding
        entries[prefix + "_seal"] = int.from_bytes(packet[-2:], "little")
        payload.extend(packet)
        print(f"Public ordinal {name} worker uses {len(image)} decoded bytes and "
              f"{len(wire) + 2}/{capacity} checked bytes.", flush=True)
    if len(payload) > MAX_PAGES * 256:
        raise ValueError("The public ordinal publisher exceeds its stock reservation")
    (products / "probe.ordinal-publish").write_bytes(payload)
    (products / "probe.ordinal-publish-entries").write_text(definitions(entries))
    return bindings | symbols


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("host_symbols", type=Path)
    cli.add_argument("products", type=Path)
    cli.add_argument("--acme", default=environ.get("ACME", "acme"))
    options = cli.parse_args()
    build_ordinal_publish_stock(options.host_symbols, options.products, options.acme)

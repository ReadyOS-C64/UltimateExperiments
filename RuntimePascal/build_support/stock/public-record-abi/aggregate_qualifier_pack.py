"""Pack and verify the two destinations of the native Record qualifier."""

from phase_codec import pack_block, unpack_stream_block


def pack_qualifier_wire(raw, layout, stage, target):
    split = int.from_bytes(raw[:2], "little")
    if not 0 < split < len(raw)-2:
        raise ValueError("Invalid packed Record qualifier split")
    main, banked = raw[2:2+split], raw[2+split:]
    bank = layout["aggregate_qualifier_materializer_ram"]
    limit = layout["aggregate_qualifier_materializer_limit"]
    if bank + len(banked) > limit:
        raise ValueError("Decoded Record materializer crosses its shadow")
    prefix = bank.to_bytes(2, "little") + pack_block(banked)
    suffix = target.to_bytes(2, "little") + pack_block(main)
    if unpack_stream_block(prefix, 2) != (banked, len(prefix)):
        raise ValueError("Banked Record materializer changes during packing")
    parsed, length = unpack_stream_block(suffix, 2, input_address=stage+len(prefix), output_address=target)
    if parsed != main or length != len(suffix):
        raise ValueError("Record qualifier changes during in-place decoding")
    return prefix + suffix

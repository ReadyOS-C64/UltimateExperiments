"""Check mixed Record field schemas with the native 6510 codec."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory

from schema_probe import OTHER, ROOT, SOURCE, build_probe, name_bytes


EXTENDED = 0x80
STRING = 0x20
BYTES = 0x21
WORDS = 0x22


def record(name, fields, *, extended=False, owner="module"):
    entry = name_bytes(owner) + name_bytes(name)
    entry += bytes([len(fields) | (EXTENDED if extended else 0)])
    for field in fields:
        field_name, kind, *shape = field
        entry += name_bytes(field_name) + bytes([kind])
        if extended:
            span, lower = shape if shape else (0, 0)
            entry += pack("<BH", span, lower)
    return entry


def verify(machine):
    def check(entries, width, slots=None):
        data = bytes([len(entries)]) + b"".join(entries)
        result, cycles = machine.validate(data)
        assert result == width, (result, width, data.hex(), {
            key: machine.read(machine.symbols[key], count).hex()
            for key, count in (("rs_cursor", 2), ("rs_entry", 1), ("rs_field", 1),
                               ("rs_width", 1), ("rs_fields", 3), ("rs_walk_next", 3),
                               ("rs_aggregate_span", 3))
        })
        if slots is not None:
            assert machine.api["regs"](machine.machine).y == slots - 1
        return data, cycles

    base = record("base", [("tag", 0), ("count", 1)])
    plain, _ = check([base], 3, 2)
    aggregate = [
        ("label", STRING, 7, 0),
        ("data", BYTES, 3, 0xFFFC),
        ("values", WORDS, 2, 0x107),
        ("child", 2),
        ("tail", 0),
    ]
    child = record("child", aggregate, extended=True)
    parent = record("parent", [("next", 3), ("id", 1)])
    mixed, cycles = check([base, child, parent], 24, 13)
    for split in (0x41F9, 0x42FF):
        assert machine.validate(mixed, address=split)[0] == 24
    for shortened in range(len(mixed)):
        assert machine.validate(mixed, length=shortened)[0] is None, shortened
    assert machine.validate(mixed + b"\0")[0] is None
    assert machine.compare(mixed, mixed)[0]

    for kind, maximum in ((STRING, 31), (BYTES, 31), (WORDS, 15)):
        for amount in range(256):
            field = ("value", kind, amount, 0)
            data = bytes([1]) + record("single", [field], extended=True)
            width = None
            if amount <= maximum and (kind != STRING or amount):
                width = (amount + 1) * (2 if kind == WORDS else 1)
            actual, _ = machine.validate(data)
            assert actual == width, (kind, amount, actual, width)
            if width is not None:
                assert machine.api["regs"](machine.machine).y == (width - 1) // 2
    for kind, span in ((BYTES, 0), (BYTES, 31), (WORDS, 15)):
        for lower in range(0xFFDC, 0x10000):
            item = record("edge", [("value", kind, span, lower)], extended=True)
            actual, _ = machine.validate(b"\1" + item)
            width = (span + 1) * (2 if kind == WORDS else 1)
            assert actual == (width if lower + span <= 0xFFFF else None)

    for changed in (
        [("label", STRING, 7, 1)],
        [("item", 0x23, 0, 0)],
        [("same", STRING, 3, 0), ("same", BYTES, 0, 1)],
        [("other", STRING, 3, 0), ("scalar", 0, 1, 0)],
        [("other", STRING, 3, 0), ("scalar", 1, 0, 1)],
        [("other", STRING, 3, 0), ("cycle", 2)],
        [("whole", WORDS, 15, 0), ("tail", 0)],
        [("scalar", 0)],
    ):
        bad = b"\1" + record("bad", changed, extended=True)
        assert machine.validate(bad)[0] is None, changed
    other = list(aggregate)
    other[1] = ("data", BYTES, 3, 0x0100)
    moved, _ = check([base, record("child", other, extended=True), parent], 24, 13)
    assert not machine.compare(mixed, moved)[0]
    assert machine.validate(plain)[0] == 3
    verify_annex(machine, mixed)
    verify_round_trip(machine, mixed, moved, plain)
    print("6502 validates mixed and legacy Record schemas, including nested postorder.")
    print("All 768 extents, endpoint wrap, odd packing, duplicates, and truncated fields checked.")
    print(f"Mixed three-type schema uses {len(mixed)} wire bytes and validates in {cycles:,} cycles.")


def verify_annex(machine, payload):
    annex = b"\x01\0" + name_bytes("parent") + pack("<HH", 12, len(payload)) + payload
    machine.load(SOURCE, annex)
    machine.load(OTHER, name_bytes("module"))
    machine.put("record_schema_other", pack("<H", OTHER))
    machine.put("record_annex_source", pack("<H", SOURCE))
    machine.put("record_annex_signed", b"\1")
    machine.put("record_annex_code_page", bytes([SOURCE >> 8]))
    value, failed, _ = machine.call("validate_record_annex", len(annex))
    assert not failed and value & 255 == 1
    assert machine.read(machine.symbols["signature_layout_leaf_counts"], 1) == b"\x0c"
    print("The signed annex records all 13 physical slots for the mixed root.")


def verify_round_trip(machine, mixed, moved, plain):
    def import_schema(data):
        machine.load(SOURCE, data)
        machine.put("record_schema_source", pack("<H", SOURCE))
        return machine.call("materialize_record_schema", len(data))

    def snapshot():
        sections = (
            ("record_import_declaration_floor", 1), ("record_import_field_floor", 1),
            ("record_schema_parse_types", 16), ("record_schema_parse_shapes", 64),
            ("record_schema_parse_names", 128), ("record_import_owners", 128),
            ("record_schema_parse_fields", 160), ("record_schema_parse_aggregate_shapes", 64),
        )
        return tuple(machine.read(machine.symbols[name], size) for name, size in sections)

    machine.put("record_import_declaration_floor", b"\x10")
    machine.put("record_import_field_floor", b"\xa0")
    machine.put("record_schema_parse_aggregate_shapes", b"\xa7" * 64)
    value, failed, _ = import_schema(mixed)
    assert not failed and value == 0x0D18
    shapes = machine.symbols["record_schema_parse_shapes"]
    assert machine.read(shapes + 13 * 4, 12) == bytes([70, 90, 23, 0, 90, 140, 21, 0, 140, 160, 2, 0])
    fields = machine.symbols["record_schema_parse_fields"]
    table = machine.symbols["record_schema_parse_aggregate_shapes"]
    for field, (offset, kind, amount, bound) in enumerate((
        (0, STRING, 7, 0), (8, BYTES, 3, 0xFFFC), (12, WORDS, 2, 0x107),
    ), 9):
        assert machine.read(fields + 10 * field + 8, 2) == bytes([offset, 0x40 | 4 * field])
        assert machine.read(table + 4 * field, 4) == pack("<BBH", kind, amount, bound)
    assert machine.read(table + 48, 4) == b"\xa7" * 4
    old = snapshot()
    value, failed, _ = import_schema(mixed)
    assert not failed and value == 0x0D18 and snapshot() == old
    value, failed, _ = import_schema(moved)
    assert failed and value & 255 == machine.symbols["record_materialize_conflict"]
    assert snapshot() == old

    # Forwarding preserves exact foreign ownership and ordinary rows.
    for slot, expected in ((13, mixed), (15, plain)):
        payload, _ = machine.encode({"owner": name_bytes("other")}, slot)
        assert payload == expected, (slot, payload, expected)
        short, _ = machine.encode({"owner": name_bytes("other")}, slot, len(expected) - 1)
        assert short is None
    print("6510 materialization and forwarding round-tripped legacy and aggregate schemas byte-for-byte.")
    print("A changed lower bound was rejected before changing either Parse table or its allocation floors.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-aggregate-record-schema-") as temporary:
        machine = build_probe(Path(temporary), args.peddle, value_kinds=True, aggregate_fields=True)
        try:
            verify(machine)
            symbols = machine.symbols
            code = symbols["record_schema_code_end"] - symbols["validate_record_schema"]
            encoder = symbols["record_schema_encode_end"] - symbols["record_schema_code_end"]
            materializer = symbols["record_materialize_end"] - symbols["record_lookup_end"]
            scratch = symbols["record_schema_work_end"] - symbols["record_schema_work"]
            print(f"Validator and equality use {code} bytes with {scratch} scratch bytes.")
            print(f"Encoder uses {encoder} bytes and the materializer uses {materializer} bytes.")
        finally:
            machine.close()


if __name__ == "__main__":
    main()

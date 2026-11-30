"""Exercise the native public-record schema codec with Peddle and VICE."""

from argparse import ArgumentParser
from ctypes import CDLL, Structure, c_int, c_size_t, c_uint8, c_uint16, c_uint32, c_uint64, c_void_p
from pathlib import Path
from random import Random
from re import findall, fullmatch
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory
from time import monotonic, sleep


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PARSE_KIND = 0x25
SOURCE = 0x40F1
OTHER = 0x48FD
CAPACITY = 511


class Registers(Structure):
    _fields_ = [
        ("pc", c_uint16), ("pc0", c_uint16), ("sp", c_uint8),
        ("a", c_uint8), ("x", c_uint8), ("y", c_uint8), ("p", c_uint8),
        ("cycles", c_uint64), ("instructions", c_uint64),
    ]


class Machine:
    def __init__(self, library, image, symbols):
        binding = CDLL(str(library))
        self.api = {}
        for name, result, args in (
            ("create", c_void_p, ()),
            ("destroy", None, (c_void_p,)),
            ("load", None, (c_void_p, c_uint16, c_void_p, c_size_t)),
            ("read", c_uint8, (c_void_p, c_uint16)),
            ("set_pc", None, (c_void_p, c_uint16)),
            ("set_sp", None, (c_void_p, c_uint8)),
            ("set_a", None, (c_void_p, c_uint8)),
            ("set_x", None, (c_void_p, c_uint8)),
            ("set_y", None, (c_void_p, c_uint8)),
            ("set_p", None, (c_void_p, c_uint8)),
            ("run_until_rts", c_int, (c_void_p, c_uint8, c_uint32)),
            ("regs", Registers, (c_void_p,)),
        ):
            function = getattr(binding, "zeropage_peddle_" + name)
            function.restype = result
            function.argtypes = args
            self.api[name] = function
        self.machine = self.api["create"]()
        assert self.machine
        self.symbols = symbols
        self.load(int.from_bytes(image[:2], "little"), image[2:])

    def close(self):
        self.api["destroy"](self.machine)

    def load(self, address, data):
        self.api["load"](self.machine, address, data, len(data))

    def read(self, start, length):
        return bytes(self.api["read"](self.machine, start + offset) for offset in range(length))

    def put(self, symbol, data):
        self.load(self.symbols[symbol], data)

    def call(self, entry, value, root=0, *, budget=200_000):
        for name, data in (
            ("pc", self.symbols[entry]), ("sp", 0xE0), ("p", 0x20),
            ("a", value & 255), ("x", value >> 8), ("y", root),
        ):
            self.api["set_" + name](self.machine, data)
        before = self.api["regs"](self.machine).cycles
        result = self.api["run_until_rts"](self.machine, 0xE0, budget)
        registers = self.api["regs"](self.machine)
        assert result == 0 and registers.sp == 0xE0, (entry, result, registers.pc)
        return registers.a + 256 * registers.x, bool(registers.p & 1), registers.cycles - before

    def validate(self, data, *, address=SOURCE, length=None):
        self.load(address, data)
        self.put("record_schema_source", pack("<H", address))
        value, carry, cycles = self.call("validate_record_schema", len(data) if length is None else length)
        return None if carry else value & 255, cycles

    def validate_signature_layout(self):
        address = int.from_bytes(self.read(self.symbols["signature_candidate"], 2), "little")
        descriptor = int.from_bytes(self.read(address, 2), "little")
        _, _, count_cycles = self.call("count_record_pointer_positions", descriptor)
        count = self.api["regs"](self.machine).y
        result, failed, layout_cycles = self.call("validate_record_signature_layout", 0, count)
        return result, failed, count_cycles + layout_cycles

    def compare(self, left, right):
        self.load(SOURCE, left)
        self.load(OTHER, right)
        self.put("record_schema_source", pack("<HH", SOURCE, OTHER))
        self.put("record_schema_other_length", pack("<H", len(right)))
        _, carry, cycles = self.call("compare_record_schemas", len(left))
        return not carry, cycles

    def encode(self, snapshot, root, capacity=CAPACITY):
        for section, data in snapshot.items():
            if section == "owner":
                self.load(OTHER, data)
            else:
                self.put("record_schema_parse_" + section, data)
        self.put("record_schema_source", pack("<HH", SOURCE, OTHER))
        self.load(SOURCE - 1, bytes([0xA6]) * (CAPACITY + 2))
        length, carry, cycles = self.call("encode_record_schema", capacity, root)
        assert self.read(SOURCE - 1, 1) == b"\xa6"
        assert self.read(SOURCE + capacity, CAPACITY + 1 - capacity) == bytes([0xA6]) * (CAPACITY + 1 - capacity)
        return None if carry else self.read(SOURCE, length), cycles


def build_peddle(folder, peddle):
    library = folder / "peddle.so"
    run([
        "clang++", "-O2", "-std=c++20", "-fPIC", "-shared", "-o", str(library),
        str(peddle / "zeropage_peddle.cpp"),
        *[str(peddle / "Peddle" / f"{name}.cpp") for name in
          ("Peddle", "PeddleDebugger", "PeddleDisassembler", "StrWriter")],
    ], check=True)
    return library


def build_probe(folder, peddle, *, value_kinds=False, aggregate_fields=False):
    library = build_peddle(folder, peddle)
    glue = folder / "probe.asm"
    feature = "public_record_value_abi = 1\nrecord_value_leaf_validation = 1\n" if value_kinds else ""
    if aggregate_fields:
        feature += "record_schema_aggregate_fields = 1\nrecord_schema_parse_aggregate_shapes = $3360\n"
    glue.write_text(f"""{feature}record_schema_zp = $22
record_schema_work = $3000
record_schema_parse_count = $3100
record_schema_parse_field_extent = $3101
record_schema_parse_types = $3110
record_schema_parse_shapes = $3120
record_schema_parse_names = $3160
record_schema_parse_fields = $31e0
record_schema_parse_kind = ${PARSE_KIND:x}
record_annex_zp = record_schema_zp+12
record_annex_work = $3088
record_annex_name = $30d0
record_import_declaration_floor = $3102
record_import_field_floor = $3103
record_import_local_declarations = $3104
record_import_owners = $3280
record_materialize_work = $3300
record_schema_imported = 1
object_record_forwarded = 113
record_signature_annex = 1
record_signature_emit = 1
signature_emit_root_count = $3450
signature_emit_roots = signature_emit_root_count+1
signature_emit_code_page = ${SOURCE >> 8:x}
signature_fixup_work = $3470
signature_header_work = $3480
header_low = $3490
header_high = $34a0
body_record_low = $34b0
body_record_high = $34c0
pointer_result_record = 6
record_signature_max_words = 62
signature_candidate = $38
signature_layout_work = $3420
signature_layout_roots_lo = $3430
signature_layout_roots_hi = $3440
signature_layout_leaf_counts = $3500
* = $2000
!source "{HERE / 'schema.asm'}"
record_schema_code_end:
!source "{HERE / 'encode.asm'}"
record_schema_encode_end:
select_schema_owner:
    lda record_schema_other
    sta rs_left
    lda record_schema_other+1
    sta rs_left+1
    cpx record_import_declaration_floor
    bcc .local
    txa
    asl
    asl
    asl
    adc #<record_import_owners
    sta rs_left
    lda #>record_import_owners
    adc #0
    sta rs_left+1
.local:
    rts
!source "{HERE / 'borrowed.asm'}"
record_borrowed_projection_end:
!source "{HERE / 'annex.asm'}"
!source "{HERE / 'encodeannex.asm'}"
record_lookup_start:
!source "{HERE / 'lookup.asm'}"
record_lookup_end:
!source "{HERE / 'materialize.asm'}"
record_materialize_end:
!source "{HERE / 'signaturekind.asm'}"
!source "{HERE / 'signaturelayout.asm'}"
record_signature_layout_end:
!source "{HERE / 'signaturefixup.asm'}"
!source "{HERE / 'signatureheader.asm'}"
!if * > record_schema_work {{ !error "probe code overlaps its scratch" }}
""")
    image = folder / "probe.prg"
    labels = folder / "probe.sym"
    run(["acme", "-f", "cbm", "-l", str(labels), "-o", str(image), str(glue)], check=True)
    symbols = {name: int(value, 16) for name, value in findall(r"\b(\w+)\s*=\s*\$(\w+)", labels.read_text())}
    return Machine(library, image.read_bytes(), symbols)


def name_bytes(name):
    assert 1 <= len(name) <= 8
    return name.encode("ascii").ljust(8, b"\0")


def packet(records):
    return bytes([len(records)]) + b"".join(
        name_bytes(owner) + name_bytes(name) + bytes([len(fields)]) +
        b"".join(name_bytes(field) + bytes([kind]) for field, kind in fields)
        for owner, name, fields in records
    )


def reference_width(data):
    if not data or len(data) > CAPACITY or not 1 <= data[0] <= 16:
        return None
    pos = 1
    types = []
    keys = set()
    widths = []

    def read(size):
        nonlocal pos
        result = data[pos:pos + size]
        pos += size
        if len(result) != size:
            raise ValueError("truncated")
        return result

    def read_name():
        raw = read(8)
        name = raw.rstrip(b"\0")
        if not fullmatch(rb"[a-z][a-z0-9_]{0,7}", name):
            raise ValueError("name")
        return name

    try:
        for index in range(data[0]):
            key = (read_name(), read_name())
            field_count = read(1)[0]
            if key in keys or not 1 <= field_count <= 16:
                return None
            keys.add(key)
            fields = {}
            width = 0
            for _ in range(field_count):
                name = read_name()
                kind = read(1)[0]
                if name in fields or kind >= index + 2:
                    return None
                fields[name] = kind
                width += kind + 1 if kind < 2 else widths[kind - 2]
            if width > 32:
                return None
            widths.append(width)
            types.append(fields)
    except ValueError:
        return None

    seen = set()
    order = []

    def visit(index):
        if index in seen:
            return
        seen.add(index)
        for kind in types[index].values():
            if kind >= 2:
                visit(kind - 2)
        order.append(index)

    visit(len(types) - 1)
    if pos != len(data) or order != list(range(len(types))):
        return None
    return widths[-1]


def fixture_rows(declarations):
    """Build the actual Parse table representation, including reversed field names."""
    names = bytearray()
    kinds = bytearray()
    shapes = bytearray()
    rows = bytearray()
    slots = {}
    for index, (name, fields) in enumerate(declarations):
        names.extend(name_bytes(name))
        slots[name] = index
        if isinstance(fields, str):
            start = slots[fields] * 4
            shapes.extend(shapes[start:start + 4])
            kinds.append(kinds[slots[fields]])
            continue
        if fields is None:
            kinds.append(1)
            shapes.extend(bytes(4))
            continue
        start = len(rows)
        width = 0
        for field_name, field_kind in fields:
            if isinstance(field_kind, str):
                child = slots[field_kind] * 4
                field_width = shapes[child + 2] + 1
                offset, marker = width, child + 1
            else:
                field_width = field_kind + 1
                offset, marker = width | (0x80 if field_kind == 1 else 0), 0
            rows.extend(name_bytes(field_name)[::-1] + bytes((offset, marker)))
            width += field_width
        kinds.append(PARSE_KIND)
        shapes.extend(bytes((start, len(rows), width - 1, 0)))
    return {
        "count": bytes([len(declarations)]), "field_extent": bytes([len(rows)]),
        "types": bytes(kinds), "shapes": bytes(shapes), "names": bytes(names),
        "fields": bytes(rows), "owner": name_bytes("recwire"),
    }


BASE = [
    ("recwire", "part", [("tag", 0), ("data", 1)]),
    ("recwire", "box", [("head", 0), ("left", 2), ("right", 2)]),
]


def directory_fixture(schemas, alias):
    """Pack a first-use directory and a final alias of the last schema."""
    rows = bytearray([len(schemas) + 1])
    body = bytearray()
    first = 1 + 10 * rows[0]
    for name, data in schemas:
        offset = first + len(body)
        rows.extend(name_bytes(name) + pack("<H", offset))
        body.extend(pack("<H", len(data)) + data)
    rows.extend(name_bytes(alias) + pack("<H", offset))
    return bytes(rows + body)


def qualified_layouts(machine):
    declarations = (("own", [("byteval", 0)]), ("maxint", None))
    local = fixture_rows(declarations)
    for section in ("types", "shapes", "names", "fields"):
        machine.put("record_schema_parse_" + section, b"\xa7" * {
            "types": 16, "shapes": 64, "names": 128, "fields": 160,
        }[section])
    for section, data in local.items():
        if section != "owner":
            machine.put("record_schema_parse_" + section, data)
    machine.put("record_import_owners", b"\xa7" * 128)
    machine.put("record_import_declaration_floor", bytes([16, 160, 3]))
    base = packet(BASE)
    directory = directory_fixture((("part", packet(BASE[:1])), ("box", base)), "boxed")
    machine.load(SOURCE, directory)
    machine.load(OTHER, name_bytes("recwire"))
    machine.put("record_annex_source", pack("<H", SOURCE))
    machine.put("record_schema_other", pack("<H", OTHER))
    machine.put("record_annex_name", pack("<H", OTHER + 8))

    def find(name, data=directory):
        machine.load(SOURCE, data)
        machine.load(OTHER + 8, name_bytes(name))
        result, failed, cycles = machine.call("lookup_record_annex", len(data))
        if failed:
            return result & 255, None, cycles
        pointer = int.from_bytes(machine.read(machine.symbols["record_schema_source"], 2), "little")
        return result, pointer, cycles

    direct_length, direct_pointer, lookup_cycles = find("box")
    alias_length, alias_pointer, _ = find("boxed")
    assert direct_length == alias_length == len(base)
    assert direct_pointer == alias_pointer and machine.read(direct_pointer, direct_length) == base
    assert find("missing")[:2] == (1, None)
    duplicate = bytearray(directory)
    duplicate[21:29] = name_bytes("box")
    assert find("boxed", bytes(duplicate))[:2] == (2, None)

    def materialize(data, address=SOURCE):
        machine.load(address, data)
        machine.put("record_schema_source", pack("<H", address))
        return machine.call("materialize_record_schema", len(data))

    def state():
        return (
            machine.read(machine.symbols["record_import_declaration_floor"], 2),
            machine.read(machine.symbols["record_schema_parse_types"], 16),
            machine.read(machine.symbols["record_schema_parse_shapes"], 64),
            machine.read(machine.symbols["record_schema_parse_names"], 128),
            machine.read(machine.symbols["record_schema_parse_fields"], 160),
            machine.read(machine.symbols["record_import_owners"], 128),
        )

    result, failed, import_cycles = materialize(base, address=SOURCE + 17)
    assert not failed and result == 14 * 256 + 7, (result, failed)
    original = state()
    floors, kinds, shapes, names, fields, owners = original
    assert floors == bytes([14, 110])
    assert kinds[:2] == local["types"] and kinds[14:] == bytes([PARSE_KIND] * 2)
    assert shapes[:8] == local["shapes"] and shapes[56:] == bytes([110, 140, 6, 0, 140, 160, 2, 0])
    assert names[:16] == local["names"] and names[112:] == name_bytes("box") + name_bytes("part")
    assert owners[112:] == name_bytes("recwire") * 2
    assert fields[:10] == local["fields"] and fields[10:110] == b"\xa7" * 100
    expected = (
        ("head", 0, 0), ("left", 1, 61), ("right", 4, 61),
        ("tag", 0, 0), ("data", 0x81, 0),
    )
    assert fields[110:] == b"".join(name_bytes(name)[::-1] + bytes([offset, child])
                                     for name, offset, child in expected)

    result, failed, reused_cycles = materialize(base)
    assert not failed and result == 14 * 256 + 7 and state() == original
    same_width = packet([("recwire", "part", [("tag", 1), ("data", 0)]), BASE[1]])
    different_child = packet([("other", "part", BASE[0][2]), BASE[1]])
    for rejected, reason in ((same_width, 3), (different_child, 3), (base[:-1], 1)):
        result, failed, _ = materialize(rejected)
        assert failed and result & 255 == reason and state() == original

    shared = packet([BASE[0], ("foreign", "box", [("child", 2)])])
    result, failed, _ = materialize(shared)
    assert not failed and result == 13 * 256 + 3
    floors, _, shapes, names, fields, owners = state()
    assert floors == bytes([13, 100]) and shapes[52:56] == bytes([100, 110, 2, 0])
    assert names[104:112] == name_bytes("box") and owners[104:112] == name_bytes("foreign")
    assert fields[100:110] == name_bytes("child")[::-1] + bytes([0, 61])

    for local_declarations, local_field_bytes in ((13, 0), (0, 100)):
        machine.put("record_import_local_declarations", bytes([local_declarations]))
        machine.put("record_schema_parse_field_extent", bytes([local_field_bytes]))
        before = state()
        result, failed, _ = materialize(packet([("other", "small", [("leaf", 0)])]))
        assert failed and result & 255 == 2 and state() == before

    machine.put("record_import_declaration_floor", bytes([16, 160, 0]))
    machine.put("record_schema_parse_field_extent", b"\0")
    chain = [("recwire", "r0", [("leaf", 0)])] + [
        ("recwire", f"r{index}", [("child", index + 1)]) for index in range(1, 16)
    ]
    result, failed, _ = materialize(packet(chain))
    assert not failed and result == 1 and state()[0] == b"\0\0"
    exhausted = state()
    result, failed, _ = materialize(packet(chain))
    assert not failed and result == 1 and state() == exhausted

    assert (machine.symbols["record_materialize_work_end"] -
            machine.symbols["record_materialize_work"]) == 43
    print(f"Native public lookup found the same {len(base)}-byte root by name and alias in {lookup_cycles:,} cycles.")
    print(f"Parse imported and reused nested shapes in {import_cycles:,} and {reused_cycles:,} cycles.")
    print("Nominal homonyms stayed distinct. Same-width conflicts, malformed schemas, and exhausted tables changed no Parse rows.")


def codec_matrix(machine):
    machine.put("record_import_declaration_floor", bytes([16, 160]))
    base = packet(BASE)
    root = BASE[-1]
    update = [
        ("recwire", "part", [("tag", 1), ("data", 0)]),
        root,
    ]
    deep = [("recwire", "pzero", [("leaf", 0)])] + [
        ("recwire", f"p{i}", [("child", i + 1)]) for i in range(1, 16)
    ]
    full = [("foreign", "tzero", [("f0", 0), ("f1", 0)])] + [
        ("recwire", f"t{i}", [("child", i + 1), ("f0", 0), ("f1", 0)])
        for i in range(1, 11)
    ] + [("recwire", "root", [("child", 12), ("f0", 0)])]
    full_packet = packet(full)
    assert len(full_packet) == CAPACITY
    fixtures = [
        (base, 7), (packet(update), 7), (packet(deep), 1), (full_packet, 23),
        (packet([("recwire", "q", [(f"f{i}", 1) for i in range(16)])]), 32),
    ]
    measures = []
    for data, expected in fixtures:
        assert reference_width(data) == expected
        actual, cycles = machine.validate(data)
        assert actual == expected, (actual, expected)
        measures.append(cycles)

    malformed = [
        b"", b"\0", b"\x11",
        packet([BASE[0], ("recwire", "box", [("left", 3)])]),  # self link
        packet([BASE[0], ("recwire", "box", [("head", 0)])]),  # unreachable type
        packet([BASE[0], BASE[0], ("recwire", "box", [("left", 2), ("right", 3)])]),
        packet([("recwire", "box", [("data", 0), ("data", 1)])]),
        packet([("recwire", "part", [("f", 0)]), ("recwire", "twin", [("f", 0)]),
                ("recwire", "box", [("first", 3), ("second", 2)])]),
        packet([("recwire", "wide", [(f"f{i}", 1) for i in range(16)]),
                ("recwire", "box", [("head", 0), ("wide", 2)])]),
        base + b"\0", base[:1] + b"A" + base[2:],
        base[:1] + b"a\0b" + base[4:],
    ]
    malformed.extend(base[:stop] for stop in range(1, len(base)))
    for item in malformed:
        assert reference_width(item) is None
        assert machine.validate(item)[0] is None, item.hex()
    assert machine.validate(b"\x01", address=0xFFFF, length=1)[0] is None
    assert machine.validate(b"", length=512)[0] is None

    rng = Random(6510)
    for _ in range(1200):
        data = bytearray(rng.choice(fixtures)[0])
        data[rng.randrange(len(data))] = rng.randrange(256)
        mutated = bytes(data)
        assert machine.validate(mutated)[0] == reference_width(mutated), mutated.hex()

    assert machine.compare(base, base)[0]
    assert not machine.compare(base, packet(update))[0]   # same byte width, different layout
    other = packet([(owner, "twin" if name == "box" else name, fields)
                    for owner, name, fields in BASE])
    assert machine.validate(other)[0] == 7 and not machine.compare(base, other)[0]
    foreign = packet([("foreign", name, fields) for _, name, fields in BASE])
    assert machine.validate(foreign)[0] == 7 and not machine.compare(base, foreign)[0]
    assert not machine.compare(base, packet(deep))[0]
    equal, longest_match_cycles = machine.compare(full_packet, full_packet)
    assert equal
    last_field_changed = full_packet[:-1] + b"\x01"
    assert machine.validate(last_field_changed)[0] == 24
    assert not machine.compare(full_packet, last_field_changed)[0]

    rows_a = fixture_rows([
        ("part", [("tag", 0), ("data", 1)]), ("alias", "part"),
        ("box", [("head", 0), ("left", "part"), ("right", "alias")]),
    ])
    rows_b = fixture_rows([
        ("unused", [("dead", 1)]), ("count", None),
        ("part", [("tag", 0), ("data", 1)]), ("alias", "part"),
        ("box", [("head", 0), ("left", "alias"), ("right", "part")]), ("boxed", "box"),
    ])
    emitted, encode_cycles = machine.encode(rows_a, 2)
    assert emitted == base, (emitted, base)
    emitted_alias, _ = machine.encode(rows_b, 5)
    assert emitted_alias == base, (emitted_alias, base)
    assert all(machine.encode(rows_a, 2, capacity)[0] is None for capacity in range(len(base)))
    assert machine.encode(rows_a, 2, len(base))[0] == base
    assert machine.encode(rows_a, 3)[0] is None
    assert machine.encode(rows_b, 1)[0] is None
    deep_rows = fixture_rows([
        (name, [(field, deep[kind - 2][1] if kind >= 2 else kind) for field, kind in fields])
        for _, name, fields in deep
    ])
    assert machine.encode(deep_rows, 15)[0] == packet(deep)
    print(f"Native Peddle checks passed over {len(fixtures)} valid, {len(malformed) + 2} invalid, "
          "and 1,200 mutated schemas.")
    print(f"Encoder normalized aliases and declaration order and checked all {len(base)} short capacities.")
    print(f"Small nested encode {encode_cycles:,} cycles. Validation {measures[0]:,} cycles. "
          f"511-byte validation {measures[3]:,} cycles and equality {longest_match_cycles:,} cycles.")


def forwarded_layouts(machine):
    local = fixture_rows([
        ("alias", None),
        ("wrapped", [("flag", 0), ("part", 1)]),
        ("copy", None),
    ])
    local["owner"] = name_bytes("facade")
    machine.put("record_import_declaration_floor", bytes([16, 160, 3]))
    machine.encode(local, 1)
    part = packet(BASE[:1])
    machine.load(SOURCE, part)
    machine.put("record_schema_source", pack("<H", SOURCE))
    root, failed, _ = machine.call("materialize_record_schema", len(part))
    assert not failed and root == 15 * 256 + 3
    shapes = machine.symbols["record_schema_parse_shapes"]
    types = machine.symbols["record_schema_parse_types"]
    fields = machine.symbols["record_schema_parse_fields"]
    imported = machine.read(shapes + 15 * 4, 4)
    for slot in (0, 2):
        machine.load(shapes + slot * 4, imported)
        machine.load(types + slot, bytes([PARSE_KIND]))
    machine.load(shapes + 1 * 4 + 2, b"\x03")
    machine.load(fields + 18, bytes([1, 15 * 4 + 1]))
    machine.put("record_annex_source", pack("<H", SOURCE))
    length, failed, cycles = machine.call("encode_record_annex", CAPACITY, 3)
    assert not failed
    forwarded = machine.read(SOURCE, length)
    # Source declaration order places the independent alias first. Its
    # later synonym must share that first extent.
    wrapped = packet(BASE[:1] + [("facade", "wrapped", [("flag", 0), ("part", 2)])])
    assert forwarded == (
        b"\x03" + name_bytes("alias") + pack("<H", 31)
        + name_bytes("wrapped") + pack("<H", 33 + len(part))
        + name_bytes("copy") + pack("<H", 31)
        + pack("<H", len(part)) + part + pack("<H", len(wrapped)) + wrapped
    )
    for mode in (0, 1):
        machine.put("record_annex_forwarded", bytes([mode]))
        value, failed, _ = machine.call("validate_record_annex", length)
        assert failed == (mode == 0)
        if mode:
            assert value & 255 == 3
    for limit in (0, 31, 32, length - 1):
        _, failed, _ = machine.call("encode_record_annex", limit, 3)
        assert failed
    # Earlier ordinals can describe imported roots or local aliases.
    # The traversal rejects an actual cycle instead of following it.
    machine.load(fields + 19, bytes([1 * 4 + 1]))
    _, failed, _ = machine.call("encode_record_annex", CAPACITY, 3)
    assert failed
    print(f"Forwarded 6510 schemas preserve the original key and share alias offsets in {cycles:,} cycles.")


def record_signature_layouts(machine):
    address = SOURCE + 14  # descriptor begins on the last byte of the page
    roots = [0x3D + 20 * index for index in range(16)]
    roots[-1] = 0x13D  # two distinct starts use the same low byte
    machine.put("signature_layout_roots_lo", bytes(offset & 255 for offset in roots))
    machine.put("signature_layout_roots_hi", bytes(offset >> 8 for offset in roots))
    machine.put("signature_candidate", pack("<H", address))
    machine.put("signature_layout_root_count", bytes([len(roots)]))
    machine.put("signature_layout_next_anonymous", bytes([len(roots)]))

    def validate(descriptor, refs, available=None):
        group = pack("<H", descriptor) + b"".join(pack("<H", offset) for offset in refs)
        machine.load(address, group)
        size = len(group) if available is None else available
        machine.put("signature_layout_available", bytes([size]))
        result, failed, cycles = machine.validate_signature_layout()
        return (None if failed else result & 255), cycles

    patterns = range(1, 16)
    for mask in patterns:
        slots = [position for position in range(4) if mask & (1 << position)]
        word = sum((12 if position in slots else 2) << (4 * position) for position in range(4))
        refs = [roots[-1 - position] for position in slots]
        length = 2 + 2 * len(slots)
        assert validate(word, refs)[0] == length
        for truncated in range(length):
            assert validate(word, refs, truncated)[0] is None
        for index, reference in enumerate(refs):
            for invalid in (reference + 1, reference + 2, reference | 0x200, 0):
                assert validate(word, refs[:index] + [invalid] + refs[index + 1:])[0] is None

    value_kinds = "public_record_value_abi" in machine.symbols
    if value_kinds:
        machine.put("signature_layout_leaf_counts", bytes(16))
        for word in (0x2DDD, 0x2CCD, 0x2CDC, 0x2DCC, 0x2C2D, 0xC0DC):
            refs = [roots[position] for position in range(4)
                    if ((word >> (4 * position)) & 15) in (12, 13)]
            assert validate(word, refs)[0] == 2 + 2 * len(refs)
            assert validate(word, refs, 1 + 2 * len(refs))[0] is None
        print("Checked mixed value and pointer references in every argument lane.")
        for ordinal in range(3):
            leaves = bytearray([7] * 16)
            leaves[ordinal] = 8
            machine.put("signature_layout_leaf_counts", bytes(leaves))
            assert validate(0x2DDD, roots[:3])[0] is None
            pointer = 0x2DDD ^ (1 << (ordinal * 4))
            assert validate(pointer, roots[:3])[0] == 8

    assert validate(0x2222, [])[0] is None
    for count in (0, 17, 255):
        machine.put("signature_layout_root_count", bytes([count]))
        assert validate(0xC000, [roots[0]])[0] is None

    for word in range(65536):
        nibbles = [(word >> shift) & 15 for shift in range(0, 16, 4)]
        expected = sum((2 if kind == 12 else kind) << (4 * position)
                       for position, kind in enumerate(nibbles))
        result, _, _ = machine.call("normalize_record_pointer_signature", word)
        assert result == expected
        regs = machine.api["regs"](machine.machine)
        assert regs.y == nibbles.count(12)
        if word % 17 == 0:
            machine.call("count_record_pointer_positions", word)
            expected_count = regs.y + (nibbles.count(13) if value_kinds else 0)
            assert machine.api["regs"](machine.machine).y == expected_count

    code = machine.symbols["record_signature_layout_end"] - machine.symbols["validate_record_signature_layout"]
    print(f"Record reference checks passed for all 15 position masks and every truncation. "
          f"All 65,536 signature words normalized as expected. Validation and normalization use {code} bytes.")


def record_leaf_counts(machine):
    for leaves in range(1, 17):
        for words in range(leaves + 1):
            fields = [(f"f{index}", int(index < words)) for index in range(leaves)]
            shapes = [("leaf", "part", fields)]
            width, _ = machine.validate(packet(shapes))
            assert width == leaves + words
            assert machine.api["regs"](machine.machine).y == leaves - 1
            if width * 2 <= 32:
                shapes.append(("leaf", "root", [("left", 2), ("right", 2)]))
                nested_width, _ = machine.validate(packet(shapes))
                assert nested_width == width * 2
                assert machine.api["regs"](machine.machine).y == leaves * 2 - 1
    print("Checked flattened leaf counts for every flat byte/word mix and repeated nested roots up to 32 bytes.")


def anonymous_signature_roots(machine):
    base_code = 0x4200
    source = base_code + 3
    one = packet(BASE[:1])
    two = packet(BASE)
    first = pack("<H", len(one)) + one
    second = pack("<H", len(two)) + two
    header = b"\x02\x01" + name_bytes("part") + pack("<H", 22) + name_bytes("alias") + pack("<H", 22)
    data = header + first + second
    machine.put("record_annex_signed", b"\x01")
    machine.put("record_annex_code_page", bytes([base_code >> 8]))
    machine.put("record_annex_forwarded", b"\x01")
    machine.put("record_annex_source", pack("<H", source))
    machine.put("record_schema_other", pack("<H", OTHER))
    machine.put("record_annex_name", pack("<H", OTHER + 8))
    machine.load(OTHER, name_bytes("recwire"))

    def place(data):
        machine.load(source, data)
        result, failed, cycles = machine.call("validate_record_annex", len(data))
        return (None if failed else result & 255), cycles

    def root_offsets():
        count = machine.read(machine.symbols["signature_layout_root_count"], 1)[0]
        low = machine.read(machine.symbols["signature_layout_roots_lo"], count)
        high = machine.read(machine.symbols["signature_layout_roots_hi"], count)
        return [lo + 256 * hi for lo, hi in zip(low, high)]

    count, cycles = place(data)
    assert count == 2
    assert root_offsets() == [25, 25 + len(first)]
    machine.load(OTHER + 8, name_bytes("alias"))
    length, failed, _ = machine.call("lookup_record_annex", len(data))
    assert not failed and length == len(one)
    machine.load(OTHER + 8, name_bytes("box"))
    value, failed, _ = machine.call("lookup_record_annex", len(data))
    assert failed and value & 255 == 1

    private = b"\0\x02" + first + second
    assert place(private)[0] == 0
    assert root_offsets() == [5, 5 + len(first)]
    machine.load(OTHER + 8, name_bytes("part"))
    value, failed, _ = machine.call("lookup_record_annex", len(private))
    assert failed and value & 255 == 1
    refs = root_offsets()
    descriptor = base_code + 0x1FF
    machine.put("signature_candidate", pack("<H", descriptor))
    machine.put("signature_layout_available", b"\x06")
    assert machine.call("finish_record_signature_layout", 0)[1]
    machine.load(descriptor, pack("<3H", 0xC00C, *reversed(refs)))
    assert machine.validate_signature_layout()[1]
    machine.load(descriptor, pack("<3H", 0xC00C, refs[0], refs[1] + 1))
    assert machine.validate_signature_layout()[1]
    assert machine.read(machine.symbols["signature_layout_next_anonymous"], 1) == b"\0"
    machine.load(descriptor, pack("<3H", 0xC00C, *refs))
    result, failed, _ = machine.validate_signature_layout()
    assert not failed and result & 255 == 6
    assert not machine.call("finish_record_signature_layout", 0)[1]

    small_packets = [packet([("recwire", f"r{index}", [("tag", 0)])]) for index in range(16)]
    body = b"".join(pack("<H", len(item)) + item for item in small_packets)
    assert place(b"\0\x10" + body)[0] == 0
    assert len(root_offsets()) == 16
    # The 17 valid packets fit in the directory byte budget but are
    # one more root than can be used by a candidate.
    too_many = b"\x01\x10" + name_bytes("r0") + pack("<H", 12) + body[:29] + body
    assert len(too_many) < CAPACITY
    for malformed in (b"", b"\0", b"\0\0", b"\0\x11" + body, private[:-1],
                      private + b"\0", data[:12], too_many):
        assert place(malformed)[0] is None
    machine.put("record_annex_signed", b"\0")
    print(f"Anonymous and public schema roots share a checked directory. "
          f"The two-schema example validated in {cycles:,} cycles.")


def encode_signature_annex(machine):
    rows = fixture_rows([
        ("part", BASE[0][2]), ("alias", "part"),
        ("box", [("head", 0), ("left", "part"), ("right", "part")]),
        ("leaf", [("flag", 0)]), ("leafcopy", "leaf"),
    ])
    machine.put("record_import_declaration_floor", bytes([16, 160, 5]))
    machine.encode(rows, 0)
    machine.put("record_annex_signed", b"\1")
    machine.put("record_annex_forwarded", b"\1")
    machine.put("record_annex_code_page", bytes([SOURCE >> 8]))
    source = pack("<H", SOURCE)
    machine.put("record_annex_source", source)
    machine.put("signature_emit_root_count", bytes([5, 4, 2, 1, 3, 4]))
    part = packet(BASE[:1])
    box = packet(BASE)
    leaf = packet([("recwire", "leaf", [("flag", 0)])])
    payloads = [pack("<H", len(data)) + data for data in (part, leaf, box)]
    expected = (b"\x02\x02" + name_bytes("part") + pack("<H", 22)
                + name_bytes("alias") + pack("<H", 22) + b"".join(payloads))
    for capacity in range(len(expected)):
        machine.load(SOURCE - 1, bytes([0xA6]) * (CAPACITY + 2))
        assert machine.call("encode_record_annex", capacity, 2)[1]
        assert machine.read(SOURCE - 1, 1) == b"\xa6"
        assert machine.read(SOURCE + capacity, 1) == b"\xa6"
    length, failed, cycles = machine.call("encode_record_annex", len(expected), 2)
    assert not failed and length == len(expected)
    assert machine.read(SOURCE, length) == expected
    offsets = machine.read(machine.symbols["annex_offsets_lo"], 5)
    named = 22
    anonymous = named + len(payloads[0])
    assert offsets == bytes([named, named, anonymous + len(payloads[1]), anonymous, anonymous])
    assert not machine.call("validate_record_annex", length)[1]

    table_start = 0xFE
    code_base = SOURCE & 0xFF00
    table_address = code_base + table_start
    descriptors = pack("<8H", 0xC00C, 4, 2, 0x000C, 1, 0x2000, 0x5004, 1)
    footer = bytes([len(descriptors) // 2])
    annex_start = table_start + len(descriptors) + 1
    # Restore encoder scratch after the independent validator walked it.
    machine.call("encode_record_annex", CAPACITY, 2)
    machine.load(table_address, descriptors + footer + expected)
    assert not machine.call("fix_signature_root_offsets", annex_start)[1]
    roots = [annex_start + offset for offset in offsets]
    fixed = pack("<8H", 0xC00C, roots[4], roots[2], 0x000C, roots[1], 0x2000, 0x5004, 1)
    assert machine.read(table_address, len(fixed) + 1 + length) == fixed + footer + expected
    for root in (0x100, 0x10, 5):
        malformed = pack("<3H", 0xC00C, root, 2) + b"\3"
        machine.load(table_address, malformed)
        assert machine.call("fix_signature_root_offsets", table_start + len(malformed))[1]
    for malformed in (b"\0", b"\x3f", b"\x04\x50\x01", b"\x0c\xc0\x01"):
        machine.load(table_address, malformed)
        assert machine.call("fix_signature_root_offsets", table_start + len(malformed))[1]

    machine.put("record_annex_source", source)
    machine.put("signature_emit_root_count", bytes([1, 4]))
    length, failed, _ = machine.call("encode_record_annex", CAPACITY, 0)
    assert not failed and machine.read(SOURCE, length) == b"\0\1" + payloads[1]
    assert not machine.call("validate_record_annex", length)[1]
    for bad in (b"\0", b"\x11", b"\1\x10", b"\1\x05"):
        machine.put("signature_emit_root_count", bad)
        assert machine.call("encode_record_annex", CAPACITY, 2)[1]
    machine.put("record_annex_signed", b"\0")
    print(f"Native signature directory encoded named aliases and anonymous roots in {cycles:,} cycles.")


def native_signature_headers(machine):
    body = 3
    for mask in range(16):
        arguments = [12 if mask & (1 << index) else 2 for index in range(3)]
        roots = [root for index, root in enumerate((0, 15, 5)) if mask & (1 << index)]
        packed = sum(root << (4 * index) for index, root in enumerate(roots))
        descriptor = sum(kind << (4 * index) for index, kind in enumerate(arguments))
        descriptor |= (6 if mask & 8 else 2) << 12
        assigned = packed | (9 << 12)
        for table, value in (
            ("header_low", descriptor & 255), ("header_high", descriptor >> 8),
            ("body_record_low", assigned & 255), ("body_record_high", assigned >> 8),
        ):
            machine.load(machine.symbols[table] + body, bytes([value]))
        machine.call("read_record_signature_header", 0, body)
        if mask & 8:
            roots.append(9)
            descriptor = descriptor & 0xFFF | 0xC000
        assert machine.read(machine.symbols["signature_group_descriptor"], 3 + len(roots)) == (
            pack("<H", descriptor) + bytes([len(roots), *roots])
        ), mask
    print("Read native compiler headers for all record argument and result positions, including ordinal zero.")


def borrowed_handle_matrix(machine):
    checked = 0
    for tag in range(256):
        page = {0x21: 0, 0x60: 1}.get(tag & 0xF1)
        for low in (0, 1, 223, 224, 225, 254, 255):
            for offset in (0, 1, 15, 31, 32, 255):
                address = None if page is None else page * 256 + low + offset
                valid = address is not None and offset < 32 and address <= 511
                if valid:
                    projected_tag = (tag & 0x0E) | (0x21 if address < 256 else 0x60)
                    expected = projected_tag * 256 + (address & 255)
                else:
                    expected = 0
                result, carry, _ = machine.call("project_borrowed_record", tag * 256 + low, offset)
                assert (result, carry) == (expected, not valid), (tag, low, offset)
                checked += 1
    print(f"Checked {checked:,} owner-bearing handle projections, including nil and page boundaries.")


def native_parse_rows(products, machine):
    from acceptance_vice import enter, run as run_exported_value
    from probe import frame_companion, probe_disk, standalone_record_companion
    from readyos_vice import disk_action, disk_command, run_monitor, symbols_for

    variants = [
        """type Part = record tag: byte; data: word end;
  Box = record head: byte; left, right: Part end;
""",
        """type Unused = record dead: word end;
  Part = record tag: byte; data: word end;
  Alias = Part;
  Box = record head: byte; left, right: Alias end;
  Boxed = Box;
""",
        """type Part = record tag: word; data: byte end;
  Box = record head: byte; left, right: Part end;
""",
    ]
    symbols = symbols_for(products / "probe.prg")
    hosted = "readyos_token" in symbols
    comparison = frame_companion(symbols) if hosted else None
    with probe_disk(products, hosted, comparison) as (folder, disk):
        if not hosted:
            disk_command(disk, "-write", products / "probe.record", standalone_record_companion(symbols))
        for index, declarations in enumerate(variants):
            source = f"""unit RecWire;
interface
{declarations}
function Value: byte;
implementation
function Value: byte;
begin Exit(1) end;
end.
"""
            file = folder / f"schema{index}.pas"
            file.write_bytes(source.replace("\n", "\r").encode("ascii"))
            disk_command(disk, "-write", file, file.name + ",s")

        def checkpoint(monitor, address):
            try:
                monitor.command(0x12, pack("<HHBBBBB", address, address, 1, 1, 4, 1, 0))
            except RuntimeError as error:
                if "(0x11, 0)" not in str(error):
                    raise

        def wait_pc(monitor, address):
            deadline = monotonic() + 15
            while True:
                payload = monitor.command(0x31, b"\0")
                regs = {payload[i+1]: int.from_bytes(payload[i+2:i+4], "little")
                        for i in range(2, len(payload), 4)}
                if regs[3] == address:
                    return regs[4]
                assert monotonic() < deadline, monitor.screen()
                monitor.resume()
                sleep(0.1)

        def snapshot_parse(monitor, layout):
            enter(monitor, layout)
            entry = layout["parse_loaded"]
            baseline = packet(BASE)
            for index in range(len(variants)):
                disk_action(monitor, layout, 0x89, f"SCHEMA{index}.PAS".encode(), "SOURCE LOADED")
                checkpoint(monitor, entry)
                monitor.keyboard(b"\x85")
                stack = wait_pc(monitor, entry)
                stop = int.from_bytes(monitor.memory(0x100 + stack + 1, 2), "little") + 1
                checkpoint(monitor, stop)
                monitor.resume()
                wait_pc(monitor, stop)
                assert monitor.memory(layout["last_error"]) == b"\0"
                count = monitor.memory(layout["declaration_count"])[0]
                extent = monitor.memory(layout["record_field_count"])[0]
                snapshot = {
                    "count": bytes([count]), "field_extent": bytes([extent]),
                    "owner": monitor.memory(layout["m_unit"], 8),
                    "types": monitor.memory(layout["declaration_types"], count),
                    "shapes": monitor.memory(layout["declaration_shapes"], count * 4),
                    "names": monitor.memory(layout["declaration_names"], count * 8),
                    "fields": monitor.memory(layout["record_names"], extent),
                }
                result, _ = machine.encode(snapshot, count - 1)
                assert result is not None and machine.validate(result)[0] == 7, (index, result, snapshot)
                assert machine.compare(baseline, result)[0] == (index != 2), (index, result, snapshot)
                monitor.resume()
                monitor.wait_for("PUBLISHED")
                run_exported_value(monitor, "01")

        profile = "readyos" if hosted else "standalone"
        for kib in (128, 1024):
            snapshot_parse.__name__ = f"schema_parse_{profile}_{kib}"
            run_monitor(disk, None, symbols, snapshot_parse, reu_kib=kib)
            print(f"{profile} with {kib} KiB REU matched the native alias layout and rejected the same-size change.")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    cli.add_argument("--parse-products", type=Path, action="append", default=[])
    cli.add_argument("--public-record-values", action="store_true")
    args = cli.parse_args()
    with TemporaryDirectory(prefix="rp-schema-codec-") as temporary:
        machine = build_probe(Path(temporary), args.peddle, value_kinds=args.public_record_values)
        try:
            codec_matrix(machine)
            borrowed_handle_matrix(machine)
            qualified_layouts(machine)
            forwarded_layouts(machine)
            record_signature_layouts(machine)
            if args.public_record_values:
                record_leaf_counts(machine)
            anonymous_signature_roots(machine)
            native_signature_headers(machine)
            encode_signature_annex(machine)
            for products in args.parse_products:
                native_parse_rows(products, machine)
            symbols = machine.symbols
            validator = symbols["record_schema_code_end"] - symbols["validate_record_schema"]
            encoder = symbols["record_schema_encode_end"] - symbols["record_schema_code_end"]
            scratch = symbols["record_schema_work_end"] - symbols["rs_keys_lo"]
            projection = symbols["record_borrowed_projection_end"] - symbols["project_borrowed_record"]
            lookup = symbols["record_lookup_end"] - symbols["record_lookup_start"]
            materialize = symbols["record_materialize_end"] - symbols["record_lookup_end"]
            print(f"Native code {validator} validation and equality bytes, {encoder} encoder bytes, "
                  f"{projection} borrowed projection bytes. "
                  f"Shared scratch {scratch} bytes plus 12 zero-page bytes.")
            print(f"Qualified lookup adds {lookup} code bytes and the Parse materializer adds {materialize}.")
        finally:
            machine.close()


if __name__ == "__main__":
    main()

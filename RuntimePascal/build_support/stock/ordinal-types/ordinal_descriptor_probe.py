"""Run the native ordinal descriptor codec and range checker in Peddle."""

from argparse import ArgumentParser
from pathlib import Path
from random import Random
from re import findall
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from schema_probe import Machine, ROOT, build_peddle


HERE = Path(__file__).resolve().parent
SOURCE = 0x40FD
TARGET = 0x48FB
ENUM, BYTE_RANGE, WORD_RANGE, ENUM_RANGE = range(1, 5)


def name(value):
    return value.encode("ascii").ljust(8, b"\0")


def descriptor(kind, lower, upper, owner="", declared="", members=()):
    data = pack("<BHH", kind, lower, upper)
    if kind in (ENUM, ENUM_RANGE):
        data += name(owner) + name(declared) + bytes([len(members)])
        data += b"".join(map(name, members))
    return data


def build_image(folder, acme, source_ptr, target_ptr):
    source = folder / "ordinal-descriptor-probe.asm"
    target = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    source.write_text(f"""ordinal_source = ${source_ptr:02x}
ordinal_target = ${target_ptr:02x}
ordinal_scratch = $3000
* = $3800
!source "{HERE / 'ordinal-descriptor.asm'}"
ordinal_code_end:
""")
    run([acme, "-f", "cbm", "--strict-segments", "-l", labels, "-o", target, source],
        cwd=folder, check=True)
    return target.read_bytes(), read_symbols(labels)


def read_symbols(path):
    return {key: int(address, 16)
            for key, address in findall(r"\b(\w+)\s*=\s*\$(\w+)", path.read_text())}


def verify(machine):
    rng = Random(64)
    byte = descriptor(BYTE_RANGE, 250, 255)
    word = descriptor(WORD_RANGE, 0x00FF, 0x8101)
    colors = ("red", "green", "blue")
    enum = descriptor(ENUM, 0, 2, "palette", "color", colors)
    sub = descriptor(ENUM_RANGE, 1, 2, "palette", "color", colors)
    members = tuple(f"value_{n}" for n in range(16))
    maximum_enum = descriptor(ENUM, 0, 15, "eightchr", "colors16", members)
    valid = [
        (byte, 1), (word, 2), (enum, 1), (sub, 1), (maximum_enum, 1),
        (descriptor(ENUM, 0, 0, "unit_12", "one", ("member_2",)), 1),
        (descriptor(BYTE_RANGE, 0, 255), 1),
        (descriptor(WORD_RANGE, 0, 65535), 2),
        (descriptor(WORD_RANGE, 256, 256), 2),
        (descriptor(ENUM_RANGE, 0, 0, "palette", "color", colors), 1),
    ]
    malformed = [
        b"", byte[:4], word + b"\0", b"\xff" + byte[1:],
        descriptor(WORD_RANGE, 257, 256), descriptor(BYTE_RANGE, 0, 256),
        descriptor(ENUM, 1, 2, "palette", "color", colors),
        descriptor(ENUM, 0, 1, "palette", "color", colors),
        descriptor(ENUM_RANGE, 2, 3, "palette", "color", colors),
        descriptor(ENUM_RANGE, 2, 1, "palette", "color", colors),
        descriptor(ENUM, 0, 0, "palette", "color"),
        descriptor(ENUM, 0, 16, "palette", "color", (*members, "too_many")),
        descriptor(ENUM, 0, 2, "1palette", "color", colors),
        descriptor(ENUM, 0, 2, "Palette", "color", colors),
        descriptor(ENUM, 0, 2, "pal\0ette", "color", colors),
        descriptor(ENUM, 0, 2, "palette", "", colors),
        descriptor(ENUM, 0, 2, "palette", "color", ("wrong!", *colors[1:])),
        descriptor(ENUM, 0, 2, "palette", "color", ("red", "green", "red")),
        descriptor(ENUM, 0, 15, "eightchr", "colors16", (*members[:-1], members[0])),
        enum[:21] + b"\x02" + enum[22:],
        enum[:-1],
    ]
    guard = b"\xa6" * 256
    transfers = ("encode_ordinal_descriptor", "decode_ordinal_descriptor")
    timings = dict.fromkeys(transfers, 0)
    runtime_checks = 0
    runtime_peak = 0

    def bind(left=SOURCE, right=TARGET):
        machine.put("ordinal_source", pack("<H", left))
        machine.put("ordinal_target", pack("<H", right))

    def transfer(entry, length, capacity):
        return machine.call(entry, length | capacity << 8)

    for wire, width in valid:
        machine.load(SOURCE, wire)
        bind()
        result, rejected, _ = machine.call("validate_ordinal_descriptor", len(wire))
        assert not rejected and result & 255 == width
        for entry in transfers:
            machine.load(TARGET - 1, guard)
            result, rejected, cycles = transfer(entry, len(wire), len(wire))
            assert not rejected and result & 255 == len(wire)
            assert machine.read(TARGET - 1, len(wire) + 2) == b"\xa6" + wire + b"\xa6"
            timings[entry] = max(timings[entry], cycles)
            before = machine.read(TARGET - 1, len(guard))
            _, rejected, _ = transfer(entry, len(wire), len(wire) - 1)
            assert rejected and machine.read(TARGET - 1, len(guard)) == before
        lower = int.from_bytes(wire[1:3], "little")
        upper = int.from_bytes(wire[3:5], "little")
        values = {0, 255, 256, 65535, lower, upper, rng.randrange(lower, upper + 1)}
        values.update(v for v in (lower - 1, upper + 1) if 0 <= v <= 65535)
        for value in values:
            output, rejected, cycles = machine.call("check_ordinal_value", value)
            assert output == value and rejected == (not lower <= value <= upper)
            runtime_checks += 1
            runtime_peak = max(runtime_peak, cycles)

    for wire in malformed:
        machine.load(SOURCE, wire or b"\0")
        machine.load(TARGET - 1, guard)
        bind()
        _, rejected, _ = machine.call("validate_ordinal_descriptor", len(wire))
        assert rejected, wire
        for entry in transfers:
            _, rejected, _ = transfer(entry, len(wire), len(guard) - 1)
            assert rejected
            assert machine.read(TARGET - 1, len(guard)) == guard

    compatibility = [
        (enum, enum, True), (word, word, True), (sub, sub, True),
        (enum, sub, False), (byte, word, False), (enum, enum[:-1], False),
        (word, descriptor(WORD_RANGE, 0x0100, 0x8102), False),
        (enum, descriptor(ENUM, 0, 2, "other", "color", colors), False),
        (enum, descriptor(ENUM, 0, 2, "palette", "shade", colors), False),
        (enum, descriptor(ENUM, 0, 2, "palette", "color", tuple(reversed(colors))), False),
        (sub, descriptor(ENUM_RANGE, 1, 2, "other", "color", colors), False),
        (sub, descriptor(ENUM_RANGE, 0, 1, "palette", "color", colors), False),
        (sub, descriptor(ENUM_RANGE, 1, 2, "palette", "color", ("red", "gray", "blue")), False),
        (enum, descriptor(ENUM, 0, 2, "palette", "color", ("red", "red", "blue")), False),
        (malformed[-2], malformed[-2], False),
    ]
    compare_peak = 0
    for left, right, compatible in [*compatibility, (maximum_enum, maximum_enum, True)]:
        bind()
        machine.load(SOURCE, left)
        machine.load(TARGET, right)
        _, rejected, cycles = machine.call("compare_ordinal_descriptors", len(left) | len(right) << 8)
        assert rejected == (not compatible), (left, right)
        assert machine.read(machine.symbols["ordinal_source"], 2) == pack("<H", SOURCE)
        compare_peak = max(compare_peak, cycles)

    # Link can reuse the already checked canonical rows after admission.
    machine.load(SOURCE, maximum_enum)
    machine.load(TARGET, maximum_enum)
    _, rejected, trusted_cycles = machine.call("compare_validated_ordinal_descriptors", len(maximum_enum))
    assert not rejected
    machine.load(TARGET + len(maximum_enum) - 3, b"x")
    _, rejected, _ = machine.call("compare_validated_ordinal_descriptors", len(maximum_enum))
    assert rejected

    for delta in (-3, 0, 3):
        bind(right=SOURCE + delta)
        machine.load(SOURCE, enum)
        _, rejected, _ = transfer("encode_ordinal_descriptor", len(enum), len(enum))
        assert not rejected and machine.read(SOURCE + delta, len(enum)) == enum

    bind(left=0xFFFB)
    machine.load(0xFFFB, byte)
    _, rejected, _ = machine.call("validate_ordinal_descriptor", len(byte))
    assert not rejected
    bind(left=0xFFFC)
    _, rejected, _ = machine.call("validate_ordinal_descriptor", len(byte))
    assert rejected
    bind(right=0xFFFC)
    machine.load(SOURCE, byte)
    machine.load(0xFFFC, b"\xa6" * 4)
    _, rejected, _ = transfer("decode_ordinal_descriptor", len(byte), len(byte))
    assert rejected and machine.read(0xFFFC, 4) == b"\xa6" * 4

    print(f"{len(valid)} round trips, {len(malformed)} rejected descriptors, "
          f"{len(compatibility) + 1} compatibility cases and {runtime_checks} range checks passed.")
    print(f"Maximum observed cycles were {max(timings.values()):,} for transfer, "
          f"{compare_peak:,} for compare and {runtime_peak} for a range check.")
    print(f"Comparing two already validated 150-byte rows took {trusted_cycles:,} cycles.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    parser.add_argument("--products", type=Path, help="read zero-page pointers from both signed host maps")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-descriptor-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        maps = [("prototype", 0xFB, 0xFD)]
        if args.products:
            maps = []
            for host in ("standalone", "readyos"):
                layout = read_symbols(args.products / host / "probe.sym")
                maps.append((host, layout["ptr"], layout["aux"]))
        for host, source_ptr, target_ptr in maps:
            image, symbols = build_image(folder, args.acme, source_ptr, target_ptr)
            print(f"{host} ordinal worker is {len(image) - 2} bytes with 8 scratch bytes.")
            machine = Machine(library, image, symbols)
            try:
                verify(machine)
            finally:
                machine.close()


if __name__ == "__main__":
    main()

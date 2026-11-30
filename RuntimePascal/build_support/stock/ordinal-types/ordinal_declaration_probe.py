"""Compile ordinal Pascal declarations using the staged native parser."""

from argparse import ArgumentParser
from pathlib import Path
from struct import iter_unpack
from subprocess import run
from tempfile import TemporaryDirectory

from counted_step_probe import NativeCompiler, read_symbols
from ordinal_descriptor_probe import BYTE_RANGE, ENUM, ENUM_RANGE, WORD_RANGE, descriptor
from schema_probe import ROOT, build_peddle


HERE = Path(__file__).resolve().parent
ENTRIES = (
    "ordinal_parse_start", "declare_ordinal_or_ordinary_type", "read_ordinary_alias_kind",
    "read_ordinal_variable_type", "record_ordinal_variable", "parse_ordinal_variable_initializer",
    "parse_ordinal_initializer_value",
)


def configure(stage):
    run(["patch", "--quiet", "-p1", "-i", HERE / "ordinal-declaration-stage.patch"], cwd=stage, check=True)


def install_worker(compiler, machine, folder, acme):
    source = folder / "ordinal-parse.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    routes = [compiler.layout[name] for name in ENTRIES]
    assert routes == list(range(routes[0], routes[0] + 3 * len(routes), 3))
    native = "".join(f"{name} = ${address:x}\n" for name, address in compiler.layout.items()
                     if name not in ENTRIES)
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source.write_text(native + f"""ordinal_buffer = $e700
ordinal_candidate = $e800
ordinal_parse_work = $e900
ordinal_scratch = $e940
ordinal_source = ptr
ordinal_target = aux
!macro punctuation .char {{
    lda #.char
    jsr expect_char
}}
* = ${routes[0]:04x}
{vectors}
!source "{HERE / 'ordinal-descriptor.asm'}"
!source "{HERE / 'ordinal-declarations.asm'}"
!if * > ordinal_buffer {{ !error "Ordinal fixture worker crosses its descriptor arena" }}
""")
    run([acme, "-f", "cbm", "--strict-segments", "-l", labels, "-o", image, source], cwd=folder, check=True)
    raw = image.read_bytes()
    machine.load(int.from_bytes(raw[:2], "little"), raw[2:])
    machine.symbols.update(read_symbols(labels))
    return len(raw) - 2


def unit(declarations, result="0", *, width="word"):
    return (f"unit Ordinal; interface function Value: {width}; implementation {declarations} "
            f"function Value: {width}; begin Exit({result}) end; end.")


def verify(compiler, machine, baseline):
    layout = machine.symbols
    tested = 0
    positive_cycles = []

    def restore_parse():
        compiler.install(machine, "parser", layout["window"])
        compiler.install(machine, "parse_scanner", layout["parse_scanner_ram"])
        compiler.install(machine, "parse_lookup", layout["parse_lookup_ram"])

    def inspect(source, expected=0):
        restore_parse()
        machine.put("source", source.encode("ascii") + b"\0")
        status, failed, cycles = machine.call("parse", 0, budget=1_000_000)
        assert (failed, status & 255 if failed else 0) == (bool(expected), expected), (source, status & 255)
        return cycles

    def compiled(source):
        restore_parse()
        status, position, result = compiler.compile(machine, source)
        assert status == 0, (source, status, position)
        return result

    def read(name, count=1):
        return machine.read(layout[name], count)

    def rows(*indices):
        result = []
        references = read("ordinal_decl_refs", layout["max_named_declarations"])
        for index in indices:
            reference = references[index]
            assert reference >= 2
            begin = layout["ordinal_buffer"] + reference
            size, root = machine.read(begin - 2, 2)
            result.append((reference, root, machine.read(begin, size)))
        return result

    palette = ("red", "green", "blue")
    source = unit("type Color=(Red,Green,Blue); Alias=Color; var a,b:Alias=Green;",
                  "Blue", width="byte")
    positive_cycles.append(inspect(source))
    assert read("declaration_count") == b"\x05"
    assert read("declaration_types", 5) == b"\xc1\0\0\0\xc1"
    assert list(iter_unpack("<H", read("constant_values", 8)))[1:] == [(0,), (1,), (2,)]
    exact = descriptor(ENUM, 0, 2, "ordinal", "color", palette)
    assert rows(0, 4) == [(2, 2, exact), (2, 2, exact)]
    assert read("var_kinds", 2) == b"\x01\x01"
    assert read("ordinal_var_refs", 2) == b"\x02\x02"
    assert read("initial_work", 4) == b"\x01\0\x01\0"
    compiled(source)
    assert compiler.execute(machine)[0] & 255 == 2
    tested += 1

    source = unit("type Small=5..9; Wide=$00ff..$0102; var lo:Small; hi:Wide=$0102;")
    positive_cycles.append(inspect(source))
    assert rows(0, 1) == [(2, 0, descriptor(BYTE_RANGE, 5, 9)),
                          (9, 0, descriptor(WORD_RANGE, 255, 258))]
    assert read("var_kinds", 2) == b"\1\2"
    assert read("ordinal_var_refs", 2) == b"\x02\x09"
    assert read("initial_work", 4) == b"\x05\0\x02\x01"
    tested += 1

    source = unit("const L=9; H=20; type R=L..H; Letters='A'..'Z'; var a:R=12; b:Letters='C';")
    positive_cycles.append(inspect(source))
    assert rows(2, 3) == [(2, 0, descriptor(BYTE_RANGE, 9, 20)),
                          (9, 0, descriptor(BYTE_RANGE, 65, 90))]
    assert read("initial_work", 4) == b"\x0c\0C\0"
    tested += 1

    source = unit("type Days=(Sun,Mon,Tue,Wed); Window=Mon..Tue; Alias=Window; var Day:Alias;")
    positive_cycles.append(inspect(source))
    week = ("sun", "mon", "tue", "wed")
    exact = descriptor(ENUM_RANGE, 1, 2, "ordinal", "days", week)
    assert rows(5, 6) == [(58, 2, exact), (58, 2, exact)]
    assert read("initial_work", 2) == b"\x01\0"
    tested += 1

    # Type and enum members use the native 16-slot declaration table.
    members = tuple(f"m{index}" for index in range(15))
    source = unit("type One=(" + ",".join(members) + ");", members[-1], width="byte")
    positive_cycles.append(inspect(source))
    assert rows(0) == [(2, 2, descriptor(ENUM, 0, 14, "ordinal", "one", members))]
    assert read("declaration_count") == b"\x10"
    tested += 1

    source = unit("type Plain=byte; Deck=array[2..4] of word; var x:Plain=7; d:Deck;", "x", width="byte")
    result = compiled(source)
    assert read("ordinal_descriptor_count") == b"\0"
    assert read("ordinal_var_refs", 2) == b"\0\0"
    plain = baseline.seed_machine()
    try:
        status, _, reference = baseline.compile(plain, source)
        assert status == 0 and result == reference
    finally:
        plain.close()
    tested += 1

    syntax, limit = layout["err_syntax"], layout["err_limit"]
    invalid = (
        ("type Color=();", syntax),
        ("type Color=(Red,);", syntax),
        ("type Color=(Red red);", syntax),
        ("type Color=(Red,red);", syntax),
        ("type Color=(Color);", syntax),
        ("type Color=(word);", syntax),
        ("type Color=(true);", syntax),
        ("type Color=(false);", syntax),
        ("type Color=(nil);", syntax),
        ("const Red=1; type Color=(red);", syntax),
        ("type R=9..5;", syntax),
        ("type R=1.5;", syntax),
        ("type R=-1..8;", syntax),
        ("type R=8..65536;", limit),
        ("type A=(Red,Green); B=(Blue,Pink); R=Red..Pink;", syntax),
        ("type A=(Red,Green); R=0..Green;", syntax),
        ("type A=(Red,Green); R=Green..Red;", syntax),
        ("type R=4..9; var a:R=3;", limit),
        ("type R=4..9; var a:R=10;", limit),
        ("type A=(Red,Green); var v:A=1;", syntax),
        ("type A=(Red,Green); B=(Blue,Pink); var v:A=Pink;", syntax),
        ("type A=(Red,Green); R=Green..Green; var v:R=Red;", limit),
        ("type R=4..9; var a:reu R;", syntax),
        ("type R=4..9; var a:^R;", syntax),
        ("type R=4..9; var a:array[1..2] of R;", syntax),
        ("type R=4..9; function Illegal(r: R): byte; begin Exit(0) end;", syntax),
        ("type One=(" + ",".join((*members, "m15")) + ");", limit),
        ("type One=(Red,Green,Blue); " + " ".join(f"T{k}=Red..Blue;" for k in range(5)), limit),
    )
    for declarations, error in invalid:
        inspect(unit(declarations), error)
    inspect("unit Ordinal; interface type R=4..9; var a:R; function Value:word; "
            "implementation function Value:word; begin Exit(0) end; end.", syntax)
    inspect("unit Ordinal; interface type R=4..9; function Value:R; "
            "implementation function Value:R; begin Exit(0) end; end.", syntax)
    inspect(unit("type R=4..9; var count:R;"))
    assert rows(0) == [(2, 0, descriptor(BYTE_RANGE, 4, 9))]
    assert read("initial_work", 2) == b"\x04\0"
    print(f"{tested} positive declarations and {len(invalid) + 2} rejected declarations passed. "
          f"A valid declaration also recovered after the failures. "
          f"Maximum positive Parse time was {max(positive_cycles):,} cycles.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-declarations-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for hosted in (False, True):
            host = "readyos" if hosted else "standalone"
            stage = folder / host
            baseline = NativeCompiler(folder / (host + "-baseline"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = NativeCompiler(stage, library, args.acme, hosted=hosted, stepped=False,
                                      configure=configure)
            machine = compiler.seed_machine()
            try:
                size = install_worker(compiler, machine, stage, args.acme)
                print(f"{host} declaration fixture uses {size} worker bytes.")
                verify(compiler, machine, baseline)
            finally:
                machine.close()


if __name__ == "__main__":
    main()

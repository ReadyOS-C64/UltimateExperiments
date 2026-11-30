"""Exercise the staged ordinal assignment parser on native compiler maps."""

from argparse import ArgumentParser
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory

from counted_step_probe import NativeCompiler, read_symbols
from ordinal_declaration_probe import configure as configure_declarations, install_worker
from schema_probe import ROOT, build_peddle


HERE = Path(__file__).resolve().parent
ENTRIES = (
    "parse_ordinal_assignment", "parse_ordinal_variable_operand",
    "parse_ordinal_constant_operand", "lookup_nonordinal_unit_variable",
)


def configure_assignments(stage):
    configure_declarations(stage)
    run(["patch", "--quiet", "-p1", "-i", HERE / "ordinal-assignment-stage.patch"], cwd=stage, check=True)


def install_assignment_worker(compiler, machine, folder, acme):
    declaration_size = install_worker(compiler, machine, folder, acme)
    source = folder / "ordinal-assignment-parse-fixture.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    routes = [compiler.layout[name] for name in ENTRIES]
    assert routes == list(range(routes[0], routes[0] + 3 * len(routes), 3))
    native = "".join(f"{name} = ${address:x}\n" for name, address in machine.symbols.items()
                     if name not in ENTRIES)
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source.write_text(native + f"""* = ${routes[0]:04x}
{vectors}
!source "{HERE / 'ordinal-assignment-parse.asm'}"
!if * > $ec00 {{ !error "Ordinal assignment parser exceeds its flat RAM loan" }}
""")
    run([acme, "-f", "cbm", "--strict-segments", "-l", labels, "-o", image, source], cwd=folder, check=True)
    raw = image.read_bytes()
    machine.load(int.from_bytes(raw[:2], "little"), raw[2:])
    machine.symbols.update(read_symbols(labels))
    return declaration_size, len(raw) - 2


def unit(declarations, body, *, width="word", locals_="", helpers=""):
    return (f"unit Ordinal; interface function Value: {width}; implementation {declarations} "
            f"{helpers} function Value: {width}; {locals_} begin {body} end; end.")


def verify(compiler, machine, baseline):
    layout = machine.symbols

    def restore_parse():
        compiler.install(machine, "parser", layout["window"])
        compiler.install(machine, "parse_scanner", layout["parse_scanner_ram"])
        compiler.install(machine, "parse_lookup", layout["parse_lookup_ram"])

    def read(name, count=1):
        return machine.read(layout[name], count)

    def inspect(source, expected=None):
        restore_parse()
        machine.put("source", source.encode("ascii") + b"\0")
        status, failed, cycles = machine.call("parse", 0, budget=1_000_000)
        position = int.from_bytes(read("error_at", 2), "little")
        assert (failed, status & 255 if failed else None) == (expected is not None, expected), (
            source, status & 255, position)
        return cycles

    def assignments():
        count = read("statement_count")[0]
        widths = read("statement_mid", count)
        targets = read("statement_target", count)
        first = read("statement_first", count)
        end = read("statement_end", count)
        refs = read("ordinal_var_refs", layout["max_vars"])
        for index, kind in enumerate(read("statement_kind", count)):
            target = targets[index]
            if kind == layout["stmt_assign"] and target < len(refs) and refs[target]:
                yield widths[index], target, first[index], end[index]

    def terms(assignment):
        _, _, first, end = assignment
        count = end - first
        fields = ("term_kind", "term_low", "term_high", "term_flags")
        return list(zip(*(machine.read(layout[name] + first, count) for name in fields)))

    exact = "type Shade=(Red,Green,Blue); Color=Shade; var Paint:Color; Spare:Shade=Blue;"
    cycles = inspect(unit(exact, "Paint := Green; Paint := Spare; Exit(0)"))
    updates = list(assignments())
    assert [pair[:2] for pair in updates] == [(1, 0), (1, 0)]
    assert terms(updates[0])[0][:3] == (layout["term_literal"], 1, 0)
    assert terms(updates[1])[0][:3] == (layout["term_variable"], 1, 0)
    assert all(len(terms(update)) == 1 for update in updates)

    subranges = "type Shade=(Red,Green,Blue); Limited=Red..Green; var Narrow:Limited; Wide:Shade=Blue;"
    inspect(unit(subranges, "Narrow := Wide; Wide := Narrow; Narrow := Blue; Exit(0)"))
    updates = list(assignments())
    assert [row[:2] for row in updates] == [(1, 0), (1, 1), (1, 0)]
    assert terms(updates[-1])[0][:3] == (layout["term_literal"], 2, 0)

    numbers = "type Small=1..9; Large=256..500; var Narrow:Small; Wide:Large; src:byte; input:word;"
    inspect(unit(numbers, "Narrow := input + src; Wide := src; Narrow := $0101; Exit(0)"))
    updates = list(assignments())
    assert [row[:2] for row in updates] == [(2, 0), (2, 1), (2, 0)]
    assert terms(updates[0])[0][:3] == (layout["term_variable"], 3, 0)
    assert terms(updates[0])[1][:3] == (layout["term_variable"], 2, 0)
    assert terms(updates[0])[1][3] & layout["term_widened"]
    assert terms(updates[1])[0][3] & layout["term_widened"]
    assert terms(updates[2])[0][:3] == (layout["term_literal"], 1, 1)
    assert read("subscript_promotion") == b"\0"

    helpers = ("function SourceB:byte; begin Exit(3) end; "
               "function SourceW:word; begin Exit(259) end;")
    inspect(unit(numbers, "Narrow := SourceB(); Wide := SourceW(); Exit(0)", helpers=helpers))
    updates = list(assignments())
    assert [row[:2] for row in updates] == [(2, 0), (2, 1)]
    assert terms(updates[0])[0][0] == layout["term_local"]
    assert terms(updates[0])[0][3] & layout["term_widened"]
    assert not terms(updates[1])[0][3] & layout["term_widened"]

    inspect(unit(numbers, "Exit(Narrow)", width="byte"))
    assert not list(assignments())

    syntax = layout["err_syntax"]
    invalid = (
        unit(exact, "Paint := 1; Exit(0)"),
        unit(exact, "Paint := Green + 1; Exit(0)"),
        unit(exact, "Paint := (Green); Exit(0)"),
        unit(exact, "Paint := Green(); Exit(0)"),
        unit(exact, "Paint := Spare; Exit(0)", locals_="var Spare:byte;"),
        unit(exact, "Paint := GetOne(); Exit(0)",
             helpers="function GetOne:byte; begin Exit(1) end;"),
        unit("type Shade=(Red,Green); Other=(Blue,Pink); var Paint:Shade; Some:Other;",
             "Paint := Some; Exit(0)"),
        unit("type Shade=(Red,Green); Other=(Blue,Pink); var Paint:Shade;",
             "Paint := Pink; Exit(0)"),
        unit(exact + " var x:byte;", "x := Green; Exit(0)"),
        unit(exact + " var x:byte;", "x := Paint; Exit(0)"),
        unit(exact, "Exit(Green)", width="byte"),
        unit(exact, "if Paint=Green then Exit(1); Exit(0)"),
        unit(exact, "case Paint of Green:Exit(1) end; Exit(0)"),
        unit(exact, "Exit(Plain(Green))", helpers="function Plain(x:word):word; begin Exit(x) end;"),
        unit(exact + " const Old=Red;", "Exit(Old)"),
        unit(exact + " var p:^byte;", "p := @Paint; Exit(0)"),
        unit(numbers + " p:^byte;", "p := @Narrow; Exit(0)"),
        unit(exact, "for Paint:=Red to Blue do begin end; Exit(0)"),
        unit(numbers, "for Narrow:=1 to 4 do begin end; Exit(0)"),
        unit(exact + " type Small=1..5; var x:Small;", "x := Green; Exit(0)"),
    )
    for source in invalid:
        inspect(source, syntax)

    source = unit("var x:word;", "x := 4; x := x + 1; Exit(x)")
    restore_parse()
    status, _, candidate = compiler.compile(machine, source)
    assert status == 0
    ordinary = baseline.seed_machine()
    try:
        expected, _, reference = baseline.compile(ordinary, source)
        assert expected == 0 and candidate == reference
    finally:
        ordinary.close()

    inspect(unit(exact, "Paint := Green; Exit(0)"))
    assert [row[:2] for row in assignments()] == [(1, 0)]
    print(f"Six positive assignment fixtures, {len(invalid)} nominal/reference rejections, "
          "legacy byte identity and recovery passed.")
    print(f"The nominal member and variable assignment fixture parsed in {cycles:,} cycles.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-assignments-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for hosted in (False, True):
            host = "readyos" if hosted else "standalone"
            stage = folder / host
            baseline = NativeCompiler(folder / (host + "-baseline"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = NativeCompiler(stage, library, args.acme, hosted=hosted, stepped=False,
                                      configure=configure_assignments)
            machine = compiler.seed_machine()
            try:
                _, size = install_assignment_worker(compiler, machine, stage, args.acme)
                print(f"{host} assignment parser uses {size} worker bytes.")
                verify(compiler, machine, baseline)
            finally:
                machine.close()


if __name__ == "__main__":
    main()

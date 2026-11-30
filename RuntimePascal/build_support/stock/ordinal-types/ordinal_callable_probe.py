"""Exercise staged native ordinal callable headers and Parse handoff."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from counted_step_probe import NativeCompiler, read_symbols
from ordinal_assignment_probe import install_assignment_worker, unit
from ordinal_condition_probe import configure_conditions, install_condition_worker
from schema_probe import ROOT, build_peddle


HERE = Path(__file__).resolve().parent
ENTRIES = (
    "reset_ordinal_callable_parse", "read_ordinal_callable_name", "read_ordinal_formal_type",
    "read_ordinal_result_type", "read_public_scalar_header", "read_external_scalar_header",
    "record_ordinal_callable_header", "read_ordinal_formal_operand", "read_ordinal_formal_condition_type",
    "parse_ordinal_local_arguments", "enter_ordinal_scalar_call", "parse_ordinal_actual_expression",
    "parse_ordinal_result_value", "parse_ordinal_flow_value", "read_nominal_ordinal_formal",
)


def apply_callable_patch(stage):
    run(["patch", "--quiet", "-p1", "-i", HERE / "ordinal-callable-stage.patch"], cwd=stage, check=True)


def configure_callables(stage):
    configure_conditions(stage)
    apply_callable_patch(stage)


def install_callable_worker(compiler, machine, stage, acme):
    source = stage / "ordinal-callable-fixture.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    routes = [compiler.layout[name] for name in ENTRIES]
    assert routes == list(range(routes[0], routes[0] + 3 * len(routes), 3))
    definitions = "".join(f"{name} = ${address:x}\n" for name, address in machine.symbols.items()
                          if name not in ENTRIES)
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source.write_text(definitions + f"""
ordinal_actual_refs = $f500
ordinal_callable_work = $f600
* = ${routes[0]:04x}
{vectors}
!source "{HERE / 'ordinal-callable-parse.asm'}"
!if * > $fc00 {{ !error "Ordinal callable parser exceeds its flat RAM loan" }}
!if ordinal_callable_end > ${routes[0]:04x} {{ !error "Callable storage crosses its vectors" }}
!if ordinal_actual_refs+max_terms > ordinal_callable_work {{ !error "Actual refs cross callable storage" }}
""")
    run([acme, "-f", "cbm", "--strict-segments", "-l", labels, "-o", image, source],
        cwd=stage, check=True)
    raw = image.read_bytes()
    machine.load(int.from_bytes(raw[:2], "little"), raw[2:])
    machine.symbols.update(read_symbols(labels))
    return len(raw) - 2


def verify(compiler, machine, baseline):
    layout = machine.symbols

    def read(name, count=1):
        return machine.read(layout[name], count)

    def parse(source, expected=None):
        compiler.install(machine, "parser", layout["window"])
        compiler.install(machine, "parse_scanner", layout["parse_scanner_ram"])
        compiler.install(machine, "parse_lookup", layout["parse_lookup_ram"])
        machine.put("source", source.encode("ascii") + b"\0")
        status, failed, cycles = machine.call("parse", 0, budget=1_000_000)
        location = int.from_bytes(read("error_at", 2), "little")
        assert (failed, status & 255 if failed else None) == (expected is not None, expected), (
            source, status & 255, location)
        return cycles

    def emit():
        compiler.install(machine, "emitter", layout["window"])
        status, failed, _ = machine.call("emit_canonical", 0, budget=1_000_000)
        assert not failed, status & 255
        extent = read("m_size")[0] + 256 * read("code_page")[0]
        return machine.read(layout["meta"], 0x100 + extent)

    def execute(source, expected, seed=()):
        cycles = parse(source)
        width = read("body_types")[0] & layout["signature_type_mask"]
        result = emit()
        words = (*seed, *([0] * (layout["max_vars"] - len(seed))))
        machine.put("near_vars", pack("<" + "H" * len(words), *words))
        value, _ = compiler.execute(machine)
        if width == layout["type_byte"]:
            value &= 255
        assert value == expected, (source, value)
        return result, cycles

    def row(body):
        return tuple(machine.read(layout["ordinal_callable_rows"] + body * 4, 4))

    def actuals():
        for first, reference in enumerate(read("ordinal_actual_refs", layout["max_terms"])):
            if reference:
                byte = read("term_flags", first + 1)[first] & layout["argument_byte"]
                yield first, reference, 1 if byte else 2

    def results(body):
        start = read("body_stmts", body + 1)[body]
        end = read("body_stmt_end", body + 1)[body]
        return [read("statement_mid", statement + 1)[statement]
                for statement in range(start, end)
                if read("statement_kind", statement + 1)[statement] == layout["stmt_result"]]

    shade = "type Shade=(Red,Green,Blue); Middle=Red..Green; Alias=Shade; var Paint:Shade;"
    echo = ("function Echo(x:Alias):Shade; begin Exit(x) end; "
            "function Pick(x:Middle):Alias; begin Pick := Echo(x) end; "
            "function ReadOne(x:Shade):word; begin if x=Green then Exit(7); Exit(0) end;")
    program = unit(shade, "Paint := Echo(Pick(Green)); Exit(ReadOne(Paint))", helpers=echo)
    parse_cycles = parse(program)
    assert row(0) == (0, 0, 0, 0)
    assert row(1) == (2, 0, 0, 2)
    assert row(2) == (50, 0, 0, 2)
    assert row(3) == (2, 0, 0, 0)
    assert results(1) == [1] and results(2) == [1]
    assert sorted((reference, width) for _, reference, width in actuals()) == [(2, 1)] * 3 + [(50, 1)]
    assert [item & layout["signature_arity_mask"] for item in read("body_types", 4)[1:]] == [4, 4, 4]
    execute(program, 7)

    number = "type Small=1..9; Wide=256..1023; var input:word;"
    helpers = ("function Plain(x:word):word; begin Exit(x) end; "
               "function Swap(a,b:Small; c:Wide):Wide; "
               "begin if a<b then Exit(c+a); Exit(c+b) end;")
    program = unit(number, "Exit(Swap(Plain(3),4,input))", helpers=helpers)
    parse(program)
    assert row(2) == (2, 2, 9, 9)
    assert results(2) == [2, 2]
    assert sorted((reference, width) for _, reference, width in actuals()) == [(2, 2), (2, 2), (9, 2)]
    assert read("body_types", 3)[2] == 3 * 4 + layout["type_word"]
    execute(program, 403, (400,))

    helper = "function Pass(p:Middle):Middle; begin Exit(p) end;"
    parse(unit(shade, "Paint := Pass(Blue); Exit(0)", helpers=helper))
    first, reference, width = next(actuals())
    assert (reference, width, read("term_low", first + 1)[first]) == (50, 1, 2)
    parse(unit(number, "Exit(Narrow(input))", width="byte",
               helpers="function Narrow(x:Small):Small; begin Exit(x) end;"))
    assert results(1) == [2]
    assert next(actuals())[1:] == (2, 2)

    forwards = ("function Echo(x:Alias):Shade; forward; "
                "function Echo(y:Shade):Alias; begin Exit(y) end; " + echo[echo.index("function ReadOne"):])
    execute(unit(shade, "Paint := Echo(Green); Exit(ReadOne(Paint))", helpers=forwards), 7)
    duplicate_range = ("function Lift(x:Small):Small; forward; "
                       "function Lift(y:Same):Same; begin Exit(y) end;")
    execute(unit("type Small=1..9; Same=1..9;", "Exit(Lift(5))",
                 width="byte", helpers=duplicate_range), 5)
    enum_case = ("function Classify(x:Shade):word; begin case x of Green:Exit(8); "
                 "else Exit(0) end; Exit(0) end;")
    execute(unit(shade, "Exit(Classify(Green))", helpers=enum_case), 8)

    syntax = layout["err_syntax"]
    other = shade + " type Other=(Low,High);"
    invalid = (
        unit(shade, "Paint := Echo(1); Exit(0)", helpers=echo),
        unit(other, "Paint := Echo(High); Exit(0)", helpers=echo),
        unit(shade, "Paint := Echo(Green)+1; Exit(0)", helpers=echo),
        unit(shade, "Paint := Echo(); Exit(0)", helpers=echo),
        unit(shade, "Exit(Echo(Green))", width="byte", helpers=echo),
        unit(shade, "Exit(ReadOne(Green)+1)",
             helpers="function ReadOne(x:Shade):word; begin Exit(x) end;"),
        unit(shade, "Exit(ReadOne(Green))",
             helpers="function ReadOne(x:Shade):word; begin Exit(Plain(x)) end; "
                     "function Plain(x:word):word; begin Exit(x) end;"),
        unit(shade, "Paint := Echo(Green); Exit(0)",
             helpers="function Echo(x:Shade):Shade; begin Exit(2) end;"),
        unit(other, "Paint := Echo(Green); Exit(0)",
             helpers="function Echo(x:Shade):Other; begin Exit(Low) end;"),
        unit(number, "Exit(Forward(3))",
             helpers="function Forward(x:Small):word; forward; "
                     "function Forward(x:Wide):word; begin Exit(x) end;"),
        unit(number, "Exit(0)",
             helpers="function F(x:Small):word; external Sample.Else;"),
        unit(number, "Exit(0)", helpers="function F(x:Small; p:^word):word; begin Exit(0) end;"),
        ("unit Ordinal; interface type Small=1..9; function Value(x:Small):word; "
         "implementation function Value(x:Small):word; begin Exit(0) end; end."),
        ("unit Ordinal; interface type Small=1..9; function Value:Small; "
         "implementation function Value:Small; begin Exit(2) end; end."),
    )
    for source in invalid:
        parse(source, syntax)

    ordinary = unit("", "Exit(Identity(513))",
                    helpers="function Identity(x:word):word; begin Exit(x) end;")
    result, _ = execute(ordinary, 513)
    assert not list(actuals()) and row(1) == (0, 0, 0, 0)
    plain = baseline.seed_machine()
    try:
        status, _, reference = baseline.compile(plain, ordinary)
        assert status == 0 and result == reference
    finally:
        plain.close()
    print(f"Seven callable fixtures and {len(invalid)} rejections passed; ordinary DLL bytes matched.")
    print(f"The nested nominal forwarding fixture parsed in {parse_cycles:,} cycles.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-callables-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for hosted in (False, True):
            host = "readyos" if hosted else "standalone"
            stage = folder / host
            baseline = NativeCompiler(folder / (host + "-baseline"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = NativeCompiler(stage, library, args.acme, hosted=hosted, stepped=False,
                                      configure=configure_callables)
            machine = compiler.seed_machine()
            try:
                install_assignment_worker(compiler, machine, stage, args.acme)
                install_condition_worker(compiler, machine, stage, args.acme)
                size = install_callable_worker(compiler, machine, stage, args.acme)
                print(f"{host} callable parser uses {size} worker bytes.")
                verify(compiler, machine, baseline)
            finally:
                machine.close()


if __name__ == "__main__":
    main()

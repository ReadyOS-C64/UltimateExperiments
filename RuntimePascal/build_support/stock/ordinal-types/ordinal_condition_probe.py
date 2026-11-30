"""Compile and run staged nominal comparisons and Case via native Pascal."""

from argparse import ArgumentParser
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from counted_step_probe import NativeCompiler, read_symbols
from ordinal_assignment_probe import configure_assignments, install_assignment_worker, unit
from schema_probe import ROOT, build_peddle


HERE = Path(__file__).resolve().parent
ENTRIES = (
    "parse_ordinal_comparison", "infer_ordinal_case_type",
    "parse_ordinal_case_selector", "read_ordinal_case_label",
)


def apply_condition_patch(stage):
    run(["patch", "--quiet", "-p1", "-i", HERE / "ordinal-condition-stage.patch"], cwd=stage, check=True)


def configure_conditions(stage):
    configure_assignments(stage)
    apply_condition_patch(stage)


def install_condition_worker(compiler, machine, stage, acme):
    source = stage / "ordinal-condition-fixture.asm"
    image = source.with_suffix(".prg")
    labels = source.with_suffix(".sym")
    routes = [compiler.layout[name] for name in ENTRIES]
    assert routes == list(range(routes[0], routes[0] + 3 * len(routes), 3))
    definitions = "".join(f"{name} = ${address:x}\n" for name, address in machine.symbols.items()
                          if name not in ENTRIES)
    vectors = "".join(f"    jmp {name}\n" for name in ENTRIES)
    source.write_text(definitions + f"""
!macro punctuation .char {{
    lda #.char
    jsr expect_char
}}
* = ${routes[0]:04x}
{vectors}
!source "{HERE / 'ordinal-condition-parse.asm'}"
!if * > $f400 {{ !error "Ordinal condition parser exceeds its flat RAM loan" }}
""")
    run([acme, "-f", "cbm", "--strict-segments", "-l", labels, "-o", image, source],
        cwd=stage, check=True)
    raw = image.read_bytes()
    machine.load(int.from_bytes(raw[:2], "little"), raw[2:])
    machine.symbols.update(read_symbols(labels))
    return len(raw) - 2


def verify(compiler, machine, baseline):
    layout = machine.symbols

    def parse(source, expected=None):
        compiler.install(machine, "parser", layout["window"])
        compiler.install(machine, "parse_scanner", layout["parse_scanner_ram"])
        compiler.install(machine, "parse_lookup", layout["parse_lookup_ram"])
        machine.put("source", source.encode("ascii") + b"\0")
        status, failed, cycles = machine.call("parse", 0, budget=1_000_000)
        position = int.from_bytes(machine.read(layout["error_at"], 2), "little")
        assert (failed, status & 255 if failed else None) == (expected is not None, expected), (
            source, status & 255, position)
        return cycles

    def emit():
        compiler.install(machine, "emitter", layout["window"])
        status, failed, _ = machine.call("emit_canonical", 0, budget=1_000_000)
        assert not failed, status & 255
        size = machine.read(layout["m_size"], 1)[0] + 0x100 * machine.read(layout["code_page"], 1)[0]
        return machine.read(layout["meta"], 0x100 + size)

    def execute(source, expected, *, initials=()):
        cycles = parse(source)
        result = emit()
        # The fixture's native relocator omits registry initialization.
        # Seed the declared initials before entering the emitted routine.
        words = (*initials, *([0] * (layout["max_vars"] - len(initials))))
        machine.put("near_vars", pack("<" + "H" * len(words), *words))
        assert compiler.execute(machine)[0] == expected, source
        return result, cycles

    declarations = "type Shade=(Red,Green,Blue); Mid=Red..Green; Level=(Low,High);"
    pairs = (
        ("Red = Red", 1), ("Red = Blue", 0),
        ("Red <> Blue", 1), ("Green <> Green", 0),
        ("Red < Green", 1), ("Blue < Green", 0),
        ("Green <= Green", 1), ("Blue <= Red", 0),
        ("Blue > Green", 1), ("Green > Blue", 0),
        ("Green >= Green", 1), ("Red >= Blue", 0),
    )
    for condition, expected in pairs:
        execute(unit(declarations, f"if {condition} then Exit(1); Exit(0)"), expected)

    variables = declarations + " var Paint:Mid=Green; Spare:Shade=Blue; Power:Level=High;"
    execution_cases = (
        ("if (Paint) < (Spare) then Exit(3); Exit(0)", 3, (1, 2, 1)),
        ("if not (Paint > Green) and ((Paint) <= Spare) then Exit(5); Exit(0)", 5, (1, 2, 1)),
        ("if Paint < Green or Spare >= Blue then Exit(6); Exit(0)", 6, (1, 2, 1)),
        ("case (Paint) of Red,Green:Exit(17); Blue:Exit(23); else Exit(33) end; Exit(0)", 17, (1, 2, 1)),
        ("case (Spare) of Red,Green:Exit(17); Blue:Exit(23); else Exit(33) end; Exit(0)", 23, (1, 2, 1)),
        ("case Green of Red:Exit(2); else Exit(9) end; Exit(0)", 9, (1, 2, 1)),
        ("case Paint of Green:begin case Power of Low:Exit(10); High:Exit(29) end end; "
         "Red:Exit(30); else Exit(0) end; Exit(0)", 29, (1, 2, 1)),
        ("case Paint of Green:begin case Power of Low:Exit(10); High:Exit(29) end end; "
         "Red:Exit(30); else Exit(0) end; Exit(0)", 30, (0, 2, 1)),
    )
    run_cycles = []
    for body, expected, initials in execution_cases:
        _, cycles = execute(unit(variables, body), expected, initials=initials)
        run_cycles.append(cycles)

    syntax = layout["err_syntax"]
    invalid = (
        "if Red = Low then Exit(1); Exit(0)",
        "if Paint >= Power then Exit(1); Exit(0)",
        "if (Paint) < 2 then Exit(1); Exit(0)",
        "if 2 > Spare then Exit(1); Exit(0)",
        "if Green + 1 = Blue then Exit(1); Exit(0)",
        "if Green = Blue + 1 then Exit(1); Exit(0)",
        "if Red = true then Exit(1); Exit(0)",
        "case Paint of 1:Exit(1) end; Exit(0)",
        "case Paint of Low:Exit(1) end; Exit(0)",
        "case Paint of Spare:Exit(1) end; Exit(0)",
        "case Paint of Green,Green:Exit(1) end; Exit(0)",
        "case Paint of Green:Exit(1); Green:Exit(2) end; Exit(0)",
        "case 1 of Green:Exit(1) end; Exit(0)",
        "case Paint + 1 of Green:Exit(1) end; Exit(0)",
        "case Paint of Green + 1:Exit(1) end; Exit(0)",
        "case Paint of Green:begin case Power of Green:Exit(1) end end; else Exit(0) end; Exit(0)",
    )
    for body in invalid:
        parse(unit(variables, body), syntax)
    parse(unit(variables, "if Green = Paint then Exit(1); Exit(0)", locals_="var Green:byte;"), syntax)

    ordinary = unit("var x:word;", "x:=2; if x=2 then case x of 2:Exit(7); else Exit(3) end; Exit(0)")
    result, _ = execute(ordinary, 7)
    plain = baseline.seed_machine()
    try:
        status, _, reference = baseline.compile(plain, ordinary)
        assert status == 0 and result == reference
    finally:
        plain.close()
    print(f"{len(pairs) + len(execution_cases)} nominal condition and Case programs executed. "
          f"{len(invalid) + 1} invalid programs were rejected and primitive DLL bytes matched the baseline.")
    print(f"Maximum Parse time for the nominal variable and Case fixtures was {max(run_cycles):,} cycles.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-ordinal-conditions-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for hosted in (False, True):
            host = "readyos" if hosted else "standalone"
            stage = folder / host
            baseline = NativeCompiler(folder / (host + "-baseline"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = NativeCompiler(stage, library, args.acme, hosted=hosted, stepped=False,
                                      configure=configure_conditions)
            machine = compiler.seed_machine()
            try:
                _, assignment_size = install_assignment_worker(compiler, machine, stage, args.acme)
                condition_size = install_condition_worker(compiler, machine, stage, args.acme)
                print(f"{host} uses {assignment_size} assignment and {condition_size} condition worker bytes.")
                verify(compiler, machine, baseline)
            finally:
                machine.close()


if __name__ == "__main__":
    main()

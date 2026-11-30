"""Compile and execute stepped Pascal loops with both native compiler maps."""

from argparse import ArgumentParser
from pathlib import Path
from re import findall
from shutil import copytree
from struct import iter_unpack
from subprocess import run
from tempfile import TemporaryDirectory

from schema_probe import Machine, ROOT, build_peddle


HERE = Path(__file__).resolve().parent
FIXTURE_FOR_RAM = 0xD100


def read_symbols(path):
    return {name: int(address, 16) for name, address in findall(
        r"^\s*(\w+)\s*=\s*\$([0-9a-f]+)", path.read_text(), flags=8)}


class NativeCompiler:
    def __init__(self, folder, library, acme, *, hosted, stepped, configure=None):
        copytree(ROOT / "src", folder / "src")
        if stepped:
            run(["patch", "--quiet", "-p1", "-i", str(HERE / "counted-step.patch")],
                cwd=folder, check=True)
        if configure:
            configure(folder)
        relocate_entire_fixture = stepped and not configure
        if relocate_entire_fixture:
            main = folder / "src/main.asm"
            source = main.read_text().replace(
                "!pseudopc for_parser_ram {", f"!pseudopc ${FIXTURE_FOR_RAM:04x} {{")
            # Keep the adjacent runtime workers in their real windows. The
            # Peddle fixture copies the larger parser seed independently.
            placement = '!if for_parser_ram+for_parser_size > array_reference_ram { !error "counted-loop parser overlaps reference helpers" }\n'
            assert source.count(placement) == 1
            main.write_text(source.replace(placement, ""))
        raw, symbols = folder / "compiler.prg", folder / "compiler.sym"
        args = ["-Dhosted=1"] if hosted else []
        run([acme, *args, "-f", "cbm", "--strict-segments", "-l", str(symbols),
             "-o", str(raw), "src/main.asm"], cwd=folder, check=True)
        self.layout = read_symbols(symbols)
        self.data = raw.read_bytes()
        self.origin = int.from_bytes(self.data[:2], "little") - 2
        self.library = library
        self.for_address = FIXTURE_FOR_RAM if relocate_entire_fixture else self.layout["for_parser_ram"]

    def image(self, address, size):
        offset = address - self.origin
        return self.data[offset:offset + size]

    def install(self, machine, seed, address):
        begin = self.layout["seed_" + seed]
        end = self.layout["end_" + seed]
        machine.load(address, self.image(begin, end - begin))

    def seed_machine(self):
        layout = self.layout
        machine = Machine(self.library, self.data[:layout["boot_stream"] - self.origin], dict(layout))
        records = list(iter_unpack("<HHH", self.data[layout["boot_manifest"] - self.origin:]))
        for address, start, size in records[2:]:
            if start == layout["seed_for_parser"]:
                address = self.for_address
            elif layout["boot_mid_stage"] <= address < layout["boot_mid_stage"] + 0x800:
                address += layout["for_parser_ram"] - layout["boot_mid_stage"]
            elif layout["boot_high_stage"] <= address < layout["boot_high_stage"] + 0x800:
                address += layout["compiler_high_ram"] - layout["boot_high_stage"]
            elif layout["boot_upper_stage"] <= address < layout["boot_upper_stage"] + 0x200:
                address += layout["record_init_helpers_ram"] - layout["boot_upper_stage"]
            if start != layout["seed_asm_macro_control"]:
                machine.load(address, self.image(start, size))
        self.install(machine, "parser", layout["window"])
        self.install(machine, "parse_scanner", layout["parse_scanner_ram"])
        self.install(machine, "parse_lookup", layout["parse_lookup_ram"])
        machine.put("source_limit_page", b"\x09")
        # The fixture starts with an empty execution pool and flat RAM.
        machine.put("park_compiler_tables", b"\x60")
        machine.put("current_slot", b"\x00")
        return machine

    def compile(self, machine, source):
        machine.put("source", source.encode("ascii") + b"\0")
        status, failed, _ = machine.call("parse", 0, budget=1_000_000)
        if failed:
            position = int.from_bytes(machine.read(self.layout["error_at"], 2), "little")
            return status & 255, position, None
        self.install(machine, "emitter", self.layout["window"])
        status, failed, _ = machine.call("emit_canonical", 0, budget=1_000_000)
        assert not failed, (source, status & 255)
        size = machine.read(self.layout["m_size"], 1)[0]
        size += 0x100 * machine.read(self.layout["code_page"], 1)[0]
        return 0, 0, machine.read(self.layout["meta"], 0x100 + size)

    def execute(self, machine):
        layout = self.layout
        address = layout["object"]
        code = bytearray(machine.read(address, 0x200))
        count = machine.read(layout["m_relocs"], 1)[0]
        relocs = machine.read(layout["reloc_work"], count * 2)
        for operand, kind in iter_unpack("BB", relocs):
            if kind & layout["rel_second_page"]:
                operand += 256
                kind ^= layout["rel_second_page"]
            if kind == layout["rel_near_var"]:
                code[operand + 1] = layout["near_vars"] >> 8
            elif kind == layout["rel_word_inc"]:
                code[operand + 1] = layout["near_vars"] >> 8
                code[operand + 5] = code[operand] + 1
                code[operand + 6] = layout["near_vars"] >> 8
            elif kind in (0, layout["rel_jump"], layout["rel_local_call"]):
                code[operand + 1] += address >> 8
            elif kind == layout["rel_stack_guard"]:
                code[operand:operand + 2] = layout["check_routine_stack"].to_bytes(2, "little")
            else:
                raise AssertionError(f"unexpected relocation ${kind:02x} at ${operand:03x}")
        machine.load(address, bytes(code))
        machine.symbols["program"] = address + machine.read(layout["exports"] + 9, 1)[0]
        result, _, cycles = machine.call("program", 0, budget=150_000)
        return result, cycles


def unit(body, declarations="var i: word; n: word;", local="", helper=""):
    return (f"unit Steps; interface function Value: word; implementation {declarations} "
            f"{helper} function Value: word; {local} begin {body} end; end.")


def native_cases(compiler, baseline):
    word = "var i: word; n: word;"
    byte = "var i: byte; n: word;"
    for declarations, header, expected in (
        (word, "2 to 8 step 2", 4),
        (word, "8 downto 2 step 2", 4),
        (word, "$fff0 to $ffff step 10", 2),
        (word, "15 downto 0 step 10", 2),
        (word, "$fffe to $ffff", 2),
        (word, "1 downto 0", 2),
        (word, "1 to 2 step $ff00", 1),
        (word, "0 to $ffff step $ffff", 2),
        (word, "$ffff downto 0 step $ffff", 2),
        (word, "2 to 1 step 2", 0),
        (word, "1 downto 2 step 2", 0),
        (byte, "254 to 255 step 2", 1),
        (byte, "254 to 255 step 1", 2),
        (byte, "3 downto 0 step 2", 2),
        (byte, "0 to 255 step 255", 2),
        ("const Size: word = 2; " + word, "0 to 4 step Size", 3),
        (word, "0 to 4 step (2+1)", 2),
        (word, "0 to 4 step %10", 3),
    ):
        source = unit(f"n := 0; for i := {header} do n := n + 1; Value := n", declarations)
        check(compiler, source, expected)

    for source, expected in (
        (unit("n := 0; for i := 2 to 8 step 2 do n := n + i; Value := n"), 20),
        (unit("n := 0; for i := 8 downto 2 step 2 do n := n + i; Value := n"), 20),
        (unit("for i := 4 to 9 step 3 do n := n + 1; Value := i"), 7),
        (unit("for i := 9 downto 4 step 3 do n := n + 1; Value := i"), 6),
        (unit("n := 0; for i := 6 downto 0 step 3 do for j := 0 to 5 step 2 "
              "do n := n + 1; Value := n", "var i, j, n: word;"), 9),
        (unit("n := 0; for i := 0 to 4 step 2 do case i of "
              "2: n := n + 1; else n := n + 2 end; Value := n"), 5),
        (unit("n := 0; for i := 0 to 8 step 2 do begin if i = 2 then continue; "
              "if i = 6 then break; n := n + 1 end; Value := n"), 2),
        (unit("n := 0; for i := 2 downto 1 step 2 do begin n := n + i; "
              "continue end; Value := n"), 2),
        (unit("n := 0; for i := 0 to Finish step 2 do n := n + 1; Value := n",
              helper="function Finish: word; begin n := n + 100; Finish := 4 end;"), 103),
        (unit("n := 0; for i := 0 to 4 step 2 do n := n + i; Value := n",
              "var n: word;", "var i: word;"), 6),
    ):
        check(compiler, source, expected)

    # This body is large enough to relax both the entry exit and back edge.
    source = unit("n := 0; for i := 0 to 4 step 2 do begin "
                  + "; ".join(["n := n + 1"] * 28)
                  + " end; Value := n")
    candidate = check(compiler, source, 84)
    assert len(candidate) > 512

    for declarations, header, failure in (
        (word, "2 to 1 step 0", "err_syntax"),
        (byte, "1 to 255 step 256", "err_limit"),
        (word, "1 to 10 step n", "err_syntax"),
        (word, "1 downto 0 step -1", "err_syntax"),
    ):
        source = unit(f"n := 0; for i := {header} do n := n + 1; Value := n", declarations)
        machine = compiler.seed_machine()
        try:
            error, position, candidate = compiler.compile(machine, source)
            assert candidate is None and error == compiler.layout[failure], source
            if header.endswith("step 0"):
                assert source[position:] == "0 do n := n + 1; Value := n end; end.", position
        finally:
            machine.close()

    for direction in ("1 to 3", "3 downto 1"):
        ordinary = unit(f"n := 0; for i := {direction} do n := n + 1; Value := n")
        explicit_one = ordinary.replace(" do ", " step 1 do ")
        before = check(baseline, ordinary, 3)
        assert check(compiler, ordinary, 3) == before
        assert check(compiler, explicit_one, 3) == before


def check(compiler, source, expected):
    machine = compiler.seed_machine()
    try:
        error, position, candidate = compiler.compile(machine, source)
        assert error == 0 and candidate is not None, (error, position, source)
        result, _ = compiler.execute(machine)
        assert result == expected, (result, expected, source)
        return candidate
    finally:
        machine.close()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-counted-step-") as temporary:
        folder = Path(temporary)
        library = build_peddle(folder, args.peddle)
        for hosted, host in ((False, "standalone"), (True, "ReadyOS")):
            baseline = NativeCompiler(folder / (host + "-base"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = NativeCompiler(folder / host, library, args.acme, hosted=hosted, stepped=True)
            native_cases(compiler, baseline)
            growth = compiler.layout["for_parser_size"] - baseline.layout["for_parser_size"]
            print(f"{host}: step and legacy fixtures passed. Counted-loop seed grows {growth} bytes.")


if __name__ == "__main__":
    main()

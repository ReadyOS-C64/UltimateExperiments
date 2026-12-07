"""Verify checked private array domains in a packaged release."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from shutil import copyfile
from subprocess import Popen, STDOUT
from tempfile import TemporaryDirectory

from acceptance_vice import enter, release, run_export
from build_timing_vice import Stopwatch, build_once, local_port, run_diskless, watch_iec
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


CASES = {
    "unit": ("""unit Domains; interface function Value: word;
implementation type Span = 300..302; Vec = array[Span] of word; Alias = Vec;
var A: Alias; function Value: word;
begin A[302] := $3412; Exit(A[302]) end; end.
""", "3412"),
    "local": ("""unit Domains; interface function Value: word;
implementation type Span = 256..258; Vec = array[Span] of word; Alias = Vec;
function Value: word; var A: Alias; I: Span = 257;
begin A[I] := $2345; Exit(A[257]) end; end.
""", "2345"),
    "inline": ("""unit Domains; interface function Value: byte;
implementation type Span = 5..7;
function Value: byte; var A: array[Span] of byte;
begin A[5] := $34; A[7] := $12; Exit(A[5]+A[7]) end; end.
""", "46"),
    "compat": ("""unit Domains; interface function Value: word;
implementation const Size = 3;
var Items: array[Size] of word = (2,3,4);
    Range: array[Size+1..Size+3] of word = (5,6,7);
function Value: word; begin Exit(Items[2]+Range[4]) end; end.
""", "0009"),
    "guard": ("""unit Domains;
interface function Value: word; function Before: word; function After: word;
implementation type Span = 300..302;
var A: array[Span] of word = ($1234,$2345,$3456); I: word = 299;
function Value: word; begin Exit(A[300]+A[302]) end;
function Before: word; begin Exit(A[I]) end;
function After: word; begin A[I+4] := 7; Exit(A[300]) end;
end.
""", "468A"),
    "enum": ("""unit Domains; interface function Value: byte;
implementation type Shade = (Red,Green); Vector = array[Shade] of byte;
var A: Vector;
function Value: byte; begin Exit(A[Red]) end; end.
""", None),
}


NOMINAL = """unit Domains; interface function Value: word; function Outside: word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word; Alias=Deck;
var A: Alias; Index: Shade = Blue;
function Value: word;
begin A[Green] := $1234; A[Index] := $2345; Exit(A[Blue]+A[Green]) end;
function Outside: word;
begin Exit(A[Red]) end;
end.
"""

FRAME = """unit Domains; interface function Value: word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word; Alias=Deck;
function First(Salt:word):word;
var A:Alias; I:Shade=Green;
begin A[I] := Salt + A[Green]; Exit(A[I]) end;
function Second:word;
var B:array[1..2] of word;
begin B[1] := $0300; Exit(B[1]) end;
function Value:word;
begin Exit(First($70)+Second()+First($0F)) end;
end.
"""
REFERENCE = """unit Domains; interface function Value: word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word; Alias=Deck;
procedure Touch(var Cell:word); begin Cell := $3456 end;
function Value:word;
var A:Alias;
begin Touch(A[Blue]); Exit(A[Blue]) end;
end.
"""
MIXED = """unit Domains; interface function Value: word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word;
function Value:word;
var A:Deck; I:Shade;
begin
  for I := Green to Blue do A[I] := Ord(I);
  I := Green;
  I := Succ(I);
  Exit(A[I]*16+A[Green]);
end;
end.
"""

VAR_INDEX = """unit Domains; interface function Value:word;
implementation type Shade=(Red, Green, Blue);
Tint=Green..Blue; Deck=array[Tint] of word;
var UnitDeck:Deck;
function FromVar(var Cursor:Shade):word;
var Local:Deck;
begin Local[Cursor] := $1234; Exit(Local[Green]) end;
function GetValue(Cursor:Shade):word;
begin Exit(UnitDeck[Cursor]) end;
function Value:word;
var Cursor:Shade=Green;
begin UnitDeck[Green] := 2; Exit(FromVar(Cursor)+GetValue(Cursor)) end;
end.
"""

BORROW = """unit Domains; interface function Value:word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word; Alias=Deck;
procedure Touch(var Cells:array of word); begin Cells[0] := $3456 end;
function Value:word;
var A:Alias;
begin Touch(A); Exit(A[Blue]) end;
end.
"""
COPY = """unit Domains; interface function Value:word;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of word; Alias=Deck;
function Value:word;
var A:Alias; B:array[1..2] of word;
begin A[Green] := $3456; B := A; Exit(B[1]) end;
end.
"""
BOUNDS = """unit Domains; interface function Value:byte; function Before:byte;
implementation type Shade=(Red, Green, Blue, Amber);
Tint=Green..Blue; Deck=array[Tint] of byte; Alias=Deck;
function Value:byte;
var A:Alias;
begin A[Green] := 53; Exit(A[Green]) end;
function Before:byte;
var B:Alias;
begin B[Red] := 7; Exit(0) end;
end.
"""
RECORD_ELEMENTS = """unit Domains; interface function Value: word;
implementation type Shade=(Red, Green, Blue, Amber); Tint=Green..Blue;
Row=record Item:word end;
Deck=array[Tint] of Row; var A:Deck;
function Value:word; begin Exit(1) end;
end.
"""
FIXED_ACTUAL = """unit Domains; interface function Value:word;
implementation type Shade=(Red, Green, Blue, Amber); Tint=Green..Blue;
Nominal=array[Tint] of word; Plain=array[1..2] of word;
function First(Items:Plain):word; begin Exit(Items[1]) end;
function Value:word;
var A:Nominal;
begin A[Green] := $3456; Exit(First(A)) end;
end.
"""
FIXED_RESULT = """unit Domains; interface function Value:word;
implementation type Shade=(Red, Green, Blue, Amber); Tint=Green..Blue;
Nominal=array[Tint] of word; Plain=array[1..2] of word;
function Make:Plain;
var A:Nominal;
begin A[Green] := $3456; Exit(A) end;
function Value:word;
var B:Plain;
begin B := Make(); Exit(B[1]) end;
end.
"""

NOMINAL_CASES = {
    "nominal-unit": (NOMINAL, "3579"),
    "nominal-frame": (FRAME, "037F"),
    "nominal-reference": (REFERENCE, "3456"),
    "nominal-mixed": (MIXED, "0021"),
    "nominal-var-index": (VAR_INDEX, "1236"),
    "nominal-bounds": (BOUNDS, "35"),
    "nominal-wrong-owner": (
        FRAME.replace("Tint=Green", "Other=(Off, On); Tint=Green")
             .replace("A[I] := Salt", "A[On] := Salt"), None,
    ),
    "nominal-raw-index": (FRAME.replace("A[I] := Salt", "A[1] := Salt"), None),
    "nominal-public": (
        NOMINAL.replace("implementation type Shade", "type Shade")
               .replace("var A:", "implementation\nvar A:"), None,
    ),
    "nominal-record-elements": (RECORD_ELEMENTS, None),
    "record-elements": (RECORD_ELEMENTS.replace("array[Tint]", "array[1..2]"), "0001"),
    "nominal-borrow": (BORROW, None),
    "nominal-copy": (COPY, None),
    "nominal-copy-destination": (COPY.replace("B := A", "A := B"), None),
    "nominal-value-actual": (FIXED_ACTUAL, None),
    "nominal-result": (FIXED_RESULT, None),
}

CASES.update(NOMINAL_CASES)


def main():
    parser = ArgumentParser()
    parser.add_argument("products", type=Path)
    parser.add_argument("host", choices=("standalone", "readyos"))
    parser.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    parser.add_argument("--case", choices=CASES, default="unit")
    args = parser.parse_args()
    symbols = symbols_for(args.products / args.host / "probe.prg")
    assert symbols["ordinal_array_domains"] == 1
    if args.case in NOMINAL_CASES:
        assert symbols.get("ordinal_array_nominal"), "This fixture requires private enum-indexed arrays"
    if args.case == "nominal-mixed":
        assert symbols.get("ordinal_typed_loops") and symbols.get("ordinal_step_stock")
    if args.case == "nominal-var-index":
        assert symbols.get("ordinal_var_stock"), "This fixture requires private checked var parameters"
    with TemporaryDirectory(prefix="rp-array-domains-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(args.products / "runtimepascal.d81", disk)
        source = folder / "domains.pas"
        code, expected = CASES[args.case]
        if args.case == "enum" and symbols.get("ordinal_array_nominal"):
            expected = "00"
        source.write_bytes(code.replace("\n", "\r").encode())
        disk_command(disk, "-write", source, "domains.pas,s")
        binary_port, text_port = local_port(), local_port()
        command = [environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound",
                   f"-{args.standard}", "-reu", "-reusize", "256", "-drive8type", "1581",
                   "-drive8truedrive", "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
                   f"ip4://127.0.0.1:{binary_port}", "-remotemonitor", "-remotemonitoraddress",
                   f"ip4://127.0.0.1:{text_port}"]
        with (args.products.parent / f"vice-{args.host}-{args.standard}-{args.case}.log").open("w") as log, Popen(
            command, stdout=log, stderr=STDOUT
        ) as process:
            try:
                with connect(binary_port, process) as binary, connect(text_port, process) as text:
                    monitor, watch = Monitor(binary), Stopwatch(text)
                    enter(monitor, symbols, ready_timeout=90)
                    disk_action(monitor, symbols, 0x89, b"DOMAINS.PAS", "SOURCE LOADED")
                    serial = watch_iec(monitor, watch)
                    watch.detach_disk()
                    start = watch.breakpoint(symbols["build_editor_source"])
                    try:
                        result, _ = build_once(monitor, symbols, watch, start, serial_breakpoints=serial)
                    except AssertionError as error:
                        rejected = f"ERROR ${symbols['err_syntax']:02X}"
                        if expected is not None or rejected not in str(error):
                            raise
                        assert monitor.memory(symbols["module_count"]) == b"\0"
                        print(f"{args.host} {args.standard} rejected {args.case} without drive 8")
                        return
                    assert expected is not None, f"{args.case} published unexpectedly"
                    run_diskless(monitor, symbols, watch, serial, expected)
                    if args.case == "guard":
                        for export in (b"BEFORE\r", b"AFTER\r"):
                            run_export(monitor, symbols, export, "ERROR $16 0000")
                        run_diskless(monitor, symbols, watch, serial, expected)
                    if args.case == "nominal-bounds":
                        run_export(monitor, symbols, b"BEFORE\r", "ERROR $16 0000")
                    if args.case == "nominal-unit":
                        run_export(monitor, symbols, b"OUTSIDE\r", "ERROR $16 0000")
                    if args.case in ("nominal-unit", "nominal-frame"):
                        release(monitor, symbols)
                        run_diskless(monitor, symbols, watch, serial, expected)
                    print(f"{args.host} {args.standard} {args.case}, diskless: {expected}", result)
            finally:
                process.terminate()


if __name__ == "__main__":
    main()

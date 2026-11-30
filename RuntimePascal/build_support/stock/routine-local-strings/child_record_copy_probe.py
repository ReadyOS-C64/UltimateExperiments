"""Verify whole-child copies in the native compiler."""
from argparse import ArgumentParser
from os import environ
from pathlib import Path

from acceptance_vice import build, enter, release, run, run_export
from array_var_probe import install_sources
from packed_array_vice import resume_launcher
from probe import frame_companion, nested_companion, probe_disk
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for

TYPES = """type
  Part = record tag: byte; data: word end;
  Alias = Part;
  Box = record pre: byte; item: Alias; post: byte end;
  Outer = record lead: byte; nest: Box; tail: word end;
"""


def fixture(unit, module, local, body, *, extra=""):
    return (f"unit {unit};\ninterface function Value: word;\nimplementation\n"
            + TYPES + extra + "\n" + module
            + "\nfunction Value: word;\n" + local + "\nbegin\n"
            + body + "\nend;\nend.\n")


CASES = {
    "partown": (fixture(
        "PartOwn",
        """var pad: array[252] of byte;
  first: Outer = (4, (7, (9, $1234), 8), $1100);
  second: Outer = (6, (4, (3, $3234), 5), $4400);
  temp: Part;""", "",
        """  first.nest.item := second.nest.item;
  second.nest.item := second.nest.item;
  temp := first.nest.item;
  first.nest.item := temp;
  if first.nest.post <> 8 then Exit(1);
  if temp.tag <> 3 then Exit(2);
  Exit(first.nest.item.data)""",
    ), "3234"),
    "partfr": (fixture(
        "PartFr", "",
        """var first: Outer = (5, (7, (9, $2234), 8));
  other: Part = (4, $4422);""",
        """  first.nest.item := other;
  other := first.nest.item;
  first.nest.item := first.nest.item;
  if first.nest.pre <> 7 then Exit(1);
  if other.tag <> 4 then Exit(2);
  Exit(first.nest.item.data + other.data)""",
    ), "8844"),
    "partmix": (fixture(
        "PartMix",
        """var first: Outer = (4, (7, (9, $1234), 8), $1100);
  second: Outer;""",
        "var local: Outer = (6, (4, (3, $2345), 5), $4400);",
        """  first.nest.item := local.nest.item;
  local.nest.item.data := $2300;
  local.nest.item := first.nest.item;
  second.nest.item := local.nest.item;
  if local.nest.post <> 5 then Exit(1);
  if second.nest.item.tag <> 3 then Exit(2);
  Exit(second.nest.item.data)""",
    ), "2345"),
    "partrow": (fixture(
        "PartRow",
        """var calls: word;
  boxes: array[3..4] of Outer =
    ((4, (7, (3, $4050), 8)), (6, (1, (2, $2211), 5)));
function Pick: word;
begin calls := calls + 1; Exit(calls + 2) end;""", "",
        """  calls := 0;
  boxes[Pick()].nest.item := boxes[Pick()].nest.item;
  if calls <> 2 then Exit(1);
  if boxes[3].nest.post <> 8 then Exit(2);
  if boxes[3].nest.item.tag <> 2 then Exit(3);
  Exit(boxes[3].nest.item.data)""",
    ), "2211"),
    "partptr": (fixture(
        "PartPtr",
        """var one: Outer = (4, (7, (3, $4050), 8));
  boxes: array[3..4] of Outer;
  route: ^Outer;""",
        "var local: ^Outer;",
        """  route := @one;
  local := @boxes[4];
  local^.nest.item := route^.nest.item;
  Exit(local^.nest.item.data)""",
    ), "4050"),
    "partpfr": (fixture(
        "PartPfr", "var one: Outer = (5, (1, (8, $6012), 9));",
        "var local: ^Outer; fr: Box;",
        """  local := @one;
  fr.item := local^.nest.item;
  fr.item.data := $6412;
  local^.nest.item := fr.item;
  if one.nest.post <> 9 then Exit(1);
  Exit(one.nest.item.data)""",
    ), "6412"),

    "partpr": (fixture(
        "PartPr",
        """var one: Outer = (4, (7, (3, $4050), 8));
  bins: array[3..4] of Outer = ((), (7, (4, (3, $5678))));
  route: ^Outer;""", "",
        """  route := @one;
  bins[3].nest.item := route^.nest.item;
  route^.nest.item := bins[4].nest.item;
  if bins[3].nest.item.tag <> 3 then Exit(1);
  Exit(one.nest.item.data)""",
    ), "5678"),
    "partbad": (fixture(
        "PartBad", """var aim: Outer = (4, (7, (3, $1234), 8));
  nilptr: ^Outer; rows: array[3..4] of Outer;
procedure BadSrc;
begin aim.nest.item := nilptr^.nest.item end;
procedure BadDst;
begin nilptr^.nest.item := aim.nest.item end;
procedure BadRow;
begin aim.nest.item := rows[5].nest.item end;""", "",
        "  Exit(aim.nest.item.data)",
    ).replace("interface function Value: word;", """interface
  function Value: word;
  procedure BadSrc; procedure BadDst; procedure BadRow;"""), "1234"),
}
NEGATIVE = {
    "parttype": fixture("PartType", "var a: Box; b: Twin;", "",
                         "  a.item := b;", extra="type Twin = record tag: byte; data: word end;"),
    "partmiss": fixture("PartMiss", "var a: Box; b: Box;", "", "  a.item.none := b.item;"),
    "partleaf": fixture("PartLeaf", "var a: Box; b: Box;", "", "  a.item := b.item.data;"),
    "partvalu": fixture("PartValu", "var a: Box;", "", "  Exit(a.item);"),
}


def unload_readyos_case(monitor, symbols):
    monitor.keyboard(bytes((symbols["key_unload_dll"],)))
    monitor.wait_state(symbols["module_count"], b"\0")


def checks(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, value) in CASES.items():
        build(monitor, symbols, (name.upper() + ".PAS").encode())
        run(monitor, value)
        release(monitor, symbols)
        run(monitor, value)
        disk_action(monitor, symbols, symbols["key_save_dll"],
                    (name.upper() + ".RPD").encode(), "DLL SAVED")
        print(f"{name} returned ${value} before and after REU restore.", flush=True)
        if "readyos_token" in symbols and name != "partbad":
            unload_readyos_case(monitor, symbols)
    for routine in (b"BADSRC\r", b"BADDST\r", b"BADROW\r"):
        run_export(monitor, symbols, routine, "ERROR $16 0000")
        run_export(monitor, symbols, b"VALUE\r", "RESULT $1234")
    print("Nil handles and an invalid row left the target field intact.", flush=True)
    captured = tuple(monitor.memory(symbols[k], 8) for k in ("module_sum", "module_sum_hi"))
    for name in NEGATIVE:
        disk_action(monitor, symbols, 0x89, (name.upper() + ".PAS").encode(), "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes([symbols["err_syntax"]]))
        assert tuple(monitor.memory(symbols[k], 8) for k in ("module_sum", "module_sum_hi")) == captured
        print(name + " was rejected and the running library was preserved.", flush=True)
    run_export(monitor, symbols, b"VALUE\r", "RESULT $1234")
    if "record_copy_packet_pages" in symbols:
        resume_launcher(monitor)
        build(monitor, symbols, b"PARTBAD.PAS")
        run(monitor, "1234")
        print("ReadyOS recompiled after launcher resume and rejected source.", flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, value) in CASES.items():
        disk_action(monitor, symbols, symbols["key_load_library"],
                    (name.upper() + ".RPD").encode(), "DLL LOADED")
        assert monitor.memory(symbols["last_error"]) == b"\0", name
        run(monitor, value)
        if "readyos_token" in symbols:
            unload_readyos_case(monitor, symbols)
    print("All eight child-copy DLLs ran from disk without source.", flush=True)


def source_samples():
    return {name: source for name, (source, _) in CASES.items()} | NEGATIVE


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--readyos", type=int, choices=(128, 1024))
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    tag = environ.get("RP_TEST_STANDARD", "pal") + "_" + str(args.readyos or "standalone")
    checks.__name__ = "child_record_copy_" + tag
    reload.__name__ = "child_record_reload_" + tag
    companion = frame_companion(symbols) if args.readyos else None
    with probe_disk(args.products, args.readyos, companion) as (folder, disk):
        sources = source_samples()
        install_sources(folder, disk, sources)
        run_monitor(disk, None, symbols, checks, reu_kib=args.readyos or 128)
        for name in sources:
            disk_command(disk, "-delete", name + ".pas,s")
        if args.readyos:
            disk_command(disk, "-delete", companion)
            disk_command(disk, "-delete", nested_companion(symbols))
        run_monitor(disk, None, symbols, reload, reu_kib=args.readyos or 128)


if __name__ == "__main__":
    main()

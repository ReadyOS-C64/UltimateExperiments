"""Verify stored pointers to child records in the native compiler."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path

from acceptance_vice import build, enter, release, run, run_export
from array_var_probe import install_sources, select_slot
from child_record_copy_probe import fixture
from packed_array_vice import resume_launcher
from probe import frame_companion, nested_companion, probe_disk
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for
from record_pointer_vice import SOURCES as RECORD_SOURCES

CASES = {
    "adrown": (fixture(
        "AdrOwn",
        """var pad: array[252] of byte;
  root: Outer = (4, (7, (9, $1234), 8));
  link: ^Alias;""", "",
        """  if link = nil then link := @root.nest.item;
  if link <> @root.nest.item then Exit(1);
  if link^.tag <> 9 then Exit(2);
  link^.data := link^.data + 1;
  Exit(link^.data)""",
    ), ("1235", "1236")),
    "adrrow": (fixture(
        "AdrRow",
        """var rows: array[3..4] of Outer =
    ((1, (7, (1, $1111))), (2, (9, (8, $2345))));
  visits, pos: word;
function Pick: word;
begin visits := visits + 1; Exit(pos) end;""",
        "var row: ^Part;",
        """  visits := 0;
  pos := 4;
  row := @rows[Pick()].nest.item;
  pos := 3;
  if visits <> 1 then Exit(1);
  if row^.tag <> 8 then Exit(2);
  Exit(row^.data)""",
    ), ("2345", "2345")),
    "adrvia": (fixture(
        "AdrVia",
        """var first: Outer = (4, (7, (9, $4030)));
  other: Outer = (5, (7, (3, $1000)));
  link: ^Alias;""",
        "var parent: ^Outer;",
        """  parent := @first;
  link := @parent^.nest.item;
  parent := @other;
  if link = @parent^.nest.item then Exit(1);
  if link^.tag <> 9 then Exit(2);
  Exit(link^.data)""",
    ), ("4030", "4030")),
    "adrword": (fixture(
        "AdrWord",
        """var root: Outer = (4, (7, (9, $4321)));
  parent: ^Outer;""",
        "var scalar: ^word;",
        """  parent := @root;
  scalar := @parent^.nest.item.data;
  Exit(scalar^)""",
    ), ("4321", "4321")),
    "adrfull": (fixture(
        "AdrFull", "var root: Outer = (4, (7, (5, $5222))); p, q: ^Outer;", "",
        """  p := @root;
  q := @p^;
  if q <> p then Exit(1);
  Exit(q^.nest.item.data)""",
    ), ("5222", "5222")),
    "adrfail": (fixture(
        "AdrFail",
        """var root: Outer = (4, (7, (9, $5400)));
  rows: array[3..4] of Outer;
  parent: ^Outer; p: ^Part;
procedure NilPath;
begin p := @parent^.nest.item end;
procedure BadRow;
begin p := @rows[2].nest.item end;
procedure Seed;
begin p := @root.nest.item end;""", "",
        "  if p <> nil then Exit(0); Exit(root.nest.item.data)",
    ).replace("interface function Value: word;",
              "interface function Value: word; procedure NilPath; procedure BadRow; procedure Seed;"),
    ("5400", "5400")),
}

NEGATIVE = {
    "adrtype": fixture(
        "AdrType", "var root: Outer; p: ^Twin;", "",
        "  p := @root.nest.item; Exit(0)",
        extra="type Twin = record tag: byte; data: word end;",
    ),
    "adrwrong": fixture(
        "AdrWrong", "var rows: array[3..4] of Outer; p: ^Box;", "",
        "  p := @rows[3].nest.item; Exit(0)",
    ),
    "adresc": fixture(
        "AdrEsc", "var p: ^Part;", "var local: Outer;",
        "  p := @local.nest.item; Exit(0)",
    ),
    "adrslot": fixture(
        "AdrSlot", "var p: ^Part;", "var local: ^Outer;",
        "  p := @local; Exit(0)",
    ),
    "adrtarg": fixture(
        "AdrTarg", "var p: ^Part; parent: ^Outer;", "",
        "  p := @parent^.nest; Exit(0)",
    ),
}


def source_samples():
    return {name: source for name, (source, _) in CASES.items()} | NEGATIVE


LIVE_PROJECTION = fixture(
    "AdrVar", "var root: Outer = (4, (7, (9, $6000))); p: ^Part;", "",
    """  p := @root.nest.item;
  RecSink.Bump(p^.data);
  Exit(p^.data)""",
)


def live_projection_sources():
    return {
        "adrvar": LIVE_PROJECTION,
        "recsink": RECORD_SOURCES["recsink"],
        "recasm": RECORD_SOURCES["recasm"].replace("adc #1", "adc #2"),
    }


def check_live_projection(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"RECSINK.PAS")
    build(monitor, symbols, b"ADRVAR.PAS")
    caller = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "6001")
    build(monitor, symbols, b"RECASM.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"RECSINK.RPD", "DLL SAVED")
    select_slot(monitor, symbols, caller)
    release(monitor, symbols)
    run(monitor, "6003")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"ADRVAR.RPD", "DLL SAVED")
    if "readyos_token" in symbols:
        build(monitor, symbols, b"ADRVIA.PAS")
        run(monitor, "4030")
    print("An already-loaded caller wrote through the child pointer after native replacement.", flush=True)


def unload_case(monitor, symbols):
    monitor.keyboard(bytes((symbols["key_unload_dll"],)))
    monitor.wait_state(symbols["module_count"], b"\0")


def checks(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, (first, second)) in CASES.items():
        filename = name.upper().encode("ascii")
        build(monitor, symbols, filename + b".PAS")
        run(monitor, first)
        release(monitor, symbols)
        run(monitor, second)
        disk_action(monitor, symbols, symbols["key_save_dll"], filename + b".RPD", "DLL SAVED")
        if "readyos_token" in symbols and name != "adrfail":
            unload_case(monitor, symbols)
        print(f"{name} returned ${first} before and ${second} after REU restore.", flush=True)
    for routine in (b"NILPATH\r", b"BADROW\r"):
        run_export(monitor, symbols, b"SEED\r", "PROCEDURE COMPLETE")
        run_export(monitor, symbols, b"VALUE\r", "RESULT $0000")
        run_export(monitor, symbols, routine, "ERROR $16 0000")
        run_export(monitor, symbols, b"VALUE\r", "RESULT $5400")
    print("Nil and out-of-range captures zeroed the result pointer and kept the record intact.", flush=True)
    module_keys = ("module_sum", "module_sum_hi")
    fingerprint = tuple(monitor.memory(symbols[key], 8) for key in module_keys)
    for name in NEGATIVE:
        disk_action(monitor, symbols, 0x89, (name.upper() + ".PAS").encode("ascii"), "SOURCE LOADED")
        monitor.keyboard(b"\x85")
        monitor.wait_state(symbols["last_error"], bytes((symbols["err_syntax"],)))
        assert tuple(monitor.memory(symbols[key], 8) for key in module_keys) == fingerprint, name
    run(monitor, "5400")
    print("Nominal mismatches and frame lifetime errors preserved the library.", flush=True)
    if "readyos_token" in symbols:
        resume_launcher(monitor)
        build(monitor, symbols, b"ADRVIA.PAS")
        run(monitor, "4030")
        print("ReadyOS built a child projection after launcher resume.", flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    for name, (_, (first, _)) in CASES.items():
        disk_action(monitor, symbols, symbols["key_load_library"],
                    (name.upper() + ".RPD").encode("ascii"), "DLL LOADED")
        assert monitor.memory(symbols["last_error"]) == b"\0", name
        run(monitor, first)
        if "readyos_token" in symbols:
            unload_case(monitor, symbols)
    print("All stored-child DLLs ran from disk without source.", flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--readyos", type=int, choices=(128, 1024))
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    companion = frame_companion(symbols) if args.readyos else None
    tag = environ.get("RP_TEST_STANDARD", "pal") + "_" + str(args.readyos or "standalone")
    checks.__name__ = "child_address_" + tag
    reload.__name__ = "child_address_reload_" + tag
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

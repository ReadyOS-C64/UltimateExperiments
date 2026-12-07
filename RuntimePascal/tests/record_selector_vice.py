"""Exercise chained selectors on typed Record pointer and value results."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from socket import create_connection
from tempfile import TemporaryDirectory

from acceptance_vice import enter, release, run
from build_timing_vice import (Stopwatch, local_port, run_diskless,
                               shell_command_diskless, watch_iec)
from ordinal_public_nominal_vice import ENUM_PROVIDER
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


RECORDS = """type Point = record X: word; Y: byte end;
type Row = record Position: Point; Tag: byte end;
type RowRef = ^Row;
"""

POINTER_PROVIDER = f"""unit RetPtr;
interface
{RECORDS}
function Pick: RowRef;
implementation
var Item: Row = (($1234, 7), 4);
function Pick: RowRef;
begin
  Result := @Item;
  Result^.Position.X := $4321;
  Exit(Result)
end;
end.
"""

POINTER_CALLER = """unit RetUse;
interface function Value: word;
implementation
type Row = RetPtr.Row;
type RowRef = ^Row;
function Pick: RowRef; external RetPtr.Pick;
function Value: word;
begin Exit(Pick()^.Position.X) end;
end.
"""

TEMPORARY = f"""unit RetVal;
interface function Value: word;
implementation
{RECORDS}
var Item: Row = (($3456, 7), 4);
    Calls: word;
function MakeRow(Bump: word): Row;
begin
  Calls := Calls + Bump;
  Exit(Item)
end;
function Value: word;
var N: word;
begin
  Calls := 0;
  N := (MakeRow(1).Position.X + 1);
  if Calls <> 1 then Exit(0);
  Exit(N)
end;
end.
"""

MIXED_ORDINAL_ARRAY = f"""unit RetMix;
interface function Value: word;
implementation
uses OrdPub;
{RECORDS}
type Span = 1..2;
type Samples = array[Span] of byte;
var Data: Samples = (1, 2);
    Item: Row = (($3456, 7), 4);
function MakeRow(Bump: byte): Row;
begin
  Exit(Item)
end;
function Value: word;
var I: Span;
begin
  for I := 1 to 1 do begin end;
  Exit(MakeRow(OrdPub.Rank(OrdPub.Green)).Position.X + Data[I])
end;
end.
"""


def publish(monitor, symbols, name):
    filename = f"{name.upper()}.PAS".encode("ascii")
    disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("PUBLISHED")
    assert monitor.memory(symbols["last_error"]) == b"\0", name


def verify_checkout(monitor, layout, text_port, host, named_ordinals):
    with create_connection(("127.0.0.1", text_port)) as connection:
        watch = Stopwatch(connection)
        if named_ordinals:
            publish(monitor, layout, "ordpub")
        disk_action(monitor, layout, 0x89, b"RETVAL.PAS", "SOURCE LOADED")
        serial = watch_iec(monitor, watch)
        watch.detach_disk()
        loans = (
            (layout["parse_record_selector_dispatch"], layout["record_selector_parse_bytes"]),
            (layout["emit_record_selector_dispatch"], layout["record_selector_emit_bytes"] + 2),
        )
        expected = tuple((address, bytes((offset * 97 + 31) & 255 for offset in range(size)))
                         for address, size in loans)
        def build(error, operation, corrupt=False):
            for address, pattern in expected:
                monitor.write_memory(address, pattern)
            if corrupt:
                mounted = watch.breakpoint(layout["record_selector_verify_payload"])
                returned = watch.breakpoint(layout["shell_poll"])
                monitor.keyboard(b"\x85")
                watch.expect_checkpoint(monitor, mounted, operation, serial)
                address = layout["emit_record_selector_dispatch"]
                monitor.write_memory(address, bytes((monitor.memory(address)[0] ^ 1,)))
                monitor.resume()
                watch.expect_checkpoint(monitor, returned, operation, serial)
                for checkpoint in (mounted, returned):
                    monitor.command(0x13, checkpoint.to_bytes(4, "little"))
            else:
                shell_command_diskless(monitor, layout, watch, serial, b"\x85", "build_editor_source", operation)
            assert monitor.memory(layout["last_error"]) == bytes((error,)), monitor.screen()
            for address, pattern in expected:
                assert monitor.memory(address, len(pattern)) == pattern, f"Unrestored loan at ${address:04X}"

        build(0, "Record selector Build")
        run_diskless(monitor, layout, watch, serial, "3457")
        shell_command_diskless(monitor, layout, watch, serial, b"\x8b", "park_library", "F6 Release")
        run_diskless(monitor, layout, watch, serial, "3457")
        build(layout["err_reu"], "Damaged Record selector checkout", corrupt=True)
        run_diskless(monitor, layout, watch, serial, "3457")
        if host == "readyos":
            monitor.keyboard(b"\x02")
            monitor.wait_for("READY OS")
            resumed = watch.breakpoint(layout["shell_poll"])
            monitor.keyboard(b"\r")
            watch.expect_checkpoint(monitor, resumed, "ReadyOS resume", serial)
            monitor.command(0x13, resumed.to_bytes(4, "little"))
            monitor.wait_for("RUNTIME PASCAL RESUMED")
            build(0, "Record selector Build after ReadyOS resume")

        def replace_source(source):
            source = source.upper().replace("\n", "\r").encode("ascii")
            monitor.keyboard(b"\x87")
            monitor.wait_state(layout["edit_length"], b"\0\0")
            for start in range(0, len(source), 240):
                chunk = source[start:start + 240]
                monitor.keyboard(chunk)
                monitor.wait_state(layout["edit_length"], (start + len(chunk)).to_bytes(2, "little"))
            returned = watch.breakpoint(layout["shell_poll"])
            monitor.keyboard(b"\x03")
            watch.expect_checkpoint(monitor, returned, "Exit editor", serial)
            monitor.command(0x13, returned.to_bytes(4, "little"))

        replace_source(TEMPORARY.replace(".Position.X", ".Position.Missing"))
        build(layout["err_syntax"], "Record selector Parse rejection")
        assert monitor.memory(layout["module_count"]) == bytes((1 + named_ordinals,))
        run_diskless(monitor, layout, watch, serial, "3457")
        replace_source(TEMPORARY.replace("RetVal", "RetByte").replace("Value: word", "Value: byte")
                       .replace("N: word", "N: byte").replace(".Position.X", ".Tag"))
        build(0, "Record selector byte leaf Build")
        run_diskless(monitor, layout, watch, serial, "05")
        if named_ordinals:
            mixed = (TEMPORARY.replace("RetVal", "RetMix")
                     .replace("implementation\n", "implementation\nuses OrdPub;\n")
                     .replace("Bump: word", "Bump: byte")
                     .replace("MakeRow(1)", "MakeRow(OrdPub.Rank(OrdPub.Green))")
                     .replace("Calls <> 1", "Calls <> 11"))
            if {"ordinal_array_domains", "ordinal_typed_loops"} <= layout.keys():
                mixed = MIXED_ORDINAL_ARRAY
            replace_source(mixed)
            build(0, "Record selector with a qualified enum argument and enabled ordinal features")
            run_diskless(monitor, layout, watch, serial, "3457")


def verify(products, host, standard, reu_kib, case, *, detached=False, drive_traps=False):
    symbols = symbols_for(products / host / "probe.prg")
    logs = products / "record-selector-logs" / f"{host}-{standard}-{reu_kib}-{case}"
    logs.mkdir(parents=True, exist_ok=True)
    vice_args = (f"-{standard}",)
    if drive_traps:
        vice_args += ("+drive8truedrive", "-trapdevice8")
    if detached:
        if case != "temporary" or "record_selector_compile" not in symbols:
            raise ValueError("Detached checkout requires the packaged temporary-selector profile")
        text_port = local_port()
        vice_args += ("-remotemonitor", "-remotemonitoraddress", f"ip4://127.0.0.1:{text_port}")
    named_ordinals = detached and symbols.get("ordinal_public_parse_extension_enabled") == 1
    with TemporaryDirectory(prefix="rp-record-selectors-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(products / "runtimepascal.d81", disk)
        sources = ({"retptr": POINTER_PROVIDER, "retuse": POINTER_CALLER}
                   if case == "pointer" else {"retval": TEMPORARY})
        if named_ordinals:
            sources["ordpub"] = ENUM_PROVIDER
        for name, source in sources.items():
            path = folder / f"{name}.pas"
            path.write_bytes(source.replace("\n", "\r").encode("ascii"))
            disk_command(disk, "-write", path, path.name + ",s")

        def exercise(monitor, layout):
            enter(monitor, layout)
            if detached:
                if host == "readyos" and reu_kib in (256, 512):
                    bankless = monitor.memory(layout["parser_helpers_bank"]) == b"\xff"
                    assert bankless == (reu_kib == 256)
                verify_checkout(monitor, layout, text_port, host, named_ordinals)
                return
            for name in sources:
                publish(monitor, layout, name)
            result = "4321" if case == "pointer" else "3457"
            run(monitor, result)
            release(monitor, layout)
            run(monitor, result)

        run_monitor(disk, None, symbols, exercise, reu_kib=reu_kib,
                    vice_args=vice_args, log_directory=logs)
    print(f"{host} {standard.upper()} at {reu_kib} KiB passed chained {case} selectors.", flush=True)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("case", choices=("pointer", "temporary"))
    cli.add_argument("--host", choices=("standalone", "readyos"), default="standalone")
    cli.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    cli.add_argument("--reu-kib", type=int, default=256)
    cli.add_argument("--detached-checkout", action="store_true")
    cli.add_argument("--drive-traps", action="store_true")
    args = cli.parse_args()
    verify(args.products.resolve(), args.host, args.standard, args.reu_kib, args.case,
           detached=args.detached_checkout, drive_traps=args.drive_traps)


if __name__ == "__main__":
    main()

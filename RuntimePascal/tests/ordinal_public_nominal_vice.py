"""Replay public enum and subrange calls with and without a connected disk."""

from argparse import ArgumentParser
import os
from pathlib import Path
from shutil import copyfile
import subprocess
from tempfile import TemporaryDirectory

from acceptance_vice import enter
from build_timing_vice import (
    Stopwatch, build_once, local_port, run_diskless, shell_command_diskless, watch_iec,
)
from readyos_vice import Monitor, connect, disk_action, disk_command, symbols_for


ENUM_PROVIDER = """unit OrdPub;
interface
type Shade = (Red, Green, Blue);
function Echo(x:Shade):Shade;
function Rank(x:Shade):byte;
implementation
function Echo(x:Shade):Shade;
begin Exit(x) end;
function Rank(x:Shade):byte;
begin Exit(Ord(x) + 10) end;
end.
"""

ENUM_CONSUMER = """unit OrdUse;
interface function Value:byte;
implementation
uses OrdPub;
type Tint = OrdPub.Shade; Color = Tint;
var Tone:Color;
function Relay(x:Color):Color; external OrdPub.Echo;
function Round(x:Color):Color;
begin Exit(Relay(x)) end;
function Value:byte;
begin
  Tone := OrdPub.Echo(OrdPub.Green);
  Tone := Round(Tone);
  Exit(OrdPub.Rank(Tone))
end;
end.
"""

INVALID_SOURCES = {
    b"WRONG.PAS": ENUM_CONSUMER.replace("Tint = OrdPub.Shade", "Tint = (Red,Green,Blue)"),
    b"NUMBER.PAS": ENUM_CONSUMER.replace("OrdPub.Green", "1"),
    b"SCALAR.PAS": ENUM_CONSUMER.replace("Exit(OrdPub.Rank(Tone))", "Exit(OrdPub.Echo(Tone))"),
    b"MALFORM.PAS": ENUM_CONSUMER.replace("Tint = OrdPub.Shade", "Tint = OrdPub."),
}

# Keep the same call, type identity, and expected result while exercising
# the counted-loop worker and named public compiler in one Build.
LOOP_CONSUMER = ENUM_CONSUMER.replace(
    "Color = Tint;", "Color = Tint; Window = 1..3;"
).replace("var Tone:Color;", "var Tone:Color; Count:Window;").replace(
    "  Tone := Round(Tone);", "  for Count := 1 to 2 do Tone := Round(Tone);"
)

RANGE_PROVIDER = """unit OrdPub;
interface
type Small = 1..9;
function Count:byte;
function Bump(x:Small):Small;
implementation
var Calls:byte;
function Count:byte;
begin Exit(Calls) end;
function Bump(x:Small):Small;
begin
  Calls := Calls + 1;
  Exit(x + 1)
end;
end.
"""

RANGE_CONSUMER = """unit OrdUse;
interface function Value:byte;
implementation
uses OrdPub;
var Input:word = 7;
function Value:byte;
var Saved:word;
begin
  Saved := Input;
  Input := 300;
  Exit(OrdPub.Bump(Saved))
end;
end.
"""


def install_sources(folder, disk, case, *, typed_loops=False):
    if case == "numeric":
        sources = {b"ORDPUB.PAS": RANGE_PROVIDER, b"OPUSE.PAS": RANGE_CONSUMER}
    else:
        consumer = LOOP_CONSUMER if typed_loops else ENUM_CONSUMER
        sources = {b"ORDPUB.PAS": ENUM_PROVIDER, b"OPUSE.PAS": consumer, **INVALID_SOURCES}
    for filename, source in sources.items():
        name = filename.decode().lower()
        path = folder / name
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, f"{name},s")


def provider_fingerprint(monitor, symbols):
    assert monitor.memory(symbols["module_count"]) == b"\x01"
    return tuple(monitor.memory(symbols[key]) for key in ("module_sum", "module_sum_hi"))


def replay(monitor, watch, symbols, case):
    def load_source(filename):
        disk_action(monitor, symbols, 0x89, filename, "SOURCE LOADED")

    def release_iec_checkpoints(checkpoints):
        for checkpoint in checkpoints:
            monitor.command(0x13, checkpoint.to_bytes(4, "little"))

    version = symbols["object_ordinal_types"]
    load_source(b"ORDPUB.PAS")
    start = watch.breakpoint(symbols["build_editor_source"])
    serial = watch_iec(monitor, watch)
    provider, end = build_once(monitor, symbols, watch, start, serial_breakpoints=serial)
    assert provider["object_version"] in (version, version + 1)
    fingerprint = provider_fingerprint(monitor, symbols)
    release_iec_checkpoints(serial)

    invalid_sources = INVALID_SOURCES if case == "nominal" else ()
    for filename in invalid_sources:
        load_source(filename)
        serial = watch_iec(monitor, watch)
        try:
            build_once(monitor, symbols, watch, start, end, serial_breakpoints=serial)
        except AssertionError as error:
            assert f"ERROR ${symbols['err_syntax']:02X}" in str(error), f"{filename.decode()} {error}"
        else:
            raise AssertionError(f"{filename.decode()} unexpectedly published")
        assert provider_fingerprint(monitor, symbols) == fingerprint
        release_iec_checkpoints(serial)

    load_source(b"OPUSE.PAS")
    serial = watch_iec(monitor, watch)
    watch.detach_disk()
    consumer, _ = build_once(monitor, symbols, watch, start, end, serial_breakpoints=serial)
    assert consumer["object_version"] in (version, version + 1)
    assert consumer["imports"] == (2 if case == "nominal" else 1)
    assert monitor.memory(symbols["module_count"]) == b"\x02"
    if case == "nominal":
        run_diskless(monitor, symbols, watch, serial, "0B")
    else:
        run_diskless(monitor, symbols, watch, serial, "08")
        shell_command_diskless(monitor, symbols, watch, serial, b"\x86", "run_current",
                               "F3 with an out-of-range argument")
        monitor.wait_for(f"ERROR ${symbols['err_ordinal_range']:02X} 0000", last_line=True)
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], b"\0")
        run_diskless(monitor, symbols, watch, serial, "01")
    return consumer["cycles"]


def verify(products, host, standard, reu_kib, case="nominal"):
    symbols = symbols_for(products / host / "probe.prg")
    if "ordinal_append_scoped" not in symbols:
        raise ValueError("The input needs a signed public ordinal compiler")
    if case == "nominal" and symbols.get("ordinal_public_parse_extension_enabled") != 1:
        raise ValueError("The input needs a signed public ordinal compiler with canonical names")
    logs = products / "ordinal-session-logs" / f"{host}-{standard}-{reu_kib}"
    logs.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f"rp-ordinal-{case}-") as temporary:
        folder = Path(temporary)
        disk = folder / "test.d81"
        copyfile(products / "runtimepascal.d81", disk)
        install_sources(folder, disk, case, typed_loops="ordinal_loop_shared_scope" in symbols)
        binary_port, text_port = local_port(), local_port()
        args = [
            os.environ.get("VICE", "x64sc"), "-default", "-console", "-warp", "+sound",
            f"-{standard}", "-reu", "-reusize", str(reu_kib), "-drive8type", "1581",
            "-drive8truedrive", "-8", str(disk), "-binarymonitor", "-binarymonitoraddress",
            f"ip4://127.0.0.1:{binary_port}", "-remotemonitor", "-remotemonitoraddress",
            f"ip4://127.0.0.1:{text_port}",
        ]
        with (logs / f"{case}.log").open("w") as log, subprocess.Popen(
            args, stdout=log, stderr=subprocess.STDOUT
        ) as process:
            try:
                with connect(binary_port, process) as binary, connect(text_port, process) as text:
                    monitor = Monitor(binary)
                    with monitor.stream:
                        # The hosted package reads more cold stock over the true-drive IEC bus.
                        enter(monitor, symbols, ready_timeout=90 if host == "readyos" else 40)
                        cycles = replay(monitor, Stopwatch(text), symbols, case)
            finally:
                if process.poll() is None:
                    process.terminate()
    outcome = ("rejected four invalid enum uses and returned $0B" if case == "nominal"
               else "returned $08, rejected the out-of-range argument, and called the provider once")
    print(f"{host} {standard.upper()} at {reu_kib} KiB {outcome} "
          f"({cycles:,} consumer build cycles, disk detached).")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--host", choices=("standalone", "readyos"), default="standalone")
    cli.add_argument("--standard", choices=("pal", "ntsc"), default="pal")
    cli.add_argument("--reu-kib", type=int, default=256)
    cli.add_argument("--case", choices=("nominal", "numeric"), default="nominal")
    args = cli.parse_args()
    verify(args.products.resolve(), args.host, args.standard, args.reu_kib, args.case)


if __name__ == "__main__":
    main()

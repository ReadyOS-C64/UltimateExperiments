"""Exercise packed local arrays passed by var through the native shell."""

from argparse import ArgumentParser
from pathlib import Path

from probe import frame_companion, probe_disk
from acceptance_vice import build, enter, release, run, run_export
from packed_array_vice import resume_launcher
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for


SCALAR = """unit BorrowS;
interface
procedure Bump(var n: word);
implementation
procedure Bump(var n: word);
begin n := n + 1 end;
end.
"""

PROVIDER = """unit BorrowV;
interface
function WordAt(index: word; var words: array of word): word;
function ByteAt(index: word; var bytes: array of byte): byte;
implementation
function WordAt(index: word; var words: array of word): word;
begin
    words[index] := words[0] + 1;
    Exit(words[index])
end;
function ByteAt(index: word; var bytes: array of byte): byte;
begin
    bytes[index] := bytes[0] + 1;
    Exit(bytes[index])
end;
end.
"""

RELAY = """unit Relay;
interface
function Send(var words: array of word): word;
procedure Element(index: word; var words: array of word);
implementation
function Send(var words: array of word): word;
begin Exit(BorrowV.WordAt(1, words)) end;
procedure Element(index: word; var words: array of word);
begin BorrowS.Bump(words[index]) end;
end.
"""

CALLER = """unit BorrowC;
interface
function Value: word;
implementation
function Value: word;
var words: array[260..261] of word = ($1234, $2200);
    bytes: array[5..6] of byte = (3, 5);
    result: word;
begin
    result := Relay.Send(words);
    Relay.Element(1, words);
    if BorrowV.ByteAt(1, bytes) <> 4 then Exit(3);
    if bytes[6] <> 4 then Exit(2);
    Exit(words[261])
end;
end.
"""

RANGE = """unit BorrowE;
interface
procedure Oob;
procedure BadElem;
implementation
procedure Oob;
var words: array[260..261] of word;
    result: word;
begin result := BorrowV.WordAt($0100, words) end;
procedure BadElem;
var words: array[2] of word;
begin Relay.Element(2, words) end;
end.
"""

MAXIMUM = """unit BorrowM;
interface function Value: word;
implementation
function Value: word;
var cells: array[260..323] of word;
    result: word;
begin
    cells[260] := $12FE;
    result := BorrowV.WordAt(63, cells);
    if cells[323] <> result then Exit(1);
    Exit(result)
end;
end.
"""

MISMATCH = """unit BorrowC;
interface function Value: word;
implementation
function Value: word;
var bytes: array[2] of byte;
begin Exit(BorrowV.WordAt(1, bytes)) end;
end.
"""

FAR_STATE = """unit KeepFar;
interface function Value: word;
implementation
var stored: reu word = $00FE;
function Value: word;
begin
    stored := stored + 1;
    Exit(stored)
end;
end.
"""

FIXTURES = {
    "keepfar": FAR_STATE,
    "borrows": SCALAR,
    "borrowv": PROVIDER,
    "relay": RELAY,
    "borrowc": CALLER,
    "borrowm": MAXIMUM,
    "borrowe": RANGE,
    "badwidth": MISMATCH,
    "newborv": PROVIDER.replace("words[0] + 1", "words[0] + 2"),
}


NATIVE_RELAY = """assembly unit NativeF;
interface function Send(var Words: array of word): word;
implementation
function Send(var Words: array of word): word;
    lda #1
    .prepbyte
    .prepref Words
    .callprep BorrowV.WordAt
    .return
.endroutine
end.
"""
NATIVE_CALLER = """unit NativeC;
interface function Value: word;
implementation
function Value: word;
var cells: array[22..23] of word = ($12FE);
    result: word;
begin
    result := NativeF.Send(cells);
    if cells[23] <> result then Exit(1);
    Exit(result)
end;
end.
"""

NATIVE_FIXTURES = {
    "borrowv": PROVIDER,
    "nativef": NATIVE_RELAY,
    "nativec": NATIVE_CALLER,
}


def install_sources(folder, disk, sources=FIXTURES):
    for name, source in sources.items():
        path = folder / f"{name}.pas"
        path.write_bytes(source.replace("\n", "\r").encode("ascii"))
        disk_command(disk, "-write", path, path.name + ",s")


def select_slot(monitor, symbols, target):
    count = symbols["max_modules"]
    live = monitor.memory(symbols["module_slots"])[0]
    assert live & (1 << target), target
    current = monitor.memory(symbols["current_slot"])[0]
    while current != target:
        current = (current + 1) % count
        while not live & (1 << current):
            current = (current + 1) % count
        monitor.keyboard(b"\x8c")
        monitor.wait_state(symbols["current_slot"], bytes([current]))


def exercise(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"KEEPFAR.PAS")
    far_slot = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "00FF")
    for name in ("borrows", "borrowv", "relay", "borrowc"):
        build(monitor, symbols, f"{name.upper()}.PAS".encode())
        version = monitor.memory(symbols["magic"] + 2)[0]
        if name != "borrowc":
            assert version < symbols["object_frame_array_var"], (name, version)
        print(f"{name} object version {version}.", flush=True)

    version = symbols["object_frame_array_var"]
    assert monitor.memory(symbols["magic"] + 2)[0] in (version, version + 1)
    caller = monitor.memory(symbols["current_slot"])[0]
    run(monitor, "1236")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
        run(monitor, "1236")

    build(monitor, symbols, b"BORROWE.PAS")
    run_export(monitor, symbols, b"OOB\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"BADELEM\r", "ERROR $16 0000")
    select_slot(monitor, symbols, caller)
    run(monitor, "1236")
    release(monitor, symbols)
    run(monitor, "1236")
    print("Nested byte and word writes, scalar var forwarding, range errors, and REU restore passed.",
          flush=True)

    disk_action(monitor, symbols, 0x89, b"BADWIDTH.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_state(symbols["last_error"], bytes([symbols["err_syntax"]]))
    run(monitor, "1236")
    print("A mismatched array width failed to compile and preserved the published caller.", flush=True)
    select_slot(monitor, symbols, far_slot)
    run(monitor, "0100")
    print("The neighboring DLL retained its Far state and Far runtime after the compiler loan.",
          flush=True)

    build(monitor, symbols, b"BORROWM.PAS")
    run(monitor, "12FF")
    print("The maximum 128-byte frame exposed all 64 packed words.", flush=True)

    build(monitor, symbols, b"NEWBORV.PAS")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"BORROWV.RPD", "DLL SAVED")
    select_slot(monitor, symbols, caller)
    run(monitor, "1237")
    release(monitor, symbols)
    run(monitor, "1237")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"BORROWC.RPD", "DLL SAVED")
    # Select, save, and verify the existing dependency objects.
    for name in (b"RELAY", b"BORROWS"):
        build(monitor, symbols, name + b".PAS")
        disk_action(monitor, symbols, symbols["key_save_dll"], name + b".RPD", "DLL SAVED")
    print("A live provider replacement changed the caller's result from $1236 to $1237.",
          flush=True)


def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"BORROWC.RPD", "DLL LOADED")
    run(monitor, "1237")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "1237")
    print("The saved caller found its three DLL dependencies and ran without source.", flush=True)


def forward_native(monitor, symbols):
    enter(monitor, symbols)
    for name in (b"BORROWV.PAS", b"NATIVEF.PAS", b"NATIVEC.PAS"):
        build(monitor, symbols, name)
    run(monitor, "12FF")
    release(monitor, symbols)
    run(monitor, "12FF")
    print("A native assembly DLL forwarded the frame between Pascal modules and preserved the write.",
          flush=True)

def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("products", type=Path)
    cli.add_argument("--readyos", type=int, choices=(128, 1024))
    cli.add_argument("--native", action="store_true", help="exercise native assembly forwarding")
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    memory = args.readyos or 128
    companion = frame_companion(symbols)
    with probe_disk(args.products, args.readyos, companion) as (folder, disk):
        if args.native:
            install_sources(folder, disk, NATIVE_FIXTURES)
            run_monitor(disk, None, symbols, forward_native, reu_kib=memory)
            return
        install_sources(folder, disk)
        run_monitor(disk, None, symbols, exercise, reu_kib=memory)
        for name in FIXTURES:
            disk_command(disk, "-delete", name + ".pas,s")
        if args.readyos:
            disk_command(disk, "-delete", companion)
        run_monitor(disk, None, symbols, reload, reu_kib=memory)


if __name__ == "__main__":
    main()

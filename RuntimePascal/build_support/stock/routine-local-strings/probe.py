"""Exercise the routine-local string prototype through the packaged VICE paths."""

from argparse import ArgumentParser
from contextlib import contextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests"))

from acceptance_vice import build, enter, release, run, run_export
from combined_vice import COMPARISON_FILE, PRODUCTS
from packed_array_vice import resume_launcher
from readyos_vice import disk_action, disk_command, run_monitor, symbols_for

FRAME_SOURCE = """unit FrameStr;
interface function Value: word;
implementation
type Text = string[8];
function Inner(seed: word): word;
var reply: string[19];
begin
    Exit(seed + Length(reply))
end;
function Value: word;
var reply, other: Text;
    cells: array[1..3] of word;
begin
    cells[2] := 42;
    Exit(Inner(cells[2] + Length(reply)) + Length(other))
end;
end.
"""

INDEX_SOURCE = """unit FrameIdx;
interface function Value: word;
procedure Under;
procedure Empty;
implementation
type Text = string[8];
function Value: word;
begin Exit(42) end;
procedure Under;
var reply: Text;
begin reply[0] := 'Z' end;
procedure Empty;
var reply: Text;
    ignored: char;
begin ignored := reply[1] end;
end.
"""


def frame_address_source(symbols):
    validate = symbols["validate_frame_string_address"]
    argument_stack = symbols["word_arg_sp"]
    root_stack = symbols["run_stack"]
    return f"""assembly unit FrameAdr;
interface function Value: byte;
implementation
function Value: byte;
    lda #0
    pha
    pha
    pha
    tsx
    txa
    sec
    sbc #16
    sta ${argument_stack:04x}
    txa
    clc
    adc #1
    ldy #2
    jsr ${validate:04x}
    bcs Bad
    cpx #1
    bne Bad
    sec
    sbc #1
    ldy #0
    jsr ${validate:04x}
    bcc Bad
    lda ${root_stack:04x}
    ldy #1
    jsr ${validate:04x}
    bcc Bad
    lda #$fe
    ldy #2
    jsr ${validate:04x}
    bcc Bad
    ldy #42
    bne Drop
Bad:
    ldy #1
Drop:
    pla
    pla
    pla
    tya
    rts
.endroutine
end.
"""


def exercise(monitor, symbols):
    enter(monitor, symbols)
    build(monitor, symbols, b"FRAMESTR.PAS")
    version = symbols["object_frame_string"]
    assert monitor.memory(symbols["magic"] + 2)[0] in (version, version + 1)
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    disk_action(monitor, symbols, symbols["key_save_dll"], b"FRAMESTR.RPD", "DLL SAVED")
    disk_action(monitor, symbols, symbols["key_load_dll"], b"FRAMESTR.RPD", "DLL LOADED")
    print("Grouped and nested strings kept zero lengths and left local arrays intact.", flush=True)
    build(monitor, symbols, b"FRAMEIDX.PAS")
    run_export(monitor, symbols, b"UNDER\r", "ERROR $16 0000")
    run_export(monitor, symbols, b"EMPTY\r", "ERROR $16 0000")
    run(monitor, "002A")
    release(monitor, symbols)
    run(monitor, "002A")
    print("Index zero and index one of an empty string reported ERROR $16.", flush=True)
    disk_action(monitor, symbols, 0x89, b"FRSTMAX.PAS", "SOURCE LOADED")
    monitor.keyboard(b"\x85")
    monitor.wait_for("ERROR $03")
    run(monitor, "002A")
    print("An oversized declaration left the prior DLL runnable.", flush=True)
    build(monitor, symbols, b"BIGFRAME.PAS")
    version = symbols["object_packed_frame"]
    assert monitor.memory(symbols["magic"] + 2)[0] in (version, version + 1)
    run(monitor, "1234")
    print("Ordinary frame arrays kept their released object version.", flush=True)
    build(monitor, symbols, b"FRAMEADR.PAS")
    run(monitor, "2A")
    print("The Run helper accepted a live stack span and rejected both boundary crossings and wraparound.",
          flush=True)

def reload(monitor, symbols):
    enter(monitor, symbols)
    disk_action(monitor, symbols, symbols["key_load_library"], b"FRAMESTR.RPD", "DLL LOADED")
    run(monitor, "002A")
    if "readyos_token" in symbols:
        resume_launcher(monitor)
    release(monitor, symbols)
    run(monitor, "002A")
    print("The saved frame-string DLL ran without its source.", flush=True)


SCHEMA_COMPILER_FILE = "rpscomp,s"
QUALIFIED_COMPILER_FILE = "rptype,s"
NATIVE_RECOVERY_FILE = "rpscomn,s"


def frame_companion(symbols):
    for feature, filename in (
        ("resume_asm_loader_ram", "rpcmpz,s"),
        ("readyos_assembly_signatures", "rpcmpy,s"),
        ("qualified_tool_ram", "rpcmpx,s"),
        ("schema_publisher_ram", "rpcmpw,s"),
        ("record_selector_stock", "rpcmpv,s"),
        ("record_result_stock", "rpcmpu,s"),
        ("record_parameter_stock", "rpcmpt,s"),
        ("record_child_address_stock", "rpcmps,s"),
        ("record_copy_packet_pages", "rpcmpr,s"),
        ("nested_record_pages", "rpcmpq,s"),
        ("object_owned_string_pointer", "rpcmpp,s"),
        ("frame_array_var_packed_bytes", "rpcmpo,s"),
        ("object_frame_string_element", "rpcmpn,s"),
        ("array_parameter_shape_hook", "rpcmpm,s"),
        ("dispatch_frame_array_run", "rpcmpl,s"),
        ("word_copy_stock_reu", "rpcmpk,s"),
        ("local_record_array_ram", "rpcmpj,s"),
        ("object_frame_array_copy", "rpcmpi,s"),
        ("access_captured_frame_string", "rpcmph,s"),
        ("parse_string_initializer_term", "rpcmpg,s"),
        ("resolve_string_address", "rpcmpf,s"),
    ):
        if feature in symbols:
            return filename
    return "rpcmpe,s"


def nested_companion(symbols):
    if "readyos_assembly_signatures" in symbols:
        return "rpnest2,s"
    if "record_local_public" in symbols:
        return "rpnest1,s"
    if "record_implicit_ram" in symbols:
        return "rpnestz,s"
    if "record_selector_stock_ram" in symbols:
        return "rpnesty,s"
    if "qualified_tool_ram" in symbols:
        return "rpnestx,s"
    if "schema_publisher_ram" in symbols:
        return "rpnestw,s"
    if "record_selector_stock" in symbols:
        return "rpnestv,s"
    if "record_result_stock" in symbols:
        return "rpnestu,s"
    if "record_parameter_stock" in symbols:
        return "rpnestt,s"
    if "record_child_address_stock" in symbols:
        return "rpnests,s"
    if "record_copy_packet_pages" in symbols:
        return "rpnestr,s"
    if "nested_record_pages" in symbols:
        return "rpnestq,s"
    return None


def standalone_record_companion(symbols):
    if "record_assembly_signatures" in symbols:
        return "rprstj,s"
    if "record_local_public" in symbols:
        return "rprsti,s"
    if "record_implicit_ram" in symbols:
        return "rprsth,s"
    if "record_public_ram" in symbols:
        return "rprstg,s"
    if "schema_qualifier_stock_pages" in symbols:
        return "rprstf,s"
    if "object_record_annex" in symbols:
        return "rprste,s"
    if "record_selector_stock" in symbols:
        return "rprstd,s"
    if "pointer_result_record" in symbols:
        return "rprstc,s"
    if "record_parameter_pages" in symbols:
        return "rprstb,s"
    return "rprsta,s"


@contextmanager
def probe_disk(products, readyos, companion):
    program = products / "probe.prg"
    with TemporaryDirectory(prefix="rp-local-string-probe-") as temporary:
        folder = Path(temporary)
        disk = folder / "probe.d81"
        copyfile(PRODUCTS / "runtimepascal.d81", disk)
        if readyos:
            for old, suffix, name in (
                ("rtpascal,p", "prg", "rtpascal,p"),
                ("rptools,s", "seed", "rptools,s"),
                (COMPARISON_FILE, "compare", companion),
            ):
                disk_command(disk, "-delete", old)
                disk_command(disk, "-write", products / ("probe." + suffix), name)
            nested = products / "probe.nested"
            layout = symbols_for(program)
            if nested.is_file():
                disk_command(disk, "-write", nested, nested_companion(layout))
            publisher = products / "probe.publish"
            if "schema_publisher_ram" in layout and publisher.is_file():
                disk_command(disk, "-write", publisher, SCHEMA_COMPILER_FILE)
            if "asm_split_recovery" in layout:
                disk_command(disk, "-write", products / "probe.recover", NATIVE_RECOVERY_FILE)
            qualifier = products / "probe.qualify"
            if "qualified_tool_ram" in layout and qualifier.is_file():
                disk_command(disk, "-write", qualifier, QUALIFIED_COMPILER_FILE)
        else:
            disk_command(disk, "-delete", "rpstand,p")
            disk_command(disk, "-write", program, "rpstand")
            link_stock = products / "probe.link"
            if link_stock.is_file():
                disk_command(disk, "-write", link_stock, "rpslink,s")
        yield folder, disk


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--readyos", type=int, choices=(128, 1024))
    cli.add_argument("products", type=Path)
    args = cli.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    with probe_disk(args.products, args.readyos, "rpcmpe,s") as (folder, disk):
        for name, contents in (
            ("framestr", FRAME_SOURCE),
            ("frameidx", INDEX_SOURCE),
            ("frstmax", FRAME_SOURCE.replace("string[19]", "string[128]")),
            ("frameadr", frame_address_source(symbols)),
        ):
            path = folder / (name + ".pas")
            path.write_bytes(contents.replace("\n", "\r").encode("ascii"))
            disk_command(disk, "-write", path, path.name + ",s")
        memory = args.readyos or 128
        run_monitor(disk, None, symbols, exercise, reu_kib=memory)
        disk_command(disk, "-delete", "framestr.pas,s")
        if args.readyos:
            disk_command(disk, "-delete", "rpcmpe,s")
        run_monitor(disk, None, symbols, reload, reu_kib=memory)

if __name__ == "__main__":
    main()

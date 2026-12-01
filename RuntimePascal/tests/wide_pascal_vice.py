"""Emit a multi-page native Pascal unit and boot both application images."""

from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from appimage_export_vice import BASIC, assemble, run_vice
from appimage_pascal_vice import BOOT, symbol_import
from applib_vice import DEFAULT_DISK, FAST_DRIVE, basic_run, package
from readyos_vice import disk_command, run_monitor, symbols_for
from wide_asm_vice import EXPORT
from vice import ROOT


DRIVER = """
!source "ui/project_banking.inc"
* = $033c
start:
    cld
    jsr host_reu_claim
    jsr runtime_init
    bcc read_source
    jmp done
read_source:
    lda #<fixture_size
    sta edit_length
    lda #>fixture_size
    sta edit_length+1
    lda $01
    pha
    and #$fe
    sta $01
    lda #0
    sta term_paging
    lda #phase_parse
    jsr overlay_load
    jsr loan_compiler_tool
    bcs loan_failed
    lda #$92
    jsr transfer_local_record_tool
    jsr parse_loaded
    sta parse_result
    bcs restore_records
emit_ready:
    +desktop_project_bank_in emit_nmi
    jsr $8900
    +desktop_project_bank_out
    sta emit_result
restore_records:
    lda #$92
    jsr transfer_local_record_tool
restore:
    jsr return_compiler_tool
    pla
    sta $01
    lda emit_result
    bne done
export_ready:
    jsr $4900
    sta export_result
    cmp #0
    bne done
legacy_source:
    lda #<legacy_size
    sta edit_length
    lda #>legacy_size
    sta edit_length+1
    lda #0
    sta source_parked
    jsr build_current
    bcs legacy_finished
    jsr run_current
legacy_finished:
    sta legacy_result
done:
    jmp done
parse_result: !byte $ff
emit_result: !byte $ff
export_result: !byte $ff
legacy_result: !byte $ff
loan_failed:
    sta parse_result
    jmp restore
emit_nmi:
    +desktop_project_nmi
"""


LEGACY = b"""unit Small;
interface function Value: word;
implementation
var S: word;
function Value: word;
begin S := 1; while S < 4 do S := S + 1; Value := S end;
end.
""".replace(b"\n", b"\r")

WORKER = """
* = $8900
    lda #2
    jsr rp_wide_begin_app
    lda term_paging
    sta paged_result
    jsr rp_wide_pascal_emit
    rts

paged_result: !byte 0
rp_image_buffer = $9200
rp_wide_metadata = $91e0
rp_image_external_dma = 1
rp_image_chunk: !byte 0
!source "appimage/rp_appimage_layout.inc"
!source "appimage/rp_appimage_dma.asm"
!source "appimage/rp_wide_link.asm"
pascal_worker_first_end:
!if * > compare_literal { !error "Worker crosses the compiler's literal comparisons" }
* = $8b40
pascal_worker_second:
!if * < compare_literal+31 { !error "Worker crosses the compiler's literal comparisons" }
!source "appimage/rp_wide_names.asm"
pascal_worker_second_end:
!if * > rp_wide_metadata { !error "Wide Pascal worker overlaps metadata" }
* = $e000
pascal_worker_emit:
!source "appimage/rp_wide_pascal.asm"
!if * > $fffa { !error "Wide Pascal worker overlaps interrupt vectors" }
"""

EXPORT_WRITER = """
!source "appimage/rp_appimage.asm"
!source "appimage/rp_wide_source.asm"
!if * > $5500 { !error "Wide Pascal exporter overlaps compiler scratch" }
"""


def fixture():
    head = """unit BigPas;
interface
function Main: word;
procedure Resume;
procedure Suspend;
implementation
var S: word = 3;
"""
    helpers = "".join(f"procedure {letter}(N: word);\nbegin if N = 4 then begin\n"
                      + "S := S + N;\n" * 32 + "end\nend;\n" for letter in "ABCDE")
    body = """function Main: word;
begin
  while S < 4 do S := S + 1;
  A(4); B(5); C(4); D(4); E(4);
  Main := S
end;
procedure Resume;
begin S := S + 2 end;
procedure Suspend;
begin S := S + 1 end;
end.
"""
    return (head + helpers + body).replace("\n", "\r").encode()


def verify(runtime, folder, readyos_base):
    source = folder / "input.seq"
    payload = fixture()
    source.write_bytes(payload + b"\0")
    legacy = folder / "legacy.seq"
    legacy.write_bytes(LEGACY + b"\0")
    driver = assemble(folder, "driver", symbol_import(runtime) + DRIVER,
                      fixture_size=len(payload), legacy_size=len(LEGACY))
    worker = assemble(folder, "worker", symbol_import(runtime) + WORKER)
    exporter = assemble(folder, "export", symbol_import(worker) + EXPORT + EXPORT_WRITER)
    layout = symbols_for(driver) | symbols_for(worker) | symbols_for(exporter)
    binary = worker.read_bytes()
    start = int.from_bytes(binary[:2], "little")
    second = layout["pascal_worker_second"]
    emit = layout["pascal_worker_emit"]
    first_file, second_file, emit_file = (folder / f"worker-{part}.prg" for part in ("first", "second", "emit"))
    first_file.write_bytes(binary[:layout["pascal_worker_first_end"]-start+2])
    second_end = layout["pascal_worker_second_end"] - start + 2
    second_file.write_bytes(second.to_bytes(2, "little") + binary[second-start+2:second_end])
    emit_file.write_bytes(emit.to_bytes(2, "little") + binary[emit-start+2:])
    disk = folder / "pascal.d81"
    disk_command("-format", "wide pascal,01", "d81", disk)
    statuses = folder / "status"
    pages = folder / "pages"
    paged = folder / "paged"
    commands = [f'load "{runtime}" 0', f'load "{driver}" 0']
    for label in ("read_source", "emit_ready", "export_ready", "legacy_source", "done"):
        commands.append(f'break {layout[label]:04x}')
    commands.extend((f'g {layout["start"]:04x}', f'bload "{source}" 0 {layout["source"]:04x}', 'x',
                     f'load "{first_file}" 0', f'load "{second_file}" 0', f'load "{emit_file}" 0', 'x',
                     f'load "{exporter}" 0', 'x',
                     f'bsave "{pages}" 0 {layout["rp_wide_size"]:04x} {layout["rp_wide_size"]+1:04x}',
                     f'bsave "{paged}" 0 {layout["paged_result"]:04x} {layout["paged_result"]:04x}',
                     f'bload "{legacy}" 0 {layout["source"]:04x}', 'x',
                     f'bsave "{statuses}" 0 {layout["parse_result"]:04x} {layout["legacy_result"]:04x}'))
    log = run_vice(folder, commands, "-reu", "-reusize", "256", "-drive8type", "1581",
                   *FAST_DRIVE, "-8", str(disk))
    assert statuses.read_bytes() == b"\0\0\0\x04", (statuses.read_bytes().hex(), log)
    assert paged.read_bytes()[0] & 0x80
    size = int.from_bytes(pages.read_bytes(), "little")
    assert size >= 5 * 1024, size

    prg, hosted = folder / "app.prg", folder / "apphost.prg"
    disk_command(disk, "-read", "wide.prg,p", prg)
    disk_command(disk, "-read", "widehost,p", hosted)
    data = prg.read_bytes()
    assert data.startswith(BASIC)
    assert len(hosted.read_bytes()) == size + 2
    start = 0x1000 - 0x0801 + 2
    assert data[start+256:] == hosted.read_bytes()[258:]

    boot = assemble(folder, "boot", BOOT)
    done = symbols_for(boot)["done"]
    result = folder / "main-result"
    run_vice(folder, [f'load "{prg}" 0', f'load "{boot}" 0', f'break {done:04x}',
                      'g 0200', f'bsave "{result}" 0 02a7 02a8'], "+reu")
    assert result.read_bytes() == b"\x04\x02", result.read_bytes().hex()

    # Resume starts with LDA abs of S. Read the generated absolute operand
    # to verify that the packaged launcher keeps the word in app RAM.
    image = hosted.read_bytes()
    resume_jump = layout["rp_wide_resume_jump"] - 0x1000 + 2
    resume = int.from_bytes(image[resume_jump+1:resume_jump+3], "little")
    offset = resume - 0x1000 + 2
    assert image[offset] == 0xAD
    state = int.from_bytes(image[offset+1:offset+3], "little")
    disk = package(readyos_base, folder, hosted, prg)

    def lifecycle(monitor, symbols):
        monitor.break_once(symbols["rp_os_return"])
        basic_run(monitor, b"PREBOOT")
        monitor.wait_state(state, b"\x05\x02", timeout=25)
        token = monitor.memory(symbols["rp_os_token"])
        assert token != b"\0"
        monitor.wait_state(symbols["rp_os_token"], b"\0")
        monitor.wait_for("READY OS")
        monitor.break_once(symbols["rp_os_return"])
        monitor.keyboard(b"\r")
        monitor.wait_state(state, b"\x08\x02")
        assert monitor.memory(symbols["rp_os_token"]) == token

    run_monitor(disk, None, layout, lifecycle, reu_kib=128, vice_args=FAST_DRIVE)
    print(f"VICE emitted and ran a {size}-byte native Pascal app in BASIC and ReadyOS.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, default=ROOT / "build/combined/runtimepascal.prg")
    parser.add_argument("--readyos-base", type=Path, default=DEFAULT_DISK)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-wide-pascal-") as directory:
        verify(args.runtime.resolve(), Path(directory), args.readyos_base.resolve())


if __name__ == "__main__":
    main()

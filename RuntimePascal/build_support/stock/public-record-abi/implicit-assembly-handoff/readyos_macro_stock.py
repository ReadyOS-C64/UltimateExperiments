"""Build the recovery packet from the exact packed ReadyOS bootstrap seed."""

from os import environ
from pathlib import Path
from re import findall, subn
from shutil import copyfile
from subprocess import run

from pack_boot import checked_header


HERE = Path(__file__).resolve().parent


def edit(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"ReadyOS macro stock hook moved in {path.name}")
    path.write_text(text.replace(before, after))


def configure_shell_loan(stage):
    source = stage / "src"
    edit(source / "main.asm", "asm_macro_text_reu = $7000\n",
         "asm_macro_text_reu = $7000\n"
         "macro_worker_ram = indexed_gateway_loan_ram+$100\n"
         "macro_worker_limit = host_shell_end\n")


def configure(stage):
    configure_shell_loan(stage)
    source = stage / "src"
    edit(source / "resident.asm", "    jsr restore_asm_loans\n",
         "restore_asm_buffer_call = *+1\n    jsr restore_asm_loans\n")
    edit(source / "main.asm", "macro_worker_limit = host_shell_end\n",
         "macro_worker_limit = host_shell_end\nmacro_worker_seal = 0\n")
    edit(source / "asmmacro.asm", "    ldy #>emitter_imports\n    jsr macro_page_dma\n",
         "    ldy #>emitter_imports\n    jsr prepare_macro_output\n")


def configure_loader(stage):
    source = stage / "src"
    graph = source / "asmgraphstock.asm"
    string = graph.read_text()
    # Use the existing graph reader's bounded file loop for both packets.
    start = string.index("asm_graph_disk_read = *\n")
    end = string.index(".damaged:\n", start)
    string = string[:start] + """asm_graph_disk_read = *
    ldx #>asm_graph_ram
    ldy #>asm_graph_packet_end
    jsr prepare_asm_stock_read
    lda #.end_name-.name
    ldx #<.name
    ldy #>.name
    jsr read_asm_stock
    bcs .io
    jsr check_asm_graph
    bne .damaged
!ifdef asm_graph_warm_cache {
    lda #$90
    jsr transfer_asm_graph_cache
.ready:
}
    jmp asm_graph_end
.io:
    lda #err_source_io
    bne .fail
""" + string[end:]
    first = string.index(".close:\n", start)
    last = string.index(".name:\n", first)
    string = string[:first] + string[last:]
    graph.write_text(string + '\n!source "src/readyos-macro-loader.asm"\n')
    # Both the bounded reader and the cache transfer set the checksum base.
    edit(graph, "    lda #0\n    sta dma_c64\n    lda #>asm_graph_ram\n    sta dma_c64+1\n"
         "    ldx #>asm_graph_packet_end\n", "    ldx #>asm_graph_packet_end\n")
    edit(source / "asmmacrolibrary.asm", "    jsr $ffbd\n    lda #lf_source\n"
         "    ldx macro_library_drive\n    ldy #2\n    jsr $ffba\n    jsr $ffc0\n",
         "    jsr open_asm_source\n")
    copyfile(HERE / "readyos-macro-loader.asm", source / "readyos-macro-loader.asm")


def worker_packets(stage, image):
    layout = {key: int(value, 16) for key, value in findall(
        r"\b(\w+)\s*=\s*\$(\w+)", (stage / "app.sym").read_text())}
    stock = build_packet(image, layout)
    return stock, checked_header(assemble_worker(stage, int.from_bytes(stock[-2:], "little")), 256, 0)


def assemble_worker(stage, stock_seal):
    for name in ("readyos-macro-arm.asm", "readyos-macro-stock.asm"):
        copyfile(HERE / name, stage / name)
    assembler = stage / "macro-worker.asm"
    assembler.write_text('!source "app.sym"\n'
                         f'macro_stock_seal = ${stock_seal:04x}\n'
                         '* = macro_worker_ram\n!source "readyos-macro-arm.asm"\n')
    binary = stage / "macro-worker.bin"
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", binary, assembler],
        cwd=stage, check=True)
    return binary.read_bytes()


def set_seal(stage, worker):
    set_macro_control_seal(stage, "macro_worker_seal", worker[-2:])


def set_macro_control_seal(stage, symbol, seal):
    symbols = stage / "app.sym"
    text = symbols.read_text()
    layout = {key: int(value, 16) for key, value in findall(
        r"\b(\w+)\s*=\s*\$(\w+)", text)}
    raw_path = stage / "app.raw.prg"
    raw = bytearray(raw_path.read_bytes())
    origin = int.from_bytes(raw[:2], "little") - 2
    offset = layout["seed_asm_macro_control"] - layout["asm_macro_control_ram"] - origin
    for digit, value in zip(("lo", "hi"), seal, strict=True):
        address = offset + layout[f"{symbol}_{digit}"]
        if not (1 <= address < len(raw)) or raw[address-1] != 0xc9:
            raise ValueError("Macro Control seal does not name an immediate comparison")
        raw[address] = value
    word = int.from_bytes(seal, "little")
    text, count = subn(rf"(?m)^([ \t]*{symbol}[ \t]*=[ \t]*)\$[0-9a-fA-F]+",
                       lambda match: f"{match[1]}${word:04x}", text)
    if count != 1:
        raise ValueError("Expected one Macro Control seal symbol")
    raw_path.write_bytes(raw)
    symbols.write_text(text)


def build_packet(image, layout):
    program = image.read_bytes()
    origin = int.from_bytes(program[:2], "little") - 2
    index = layout["boot_extra_seed"]

    def seed_word(name):
        low = program[layout[f"boot_seed_{name}_lo"] - origin + index]
        high = program[layout[f"boot_seed_{name}_hi"] - origin + index]
        return low | (high << 8)

    start = seed_word("source") - origin
    extent = (layout["parse_helpers_end"] - 0x1000) - layout["host_parse_reu"]
    if not (seed_word("length") == extent and 0 <= start <= len(program) - extent):
        raise ValueError("Macro recovery stock disagrees with the ReadyOS bootstrap extent")
    return checked_packet(program[start:start + extent], layout)


def checked_packet(seed, layout):
    extent = (layout["parse_helpers_end"] - 0x1000) - layout["host_parse_reu"]
    amount = layout["asm_macro_text_reu"] + layout["asm_macro_text_bytes"] - layout["host_parse_reu"]
    if len(seed) != extent or not (0 < amount <= extent and not amount % 256):
        raise ValueError("Macro recovery stock disagrees with the ReadyOS seed")
    return checked_header(seed[:amount], amount + 256, 0)

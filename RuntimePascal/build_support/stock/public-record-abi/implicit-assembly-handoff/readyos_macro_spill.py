"""Shelve long expansion text until the checked graph can arm recovery."""

from pathlib import Path
from runpy import run_path
from shutil import copyfile
from struct import pack

from pack_boot import pack_block


HERE = Path(__file__).resolve().parent
STOCK = run_path(str(HERE / "readyos_macro_stock.py"))
edit = STOCK["edit"]


def configure(stage):
    STOCK["configure_shell_loan"](stage)
    source = stage / "src"
    # Emit can return its ordinary loans while the deferred Record pass
    # still needs its CPU workspace. Restore compiler stock before Link.
    edit(source / "compilecandidate.asm", "    jsr return_compiler_tool\n",
         "compiler_return_call = *+1\n    jsr return_compiler_tool\n")
    main = source / "main.asm"
    # The indexed gateway has 13 bytes of padding before its Emit suffix.
    # Move that much more of Emit out of the shared phase and opcode span.
    edit(main, "asm_opcode_token_bytes = $299\n", "asm_opcode_token_bytes = $2a7\n")
    edit(main, "indexed_gateway_emit_bytes = 62\n", "indexed_gateway_emit_bytes = 75\n")
    expression = source / "asmexpression.asm"
    edit(expression, "    sta dma_reu+2\n    sty dma_c64+1\n",
         "    sta dma_reu+2\nmacro_dma_cpu_page:\n    sty dma_c64+1\n")
    edit(expression, "!if hosted {\n    lda host_reu_bank\n",
         "macro_dma_app_bank:\n!if hosted {\n    lda host_reu_bank\n")
    # Keep the addresses used by the already full packed encoder stable.
    with expression.open("a") as stream:
        stream.write('''
; Upper text in backed ReadyOS belongs to the idle Pascal archives.
; Carry returns set only for an upper page in bankless ReadyOS. Writers
; defer that transfer until the graph arms recovery, while readers use it.
macro_text_page_dma:
    cmp #>host_parse_reu
    bcc macro_page_dma
    jsr source_reu_setup
    lda dma_reu+2
    cmp #$ff
    bne macro_dma_cpu_page
    beq macro_dma_app_bank
''')
    for name in ("asmmacrocontrol.asm", "macro-next-page.asm"):
        edit(source / name, "    ldy #>asm_source_page\n    jsr macro_page_dma\n",
             "    ldy #>asm_source_page\n    jsr macro_text_page_dma\n")
    # Both disk-sized source windows fetch into the same CPU page.
    control = source / "asmmacrocontrol.asm"
    edit(control, "    jsr macro_text_page_dma\n    lda #$91\n    jsr dma\n"
         "    ldy macro_input\n    lda #>asm_source_page\n    bne .patch\n",
         "    jsr macro_text_page_dma\n    jmp .fetch\n")
    edit(control, "    inc dma_len+1\n    lda #$91\n    jsr dma\n"
         "    lda #>asm_source_page\n    bne .patch\n",
         "    inc dma_len+1\n.fetch:\n    lda #$91\n    jsr dma\n"
         "    ldy macro_input\n    lda #>asm_source_page\n    bne .patch\n")
    graph = source / "asmgraphstock.asm"
    # These gaps move to one contiguous block after the qualifier bootstrap.
    for name, old, new in (
        ("asm_graph_call_target", "10", "06"),
        ("asm_graph_find_routine", "136", "12c"),
        ("macro_graph_scan_addresses", "190", "186"),
        ("macro_graph_word_directive", "1f0", "1dd"),
        ("macro_graph_keep", "230", "21d"),
        ("asm_graph_note_source", "270", "244"),
        ("macro_graph_close", "290", "257"),
        ("asm_graph_stage_qualifier", "2c8", "28f"),
    ):
        edit(graph, f"{name} = asm_graph_ram+${old}\n", f"{name} = asm_graph_ram+${new}\n")
    edit(graph, "asm_graph_return_tail = macro_graph_call_name-$10\n",
         "asm_graph_return_tail = macro_graph_call_name-$c\n")
    with graph.open("a") as stream:
        stream.write('''
macro_graph_spill = 1
macro_graph_worker_wire = asm_graph_ram+$342
macro_graph_commit = asm_graph_ram+$4ad
!source "src/readyos-macro-spill.asm"

open_asm_source:
    jsr $ffbd
    jsr host_source_drive
    lda #lf_source
    ldy #2
    jsr $ffba
    jmp $ffc0
''')
    copyfile(HERE / "readyos-macro-spill.asm", source / "readyos-macro-spill.asm")
    edit(source / "asmmacro.asm", "    ldy #>emitter_imports\n    jsr macro_page_dma\n"
         "    lda #$90\n    jmp dma\n", "    jmp spill_macro_page\n")
    edit(source / "asmmacrolibrary.asm", "    jsr $ffbd\n    lda #lf_source\n"
         "    ldx macro_library_drive\n    ldy #2\n    jsr $ffba\n    jsr $ffc0\n",
         "    jsr open_asm_source\n")
    edit(source / "asmmacrolibrary.asm", ".open:\n    jsr host_source_drive\n    stx macro_library_drive\n"
         "    lda #0\n    jsr $ffbd                    ; SETNAM\n    lda #lf_command\n"
         "    ldx macro_library_drive\n",
         ".open:\n    lda #0\n    jsr $ffbd                    ; SETNAM\n    jsr host_source_drive\n"
         "    lda #lf_command\n")
    edit(graph, "    jsr $ffbd\n    jsr host_source_drive\n    lda #lf_source\n    ldy #2\n"
         "    jsr $ffba\n    jsr $ffc0\n    bcs .io\n", "    jsr open_asm_source\n    bcs .io\n")
    edit(graph, ".ready:\n}\n!ifdef asm_signed_aliases {\n", ".ready:\n}\n    jsr macro_graph_commit\n"
         "!ifdef asm_signed_aliases {\n")
    # The initial backup and the warm fetch both select the graph's checksum base.
    edit(graph, "    lda #0\n    sta dma_c64\n    lda #>asm_graph_ram\n    sta dma_c64+1\n"
         "    ldx #>asm_graph_packet_end\n", "    ldx #>asm_graph_packet_end\n")
    # Checkout saves the Layout loan before testing the cache or disk. Its
    # descriptor already names this CPU window and the full packet length.
    edit(graph, ".transfer:\n    jsr source_reu_setup\n    stx dma_reu+2\n"
         "    lda #>asm_graph_ram\n    sta dma_c64+1\n"
         "    lda #asm_graph_packet_pages\n    sta dma_len+1\n",
         ".transfer:\n    sta dma_reu+1\n    stx dma_reu+2\n")
    # A fresh Macro Control image supplies the store operand for each Build.
    edit(graph, "    lda #>asm_graph_ram\n    sta .store+2\n    lda #0\n    sta .store+1\n", "")
    edit(graph, "    jsr $ffb7\n    tay\n    inc .store+1\n    bne .status\n"
         "    inc .store+2\n    lda .store+2\n    cmp #>asm_graph_packet_end\n"
         "    beq .end\n.status:\n    tya\n    beq .read\n    bne .io\n.end:\n    cpy #$40\n",
         "    jsr $ffb7\n    inc .store+1\n    bne .status\n"
         "    inc .store+2\n    ldx .store+2\n    cpx #>asm_graph_packet_end\n"
         "    beq .end\n.status:\n    cmp #0\n    beq .read\n    bne .io\n.end:\n    cmp #$40\n")
    for command in ("90", "91"):
        edit(graph, f"    lda #${command}\n    jsr transfer_asm_graph_cache\n",
             f"    ldy #${command}\n    jsr transfer_asm_graph_cache\n")
    edit(graph, "transfer_asm_graph_cache:\n    pha\n", "transfer_asm_graph_cache:\n")
    edit(graph, "    sta dma_reu+1\n    stx dma_reu+2\n    pla\n    jsr dma\n    clc\n    rts\n",
         "    sta dma_reu+1\n    stx dma_reu+2\n    tya\n    clc\n    jmp dma\n")
    edit(graph, "    lda host_reu_page\n    clc\n    adc #heap_data_page+asm_graph_heap_first\n",
         "    lda #>(readyos_tail+(heap_data_page+asm_graph_heap_first)*$100)\n")
    edit(graph, ".occupied:\n        pla\n        sec\n", ".occupied:\n        sec\n")
    edit(graph, "    dec asm_graph_loaded\n    lda #$91\n    ldx #asm_graph_packet_pages\n"
         "    jsr transfer_asm_graph\n    jmp macro_abort_after_control\n",
         "    ldx #asm_graph_packet_pages\n    jsr return_graph_pages\n    jmp macro_abort_after_control\n")
    edit(graph, "    dec asm_graph_loaded\n    lda #$91\n    ldx #asm_graph_pages\n    bne transfer_asm_graph\n",
         "    ldx #asm_graph_pages\nreturn_graph_pages:\n    dec asm_graph_loaded\n"
         "    lda #$91\n    jmp transfer_asm_graph\n")
    for address, digit in ((2, "lo"), (1, "hi")):
        sign = "<" if digit == "lo" else ">"
        edit(graph, f"    lda asm_graph_packet_end-{address}\n    cmp #{sign}asm_graph_seal\n",
             f"    lda asm_graph_packet_end-{address}\nasm_graph_seal_{digit} = *+1\n"
             f"    cmp #{sign}asm_graph_seal\n")

    packet = stage / "graph-stock.asm"
    edit(packet, '    !source "readyos-qualifier-bootstrap.asm"\n',
         '    !source "readyos-qualifier-bootstrap.asm"\n'
         '    !fill macro_graph_worker_wire-*,0\n    !bin "macro-graph-worker.bin"\n')
    edit(packet, '    !source "signed-lookup-worker.asm"\n',
         '    !source "signed-lookup-worker.asm"\n'
         '    !fill macro_graph_commit-*,0\n    !source "readyos-macro-graph-commit.asm"\n')
    copyfile(HERE / "readyos-macro-graph-commit.asm", stage / "readyos-macro-graph-commit.asm")


def stage_worker(stage, layout, seal):
    worker = STOCK["assemble_worker"](stage, seal)
    wire = pack("<H", layout["macro_worker_ram"]) + pack_block(worker)
    if len(wire) > layout["asm_graph_return_tail"] - layout["macro_graph_worker_wire"]:
        raise ValueError(f"Macro graph worker takes {len(wire)} packed bytes and crosses its shelf")
    (stage / "macro-graph-worker.bin").write_bytes(wire)


def recovery_packet(image, layout):
    return STOCK["build_packet"](image, layout)


def set_graph_seal(stage, graph):
    STOCK["set_macro_control_seal"](stage, "asm_graph_seal", graph[-2:])

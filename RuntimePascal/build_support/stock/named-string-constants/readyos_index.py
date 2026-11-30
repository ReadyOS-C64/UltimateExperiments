"""Stage the checked named-index Parse worker for ReadyOS."""

from os import environ
from pathlib import Path
from runpy import run_path
from subprocess import run


HERE = Path(__file__).resolve().parent
STANDALONE = run_path(str(HERE / "standalone_index.py"))
replace = STANDALONE["replace"]


def configure_readyos_index(stage, *, bankless=False):
    run_path(str(HERE / "index_arena_layout.py"))["reserve_index_page"](stage, True)
    source = stage / "src"
    replace(source / "main.asm", "named_index_ram = array_upper_ram+$100", """readyos_named_index = 1
native_named_index = 1
named_index_ram = array_upper_ram+$100
named_index_scalar = named_index_ram
named_index_arguments = named_index_ram+$8b
named_index_declaration = named_index_ram+$a5""")
    main = source / "main.asm"
    layout = main.read_text()
    boundary = next(line for line in layout.splitlines()
                    if line.startswith("resume_asm_disk_end = "))
    prefix_end = boundary.split(" = ", 1)[1]
    if "record_mirror_seed_stage = " in layout and "bankless_record_seed_stage = " not in layout:
        # The mirror-only profile has not reserved a page for the mirror and named worker.
        prefix_end += "+$100"
    replace(main, boundary,
            f"""named_index_disk_stage = {prefix_end}
resume_asm_disk_end = named_index_disk_stage+$100
named_index_stock_reu = edit_arena_reu+$100
!if <named_index_disk_stage | resume_asm_disk_end > compiler_key_ram {{
    !error "named-index companion page crosses its aligned staging window"
}}
!if named_index_stock_reu+$100 > edit_arena_reu+array_arena_bytes {{
    !error "named-index stock crosses the Edit arena"
}}""")
    replace(source / "main.asm", "resume_asm_loader_ram = comparison_disk_end-$a0",
            "resume_asm_loader_ram = comparison_disk_end-$c0")
    replace(source / "named-string-readyos.asm",
            "named_string_seed_stage = resume_asm_disk_end-2-named_string_seed_capacity",
            "named_string_seed_stage = named_index_disk_stage-2-named_string_seed_capacity")
    replace(source / "resumeasmstock.asm", "    cmp #$40\n    bne .done",
            "    cmp #$40\n    beq +\n    rts\n+")
    replace(source / "resumeasmstock.asm", "    jsr checksum_through_page\n    bne .done",
            "    jsr checksum_through_page\n    beq +\n    rts\n+")
    replace(source / "resumeasmstock.asm", """    jmp unpack_staged_block
.done:""", """    jsr unpack_staged_block
    ldx parser_helpers_bank
    inx
    beq .done
    lda #>named_index_stock_reu
    jsr source_reu_setup
    lda #>named_index_disk_stage
    sta dma_c64+1
    inc dma_len+1
    lda #$90
    jmp dma
.done:""")
    replace(source / "parsebool.asm", "    jsr boolean_group", "    jsr classify_string_or_boolean_group")
    replace(source / "parsebool.asm", "    jsr try_string_comparison", "    jsr try_compound_string_comparison")
    replace(source / "named-string-guard.asm",
            "    bit named_strings_available\n    bmi .ready\n    jmp provider_stock_failure\n.ready:\n    jmp compile_current",
            """    ldx parser_helpers_bank
    cpx #$ff
    beq .unavailable
    bit named_strings_available
    bmi .ready
.unavailable:
    jmp provider_stock_failure
.ready:
    jmp compile_current""")
    comparison = source / "compilecomparison.asm"
    code = comparison.read_text()
    begin = code.index("    ; Install these calls")
    end = code.index("\nparse_with_retry:")
    comparison.write_text(code[:begin] + (HERE / "readyos-index-parse.asm").read_text() + code[end:])
    replace(comparison, """!if hosted {
    ; The eighth fixed Buffer owns the archive entry page on bankless ReadyOS.
    ldx parser_helpers_bank
    inx
    beq .done
}
""", "")
    probe = source / "stringexpressionprobe.asm"
    replace(probe, """    jsr note_ordinal_name
    bcs .value
    jmp .suffix
.value:""", """    jsr note_ordinal_name
    bcc .suffix""")
    replace(probe, """    bcc .suffix
    bcs .stop
.operator:""", """    bcc .suffix
.stop:
    lda .marks
    rts
.operator:""")
    replace(probe, """    jmp .leaf
.stop:
    lda .marks
    rts
.close:""", """    jmp .leaf
.close:""")
    replace(source / "editarena.asm", """    lda edit_length+1
    sec
    sbc #source_cpu_pages-1-parse_arena_prefix_pages
    cmp #parse_direct_pages+parse_arena_prefix_pages
    bcc swap_array_pages
    lda #parse_direct_pages+parse_arena_prefix_pages""",
            """    lda #parse_arena_prefix_pages
    ldx source_parked
    beq swap_array_pages
    lda #parse_direct_pages+parse_arena_prefix_pages""")
    replace(source / "recordparameterhooks.asm",
            "+record_patch array_parameter_shape_hook,$20,select_frame_argument_subscript",
            "+record_patch array_parameter_shape_hook,$20,named_index_arguments")
    replace(stage / "named-string-worker.asm", "    sta declaration_shapes,x",
            "    jsr named_index_declaration")

    packer = stage / "tools/pack_boot.py"
    replace(packer, '    cold_comparison = code_image("comparison_parse")', '''    cold_comparison = code_image("comparison_parse")
    if "readyos_named_index" in symbols:
        indexed_page = (Path(__file__).resolve().parent.parent / "named-index-page.bin").read_bytes()
        if len(indexed_page) != 256:
            raise ValueError("ReadyOS named-index stock must occupy one page")
        payload = bytearray(cold_comparison)
        for entry, value in zip(("named_index_check_low", "named_index_check_rolling"), indexed_page[-2:]):
            offset = symbols[entry] - symbols["comparison_parse_ram"]
            if not 1 <= offset < len(payload) or payload[offset - 1] != 0xc9:
                raise ValueError("ReadyOS named-index seal must patch a comparison immediate")
            payload[offset] = value
        cold_comparison = bytes(payload)''')
    replace(packer, '        parse = code_image("comparison_parse")', '        parse = cold_comparison')
    replace(packer, "                    or worker_offset + worker_capacity != resume_capacity - 2):",
            '''                    or worker_offset + worker_capacity
                    != symbols["named_index_disk_stage"] - symbols["resume_asm_disk_stage"] - 2):''')
    replace(packer, '            comparison_file.extend(checked_header(resume_stock, resume_capacity, 0))',
            '''            if "readyos_named_index" in symbols:
                offset = symbols["named_index_disk_stage"] - symbols["resume_asm_disk_stage"]
                if len(resume_stock) > offset or offset + 256 != resume_capacity:
                    raise ValueError("ReadyOS named-index page crosses the resume stream")
                # End the first slice with zero sums. The complete stream
                # then gets the same footer as the independently sealed page.
                prefix = checked_header(resume_stock, offset, 0)
                resume_stock = prefix + indexed_page[:254]
            sealed_resume = checked_header(resume_stock, resume_capacity, 0)
            if "readyos_named_index" in symbols and sealed_resume[-256:] != indexed_page:
                raise ValueError("ReadyOS resume seal changed the named-index page")
            comparison_file.extend(sealed_resume)''')
    if bankless:
        configure_bankless_index(stage)


def configure_bankless_index(stage):
    source = stage / "src"
    main = source / "main.asm"
    # The reader takes the Parse page tail. Move its dispatch back to the
    # comparison overlay and the adjacent disk installer forward by eight bytes.
    replace(main, "comparison_app_parse_capacity = $273",
            "comparison_app_parse_capacity = $27b")
    replace(main, "local_record_tail_reu = $6ec0", "local_record_tail_reu = $6ec8")
    replace(main, "local_record_tail_bytes = $140", "local_record_tail_bytes = $138")
    record_tail = next(line for line in main.read_text().splitlines()
                       if line.startswith("local_record_app_tail_bytes = "))
    replace(main, record_tail, f"{record_tail}+7")
    replace(main, "record_stock_install_ram = comparison_disk_stage+$3c0",
            "record_stock_install_ram = comparison_disk_stage+$3c8")
    # Retain the other packed extents by exchanging bytes across adjacent packets.
    replace(main, "host_mid_token_bytes = $69d", "host_mid_token_bytes = $6a0")
    replace(main, "asm_typed_token_bytes = $33c", "asm_typed_token_bytes = $339")
    replace(main, "host_high_stage = $5736", "host_high_stage = $5735")
    replace(main, "host_high_token_bytes = $4ea", "host_high_token_bytes = $4eb")
    replace(main, "asm_abi_token_bytes = $955+$11*hosted+intern_typed_imports",
            "asm_abi_token_bytes = $954+$11*hosted+intern_typed_imports")
    replace(main, "asm_header_token_bytes = $1c2", "asm_header_token_bytes = $1c5")
    replace(main, "asm_validate_token_bytes = $da", "asm_validate_token_bytes = $d7")
    replace(main, "asm_header_ram = branch_mode-$0e", "asm_header_ram = branch_mode-$1a")
    replace(main, "readyos_named_index = 1", """readyos_named_index = 1
readyos_bankless_named_index = 1
bankless_abi_shell = $1100
bankless_abi_reader_offset = $ae
bankless_abi_reader_bytes = 72
keep_packed_parse = named_index_ram+bankless_abi_reader_offset+bankless_abi_reader_bytes""")
    replace(main, "asm_abi_snapshot_ram = window", """asm_abi_snapshot_ram = window
bankless_index_reu = asm_abi_snapshot_ram-$1000+$100""")
    replace(main, '!if record_workspace_tail_reu < asm_macro_backup_reu+comparison_parse_bytes',
            """!if bankless_abi_shell < host_shell_begin | bankless_abi_shell+bankless_abi_reader_bytes > expand_parse_scanner {
    !error "bankless ABI input crosses the inactive shell"
}
!if <bankless_index_reu | bankless_index_reu+$100 > qualified_native_reu {
    !error "bankless named index overlaps the native qualifier"
}
!if record_workspace_tail_reu < asm_macro_backup_reu+comparison_parse_bytes""")
    replace(source / "resumeasmstock.asm", """    beq .done
    lda #>named_index_stock_reu
    jsr source_reu_setup""", """    beq .bankless_index
    lda #>named_index_stock_reu
    jsr source_reu_setup
    inc dma_len+1
    bne .install_index
.bankless_index:
    lda #>bankless_index_reu
    ldy #1
    jsr prepare_snapshot_pages
.install_index:""")
    replace(source / "resumeasmstock.asm", """    lda #>named_index_disk_stage
    sta dma_c64+1
    inc dma_len+1""", """    lda #>named_index_disk_stage
    sta dma_c64+1""")
    replace(source / "resumeasmstock.asm", """    beq .next
    rts
.last:
    cmp #$40
    beq +
    rts
+""", """    beq .next
.aborted:
    rts
.last:
    cmp #$40
    bne .aborted""")
    replace(source / "resumeasmstock.asm", "    jsr checksum_through_page\n    beq +\n    rts\n+",
            "    jsr checksum_through_page\n    bne .aborted")
    replace(source / "resumeasmstock.asm", "    jmp dma\n.done:\n    rts", "    jmp dma")
    replace(source / "named-string-guard.asm", """    ldx parser_helpers_bank
    cpx #$ff
    beq .unavailable
""", "")
    comparison = source / "compilecomparison.asm"
    replace(comparison, """    jsr swap_parse_arena
    jsr .parse
    php
    pha
    jsr swap_parse_arena
    pla
    plp
.done:
    rts
.parse:""", """    jsr swap_readyos_named_index""")
    replace(comparison, "\nparse_with_retry:", '\n!source "src/bankless-index-swap.asm"\n\nparse_with_retry:')
    replace(comparison, "    ; A is the status. Only a first-pass table overflow enables retry.",
            """    ; The eighth fixed Buffer owns the archive page on bankless ReadyOS.
    ldx parser_helpers_bank
    inx
    beq .done
    ; A is the status. Only a first-pass table overflow enables retry.""")
    replace(comparison, "    jmp paged_parse\n", "    jmp paged_parse\n.done:\n    rts\n")
    packed_fallback = """keep_packed_parse:
    lda #$90
    jsr indexed_parse_cache_transfer
    jmp decode_indexed_parse_range_stock
"""
    replace(comparison, packed_fallback, "")
    (stage / "named-index-packed-fallback.asm").write_text(packed_fallback.split("\n", 1)[1])
    replace(source / "stringexpressionprobe.asm", """    ora string_expression_left_kind
    beq .no
    sec
    bcs .restore
.no:
    clc
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    rts
""", """    ora string_expression_left_kind
    cmp #1
.restore:
    pla
    sta source_read+2
    pla
    sta cursor
    rts
.no:
    clc
    bcc .restore
""")
    (source / "bankless-index-swap.asm").write_text((HERE / "bankless-index-swap.asm").read_text())
    replace(source / "parsescan.asm", """    jsr compile_with_comparison
    php
    pha
    jsr swap_comparison_parse""", """    jsr compile_with_comparison
    php
    pha
    jsr swap_readyos_named_index
    jsr swap_comparison_parse""")
    emitter = source / "asmemit.asm"
    replace(emitter, "    jsr asm_macro_prepass\n    ldx #1\n!if public_array_callers {",
            "    jsr asm_macro_prepass\n!if public_array_callers {")
    replace(emitter, "} else {\n    jsr load_asm_seed", "} else {\n    ldx #1\n    jsr load_asm_seed")
    macro_bridge = source / "asmmacrobridge.asm"
    bridge = """; The macro backup can cover the start of the ABI tool.
!zone transfer_macro_workspace
transfer_macro_workspace:
    ldx #phase_transfer_macro_workspace
    jmp transfer_phase_data
"""
    replace(macro_bridge, """; This loan may also cover the start of the ABI tool. Return it
; before either starting Emit or unwinding an unsuccessful prepass.
!zone transfer_macro_workspace
transfer_macro_workspace:
    ldx #phase_transfer_macro_workspace
    jmp transfer_phase_data
""", "")
    replace(main, '    !source "src/lengthbyteemit.asm"\n}',
            '    !source "src/lengthbyteemit.asm"\n'+bridge+'}')
    park_layout = """    lda #>asm_layout_ram
    ldy #>asm_layout_end
    jsr park_execution_range"""
    replace(emitter, park_layout, "    jsr park_asm_layout")
    replace(macro_bridge, park_layout, "    jsr park_asm_layout")
    replace(main, '    !source "src/named-string-guard.asm"\n}', '''    !source "src/named-string-guard.asm"
park_asm_layout:
    lda #>asm_layout_ram
    ldy #>asm_layout_end
    jmp park_execution_range
}''')
    replace(emitter, "    sta .twice+1\n    asl\n    clc", """    sta .twice+1
    asl                         ; an ordinal below 64 leaves carry clear""")
    replace(emitter, "    tax\n    jsr verify_asm_seed", """    tax
    ; In bankless mode the named-index page backs this part of the ABI
    ; stock. Repair the staging image before its existing checksum.
    cpx #3
    bne .verify
    ldy parser_helpers_bank
    iny
    bne .verify
    ldx #bankless_abi_staged_seed
    jsr verify_bankless_abi_stage
    bne asm_tool_unavailable
    ldy #bankless_abi_reader_bytes-1
.repair_abi:
    lda asm_abi_packed_ram+$100+bankless_abi_reader_offset,y
    sta bankless_abi_shell,y
    dey
    bpl .repair_abi
    jsr bankless_abi_shell
    ldx #3
    bcs asm_tool_unavailable
.verify:
    jsr verify_asm_seed""")
    guard = source / "asmguard.asm"
    replace(guard, "asm_seed_count = 10", """asm_seed_count = 10
bankless_abi_staged_seed = asm_seed_count
!if asm_seed_count > 64 { !error "Assembly seed ordinal exceeds the descriptor index" }""")
    replace(guard, "asm_seed_sum_lo: !fill asm_seed_count,0\nasm_seed_sum_hi: !fill asm_seed_count,0",
            "asm_seed_sum_lo: !fill asm_seed_count+1,0\nasm_seed_sum_hi: !fill asm_seed_count+1,0")
    bookmark = guard.read_text().split("; Save the source cursor", 1)[1]
    bookmark = "; Save the source cursor" + bookmark
    replace(guard, bookmark, "")
    header = source / "asmheader.asm"
    with header.open("a") as handle:
        handle.write("\n" + bookmark)
    replace(guard, "!zone verify_asm_seed\nverify_asm_seed:", """; Ignore the named page's self-seal here. A different page can carry a
; valid footer and restore the same totals across the entire ABI stream.
verify_bankless_abi_stage:
    lda #0
    sta asm_abi_packed_ram+$1fe
    sta asm_abi_packed_ram+$1ff

!zone verify_asm_seed
verify_asm_seed:""")
    replace(guard, ".done:\n    rts\n.pages:", ".done:\nverified_seed_return = *\n    rts\n.pages:")
    replace(guard, """    jsr verify_asm_seed
    beq +
    lda #$92
    jsr dma
    jmp asm_tool_unavailable
+   rts""", """    jsr verify_asm_seed
    beq verified_seed_return
    lda #$92
    jsr dma
    jmp asm_tool_unavailable""")
    replace(source / "publicarraycallers.asm", "    jmp parse_public_array_subscript\n\nparse_public_array_subscript:",
            "\nparse_public_array_subscript:")
    macro = source / "asmmacro.asm"
    replace(macro, """    cmp #'9'+1
    bcs .letter
    cpx #0
    bne .save
    beq .pad
.letter:""", """    cmp #'9'+1
    bcc .digit""")
    replace(macro, """    jsr macro_step
    jmp .next
.pad:
    lda #0""", """    jsr macro_step
    jmp .next
.digit:
    cpx #0
    bne .save
.pad:
    lda #0""")
    begin = main.read_text().split("shell_help:\n", 1)[1].split("end_shell_help:", 1)[0]
    replace(main, begin, """    !text "F1 BUILD F3 RUN F5 NEW F7 QUIT",13
    !text "F6",msg_release," RAM F8 NEXT",13
    !text "F2 ",msg_load," F4 SAVE",13
    !text msg_ctrl,"I ",msg_load," ",msg_ctrl,"O SAVE",13
    !text msg_ctrl,"L ",msg_load," ",msg_library," ",msg_ctrl,"E EDIT",13
    !text msg_ctrl,"R",msg_release," ",msg_ctrl,"U UN",msg_load," ",msg_dll,13
    !text msg_ctrl,"D STATUS ",msg_ctrl,"G ERR",13
    !text msg_ctrl,"W LIST ",msg_ctrl,"K UPDATE ",msg_source,13
    !text msg_ctrl,"Y RE",msg_load," ",msg_ctrl,"F RUN EX",msg_port,13,0
""")
    replace(main, "shell_help_token_bytes = $9a",
            "shell_help_token_bytes = $9a-bankless_abi_phase_bytes")
    phase_budget = next(line for line in main.read_text().splitlines()
                        if line.startswith("phase_token_budget = "))
    replace(main, phase_budget, f"bankless_abi_phase_bytes = 29\n{phase_budget}+bankless_abi_phase_bytes")
    replace(stage / "tools/pack_boot.py", '    for digit, name in enumerate(("asm_seed_sum_lo", "asm_seed_sum_hi")):',
            '''    if "bankless_abi_staged_seed" in symbols:
        index = symbols["bankless_abi_staged_seed"]
        page = (Path(__file__).resolve().parent.parent / "named-index-page.bin").read_bytes()
        if index != len(sums) or len(page) != 256 or len(abi) < 512:
            raise ValueError("Invalid bankless ABI recovery slot")
        loaned = abi[:256] + page[:-2] + bytes(2) + abi[512:]
        seal = rolling_sum(loaned, -len(loaned) & 255)
        if seal == sums[3]:
            raise ValueError("Bankless ABI loan and ABI seed have the same seal")
        sums.append(seal)
    for digit, name in enumerate(("asm_seed_sum_lo", "asm_seed_sum_hi")):''')


def assemble_readyos_index(stage, *, bankless=False):
    STANDALONE["assemble_named_index_page"](stage, "record-stock.sym")
    if bankless:
        driver = stage / "named-index-overlay.asm"
        source = HERE / "bankless-abi-reader.asm"
        with driver.open("a") as handle:
            handle.write('!if * <> named_index_ram+bankless_abi_reader_offset { !error "ABI reader moved" }\n'
                         f'!pseudopc bankless_abi_shell {{ !source "{source}" }}\n')
            handle.write('!if * <> keep_packed_parse { !error "packed Parse fallback moved" }\n'
                         '!source "named-index-packed-fallback.asm"\n')
        binary = stage / "named-index-overlay.bin"
        run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments", "-o", binary, driver.name],
            cwd=stage, check=True)
        boot = run_path(str(stage / "tools/pack_boot.py"))
        (stage / "named-index-page.bin").write_bytes(boot["checked_header"](binary.read_bytes(), 256, 0))

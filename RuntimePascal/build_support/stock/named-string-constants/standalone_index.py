"""Install the indexed-string Parse overlay in the standalone signed image."""

from pathlib import Path
from shutil import copyfile
from subprocess import run
from os import environ
from runpy import run_path

HERE = Path(__file__).resolve().parent


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"{path.name} no longer has the expected indexed-string hook")
    path.write_text(source.replace(old, new))


def configure_standalone_index(stage):
    reserve_index_page = run_path(str(HERE / "index_arena_layout.py"))["reserve_index_page"]
    reserve_index_page(stage, False)
    source = stage / "src"
    replace(source / "main.asm", "named_index_ram = array_upper_ram+$100", """standalone_named_index = 1
native_named_index = 1
named_index_ram = array_upper_ram+$100
named_index_gate = array_upper_ram+$db
named_index_scalar = named_index_ram
named_index_arguments = named_index_ram+$8b
named_index_declaration = named_index_ram+$a5""")
    replace(source / "main.asm",
            "saved_result_emit_boot_ram = saved_result_boot_ram+$200",
            """saved_result_emit_boot_ram = saved_result_boot_ram+$200
named_index_boot_ram = saved_result_emit_boot_ram+$100""")
    replace(source / "main.asm",
            '}\nend_editor_arena:',
            '''    !if * <> named_index_gate { !error "editor prefix moved" }
}
end_editor_arena:''')
    replace(source / "main.asm",
            'editor_arena_size = end_editor_arena-seed_editor_arena\n!if editor_arena_size > $ff',
            '''editor_arena_code_size = end_editor_arena-seed_editor_arena
editor_arena_size = $200
!if editor_arena_code_size > $ff''')
    replace(source / "bootmanifest.asm", 'seed_editor_arena, editor_arena_size',
            'seed_editor_arena, editor_arena_code_size')
    replace(source / "editcache.asm",
            '    lda #editor_arena_size\n    sta dma_len',
            '    inc dma_len+1')
    replace(source / "editarena.asm", '''    lda edit_length+1
    sec
    sbc #source_cpu_pages-1-parse_arena_prefix_pages
    cmp #parse_direct_pages+parse_arena_prefix_pages
    bcc swap_array_pages
    lda #parse_direct_pages+parse_arena_prefix_pages''',
            '''    ; The checked prefix is live for every Parse, including short sources.
    lda #parse_arena_prefix_pages
    ldx source_parked
    beq swap_array_pages
    lda #parse_direct_pages+parse_arena_prefix_pages''')
    cold = stage / "named-index-signature.asm"
    copyfile(source / "signatureboot.asm", cold)
    replace(cold, '    lda #3\n    jsr unpack_staged',
            '    lda #4\n    jsr unpack_staged')
    replace(cold,
            '    jsr install_saved_result_stock\n',
            '''    jsr install_indexed_saved_result_stock
    lda #>(edit_arena_reu+$100)
    jsr source_reu_setup
    inc dma_reu+2
    lda #>named_index_boot_ram
    sta dma_c64+1
    inc dma_len+1
    lda #$90
    jsr dma
''')
    replace(cold, "install_saved_result_stock:", "install_indexed_saved_result_stock:")
    replace(source / "parsescan.asm", '''compile_backed:
    lda source_parked
    beq parse_with_retry
    jsr swap_parse_arena
    jsr parse_from_arena
    php
    pha
    jsr swap_parse_arena
    pla
    plp
    rts
''', '''compile_backed:
    jsr swap_parse_arena
    jsr .parse
    php
    pha
    jsr swap_parse_arena
    pla
    plp
    rts
.parse:
    jsr named_index_gate
    bcs .done
    lda source_parked
    beq parse_with_retry
    jmp parse_from_arena
''')
    replace(source / "arrayparse.asm", '''array_parameter_shape_hook:
!if hosted {
    jsr parse_borrowed_array_subscript
} else {
    jsr select_frame_argument_subscript
}''', '''array_parameter_shape_hook:
    jsr named_index_arguments''')
    replace(stage / "named-string-worker.asm", "    sta declaration_shapes,x",
            "    jsr named_index_declaration")
    replace(stage / "tools/pack_boot.py",
            '        if start == symbols.get("seed_signature_boot"):', '''        if start == symbols.get("seed_editor_arena") and "standalone_named_index" in symbols:
            gate = (Path(__file__).resolve().parent.parent / "named-index-gate.bin").read_bytes()
            offset = symbols["named_index_gate"] - symbols["array_upper_ram"]
            if not gate or offset != len(data) or offset + len(gate) > 256:
                raise ValueError("Invalid indexed-string gate extent")
            data = (data + gate).ljust(256, bytes(1))
            end = target + len(data)
        if start == symbols.get("seed_signature_boot"):
            if "standalone_named_index" in symbols:
                data = (Path(__file__).resolve().parent.parent / "named-index-signature.bin").read_bytes()
                if not data or target + len(data) > symbols["array_initial_upper"]:
                    raise ValueError("Indexed-string cold loader exceeds its launch scratch")''')


def assemble_named_index_page(stage, symbols="app.sym"):
    copyfile(HERE / "indexed-read.asm", stage / "named-index-worker.asm")
    driver = stage / "named-index-overlay.asm"
    driver.write_text(f'!source "{symbols}"\n' + '''
* = named_index_ram
!source "named-index-worker.asm"
save_index_declaration:
    sta declaration_shapes,x
    lda #0
    sta declaration_shapes+2,x
    rts
!if named_index_scalar <> named_scalar_or_index | named_index_arguments <> named_string_index_arguments | named_index_declaration <> save_index_declaration {
    !error "indexed-string entry moved"
}
''')
    acme = [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments"]
    binary = stage / "named-index-overlay.bin"
    run([*acme, "-o", binary, driver.name], cwd=stage, check=True)
    boot = run_path(str(stage / "tools/pack_boot.py"))
    sealed = boot["checked_header"](binary.read_bytes(), 256, 0)
    (stage / "named-index-page.bin").write_bytes(sealed)
    return sealed


def assemble_standalone_index(stage):
    acme = [environ.get("ACME", "acme"), "-f", "plain", "--strict-segments"]
    cold = stage / "named-index-cold.asm"
    cold.write_text('!source "app.sym"\n* = seed_signature_stock\n'
                    '!source "named-index-signature.asm"\n')
    run([*acme, "-o", stage / "named-index-signature.bin", cold.name], cwd=stage, check=True)
    sealed = assemble_named_index_page(stage)
    driver = stage / "named-index-gate.asm"
    driver.write_text('!source "app.sym"\n'
                      f'named_index_sum_low = {sealed[-2]}\n'
                      f'named_index_sum_rolling = {sealed[-1]}\n'
                      + (HERE / "standalone-index-gate.asm").read_text())
    run([*acme, "-o", stage / "named-index-gate.bin", driver.name], cwd=stage, check=True)

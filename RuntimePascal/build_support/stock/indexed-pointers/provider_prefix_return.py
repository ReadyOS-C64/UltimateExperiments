"""Encode a bounded return from the provider's immutable ZX02 snapshot."""

from os import environ
from runpy import run_path
from struct import pack
from subprocess import run

from phase_codec import BitWriter, MAX_RUN, choose_runs


def prefix_patches(image, full, minimum, unpack):
    writer = BitWriter()
    read = 0
    options = []

    def offer(count, partial=None):
        tail = BitWriter()
        tail.data = writer.data.copy()
        tail.mask = writer.mask
        tail.index = writer.index
        if partial is not None:
            tail.run(image, read, partial)
        tail.bit(1)
        tail.length(MAX_RUN)
        prefix = full[:2] + bytes(tail.data)
        if len(prefix) > 256 or len(prefix) > len(full):
            return
        if unpack(prefix, 2) != (image[:count], len(prefix)):
            raise ValueError("Terminated provider stream changes decoded bytes")
        edits = [(offset, byte) for offset, byte in enumerate(prefix) if byte != full[offset]]
        options.append((len(edits), count, len(prefix), edits))

    for run in choose_runs(image):
        end = read + run.length
        if end > 256:
            if not options:
                for count in range(max(minimum, read + 1), 257):
                    offer(count, run._replace(length=count - read))
            break
        writer.run(image, read, run)
        read = end
        if read >= minimum:
            offer(read)
    if not options:
        raise ValueError("Provider snapshot has no one-page cut covering Parse's write extent")
    _, decoded, packed, edits = min(options)
    return decoded, packed, edits


def build_provider_prefix_return(stage, parse_stock, *, minimum_extent=0):
    boot = run_path(str(stage / "tools" / "pack_boot.py"))
    layout = boot["read_symbols"](stage / "app.sym")
    provider = layout["provider_ram"]
    unpack = boot["unpack_stream_block"]
    _, provider_block = unpack(parse_stock, 2)
    if int.from_bytes(parse_stock[provider_block:provider_block + 2], "little") != provider:
        raise ValueError("Indexed Parse no longer stages its second block at the provider")
    overwritten, _ = unpack(parse_stock, provider_block + 2)
    if not overwritten or len(overwritten) > 256:
        raise ValueError("Provider return only supports a nonempty loan within the first page")
    image = boot["provider_snapshot_image"]((stage / "app.raw.prg").read_bytes(), layout)
    full = pack("<H", provider) + boot["pack_block"](image)
    extent = max(len(overwritten), minimum_extent)
    decoded, packed, edits = prefix_patches(image, full, extent, unpack)
    source = stage / "provider-prefix-return.asm"
    patches = "".join(f"    lda #${byte:02x}\n    sta load_stage+${offset:02x}\n" for offset, byte in edits)
    wrapper = f'''
    ldx #>load_stage
    stx dma_c64+1
    lda #>host_provider_reu
    ldy #1
    jsr fetch_snapshot_pages
{patches}    ; Link staging borrowed the finished compiler's CPU window.
    lda #$ff
    sta active_overlay
    jmp unpack_staged_block
'''
    # Each immediate patch takes five bytes after the 20-byte wrapper.
    # Fall back to the original snapshot restore when that code won't fit.
    use_full_snapshot = 20 + 5 * len(edits) > layout["provider_prefix_return_capacity"]
    if use_full_snapshot:
        wrapper = '''
    lda #$ff
    sta active_overlay
    lda #>host_provider_reu
    ldy #>host_provider_bytes
    jmp restore_snapshot_packet
'''
    source.write_text(f'''!source "app.sym"
* = provider_prefix_return_ram{wrapper}
!if * > provider_prefix_return_ram+provider_prefix_return_capacity {{ !error "provider return exceeds its Link fragment" }}
''')
    binary = source.with_suffix(".bin")
    run([environ.get("ACME", "acme"), "-f", "plain", "--strict-segments",
         "-o", binary, source.name], cwd=stage, check=True)
    if use_full_snapshot:
        print(f"ReadyOS provider return restores the full snapshot for its {extent}-byte loan.")
    else:
        print(f"ReadyOS provider return covers {extent} borrowed bytes with a "
              f"{decoded}-byte cut at packed byte {packed} and a {binary.stat().st_size}-byte wrapper.")

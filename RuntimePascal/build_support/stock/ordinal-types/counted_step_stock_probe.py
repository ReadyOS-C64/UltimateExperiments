"""Measure a switchable counted-loop Parse worker without changing host stock."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copytree
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from build_combined import FEATURES, READYOS_FEATURES
from counted_step_probe import HERE, NativeCompiler, native_cases, read_symbols, unit
from schema_probe import ROOT, build_peddle
from counted_step_stock import WORKER_RAM, WORKER_LIMIT, assemble_worker, checked_ordinal_stock, configure_banked_loop


def build_banked_peddle(folder, peddle, *, kernal_fixture=False, aperture=(WORKER_RAM, WORKER_LIMIT),
                        streaming_reu=False):
    # Give the flat fixture C64-style access to the ordinal I/O aperture.
    # With a ROM enabled and CHAREN set, reads see I/O and writes cannot
    # replace the underlying worker. The other Peddle mappings are unchanged.
    adapter = folder / "peddle-shadow"
    adapter.mkdir()
    for name in ("zeropage_peddle.h", "Peddle"):
        (adapter / name).symlink_to((peddle / name).resolve())
    source = peddle / "zeropage_peddle.cpp"
    text = source.read_text()
    if streaming_reu:
        anchor = "        reu_status = static_cast<uint8_t>(0x50 |"
        assert text.count(anchor) == 1
        text = text.replace(anchor, """        // The native archive leaves the REU cursor advancing across lanes.
        if (!(command & 0x20) && !fix_reu && !verify_fault) {
            const uint32_t advanced = reu_addr + len;
            reu_regs[4] = static_cast<uint8_t>(advanced);
            reu_regs[5] = static_cast<uint8_t>(advanced >> 8);
            reu_regs[6] = static_cast<uint8_t>(advanced >> 16);
        }
""" + anchor)
    if kernal_fixture:
        anchor = "    uint8_t memory[65536];\n"
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + """    bool kernal_seeded = false;
    uint8_t kernal_entries[0x49];
""")
        anchor = "peddle::u8 read(peddle::u16 addr) override\n    {\n"
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + """        if (addr >= 0xffb7 && (readPort() & 2)) {
            if (!kernal_seeded) {
                std::memcpy(kernal_entries, memory + 0xffb7, sizeof(kernal_entries));
                kernal_seeded = true;
            }
            return kernal_entries[addr - 0xffb7];
        }
""")
    io = (f"addr >= 0x{aperture[0]:04x} && addr < 0x{aperture[1]:04x} "
          "&& (addr < 0xdf00 || addr > 0xdf0a) "
          "&& (readPort() & 0x04) && (readPort() & 0x03)")
    for boundary, response in (
        ("peddle::u8 read(peddle::u16 addr) override", "return 0;"),
        ("void write(peddle::u16 addr, peddle::u8 val) override", "return;"),
    ):
        anchor = boundary + "\n    {\n"
        assert text.count(anchor) == 1
        text = text.replace(anchor, anchor + f"        if ({io}) {{ {response} }}\n")
    for address in (0xD012, 0xDC04):
        if aperture[0] <= address < aperture[1]:
            # The base fixture synthesizes these reads even when the
            # CPU would be fetching RAM below the VIC or CIA registers.
            address_test = f"if (addr == 0x{address:04x})"
            assert text.count(address_test) == 1
            text = text.replace(address_test, f"if ({io} && addr == 0x{address:04x})")
    (adapter / source.name).write_text(text)
    return build_peddle(folder, adapter)


def assemble_signed_map(folder, source, acme, hosted):
    copytree(source / "src", folder / "src")
    if not hosted:
        seal = read_symbols(source / "app.sym")["indexed_stock_seal"]
        (folder / "indexed-run-seal.asm").write_text(f"indexed_stock_seal = ${seal:04x}\n")
    run(["patch", "--quiet", "-p1", "-i", str(HERE / "counted-step.patch")],
        cwd=folder, check=True)
    configure_banked_loop(folder)
    features = (*FEATURES, *READYOS_FEATURES) if hosted else FEATURES
    run([acme, *(f"-D{feature}=1" for feature in features), "-f", "cbm",
         "--strict-segments", "-l", "app.sym", "-o", "app.raw.prg", "src/main.asm"],
        cwd=folder, check=True)
    return read_symbols(folder / "app.sym")


class BankedCompiler(NativeCompiler):
    def __init__(self, folder, library, acme, *, hosted):
        super().__init__(folder, library, acme, hosted=hosted, stepped=True,
                         configure=configure_banked_loop)
        self.worker = assemble_worker(folder, self.layout, acme)
        self.packet, self.token_count = checked_ordinal_stock(self.worker)

    def seed_machine(self):
        machine = super().seed_machine()
        layout = self.layout
        machine.load(0x0330, bytes.fromhex("a2 3f 86 00 85 01 60 a5 01 a2 00 60"))
        machine.symbols["set_fixture_port"] = 0x0330
        machine.symbols["read_fixture_port"] = 0x0337
        # Models the selected checked stock already present in the phase
        # input buffer. Run the real native decoder and the banked gateway.
        machine.load(layout["load_stage"], self.packet)
        machine.put("dma_c64", pack("<H", layout["load_stage"]))
        machine.call("set_fixture_port", 0x30)
        machine.call("unpack_staged_block", 0)
        assert machine.read(WORKER_RAM, len(self.worker)) == self.worker
        machine.call("set_fixture_port", 0x36)
        return machine

    def compile(self, machine, source):
        result = super().compile(machine, source)
        regs = machine.api["regs"](machine.machine)
        assert regs.p & 4 == 0
        port, _, _ = machine.call("read_fixture_port", 0)
        assert port & 0x3F == 0x36
        return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--acme", default="acme")
    parser.add_argument("--peddle", type=Path, default=ROOT.parent / "ZeroPageLang/third_party/peddle")
    parser.add_argument("--signed-stage", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="rp-step-stock-") as temporary:
        folder = Path(temporary)
        library = build_banked_peddle(folder, args.peddle)
        for hosted, host in ((False, "standalone"), (True, "ReadyOS")):
            baseline = NativeCompiler(folder / (host + "-base"), library, args.acme,
                                      hosted=hosted, stepped=False)
            compiler = BankedCompiler(folder / host, library, args.acme, hosted=hosted)
            native_cases(compiler, baseline)
            # Force table overflow inside the banked constant-expression read.
            machine = compiler.seed_machine()
            source = unit("n := 0; for i := 0 to 2 step "
                          + "+".join("1" for _ in range(185))
                          + " do n := n + 1; Value := n")
            try:
                error, _, candidate = compiler.compile(machine, source)
                assert error == compiler.layout["err_limit"] and candidate is None
            finally:
                machine.close()
            print(f"{host}: low {compiler.layout['for_parser_size']} bytes, "
                  f"worker {len(compiler.worker)} bytes, packed {compiler.token_count} bytes.")
            if args.signed_stage:
                signed = folder / (host + "-signed")
                stage = args.signed_stage / host.lower()
                layout = read_symbols(stage / "app.sym")
                if "ordinal_loop_ram" in layout:
                    worker = (stage / "ordinal-loop-worker.bin").read_bytes()
                    packet, token_count = checked_ordinal_stock(worker, end_markers=2 if hosted else 0)
                    assert packet == (stage / "ordinal-loop-stock.bin").read_bytes()
                else:
                    layout = assemble_signed_map(signed, stage, args.acme, hosted)
                    worker = assemble_worker(signed, layout, args.acme)
                    _, token_count = checked_ordinal_stock(worker)
                print(f"{host} signed layout: low {layout['for_parser_size']} bytes, "
                      f"worker {len(worker)} bytes, packed {token_count} bytes.")


if __name__ == "__main__":
    main()

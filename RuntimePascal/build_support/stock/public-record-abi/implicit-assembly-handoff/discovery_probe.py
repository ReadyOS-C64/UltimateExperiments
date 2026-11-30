"""Observe the native graph collecting and deduplicating signed Assembly targets."""

from argparse import ArgumentParser
from os import environ
from pathlib import Path
from struct import pack
from time import monotonic

from acceptance_vice import enter, release, run
from array_var_probe import install_sources
from assembly_record_calls_probe import ROOT
from probe import frame_companion, probe_disk
from qualified_probe import build_sample
from readyos_vice import disk_action, run_monitor, symbols_for

root = ROOT.replace('implementation\n', 'function Again(p: Ptr): Ptr;\nimplementation\n')
root = root.replace('end.\n', 'function Again(p: Ptr): Ptr;\nbegin Exit(p) end;\nend.\n')
provider = '''unit Plain;
interface function Value: word;
implementation
function Value: word;
begin Exit($1234) end;
end.
'''

def source(unit, code, *, declarations='', uses='', helper=''):
    return (f'assembly unit {unit};\ninterface function Value: word;\nimplementation\n'
            f'{uses}{declarations}{helper}function Value: word;\n{code}'
            '    .return\n.endroutine\nend.\n')

variants = {
    'qualified': (source('Q', '    ; .call RecRoot.Again, nil\nnext: .call RecRoot.Bounce, nil\n'), bytes([4])),
    'used': (source('U', '    .call Again, nil\n', uses='uses RecRoot;\n'), bytes([8])),
    'prepared': (source('P', '    .prepref nil\n    .callprep RecRoot.Again\n'), bytes([8])),
    'expanded': (source('E', '''    .mcall Relay, RecRoot.Again
    .mcall Relay, RecRoot.Bounce
    .prepref nil
    .callprep RecRoot.Again
    .macro Relay 1
        .call \\1, nil
    .endmacro
'''), bytes([8, 4])),
    'local': (source('L', '    .call Bounce\n', uses='uses RecRoot;\n',
                     helper='function Bounce: word;\n    lda #$34\n    ldx #$12\n    .return\n.endroutine\n'), b''),
    'explicit': (source('X', '    .call Again\n', uses='uses RecRoot;\n',
                        declarations='function Again: word; external Plain.Value;\n'), b''),
}

def once(m, addr):
    try:
        m.command(0x12, pack('<HHBBBBB', addr, addr, 1, 1, 4, 1, 0))
    except RuntimeError as error:
        if '(0x11, 0)' not in str(error):
            raise

def wait_pc(m, addr):
    deadline = monotonic() + 25
    while monotonic() < deadline:
        regs = m.command(0x31, b'\0')
        if int.from_bytes(regs[4:6], 'little') == addr:
            return
        m.resume()
    raise AssertionError((hex(addr), m.screen()))

def discover(m, layout, worker):
    enter(m, layout)
    build_sample(m, layout, b'RECROOT.PAS')
    build_sample(m, layout, b'PLAIN.PAS')
    start = layout['asm_build_body_graph']
    end = layout['macro_graph_finalize']
    worker_address = layout['asm_graph_reset_external']
    for name, (_, expected) in variants.items():
        disk_action(m, layout, 0x89, name.upper().encode() + b'.PAS', 'SOURCE LOADED')
        once(m, start)
        once(m, end)
        m.keyboard(b'\x85')
        wait_pc(m, start)
        previous = m.memory(worker_address, len(worker))
        m.write_memory(worker_address, worker)
        m.resume()
        wait_pc(m, end)
        count = m.memory(layout['asm_external_gate_count'])[0]
        actual = m.memory(layout['asm_external_gates'], count) if count else b''
        m.write_memory(worker_address, previous)
        assert actual == expected, (name, list(expected), list(actual))
        m.resume()
        if expected:
            m.wait_state(layout['last_error'], b'\x02')
            m.wait_for('ERROR $02')
        else:
            m.wait_for('PUBLISHED')
            release(m, layout)
            run(m, '1234')
        print(f'{name} discovered {[f"${gate:02x}" for gate in actual]}', flush=True)

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("products", type=Path)
    parser.add_argument("--reu", type=int, default=128, choices=(128, 1024))
    args = parser.parse_args()
    symbols = symbols_for(args.products / "probe.prg")
    worker = (args.products / "discover-signed-gates.bin").read_bytes()

    def watch_graph(monitor, layout):
        discover(monitor, layout, worker)

    watch_graph.__name__ += f"_{environ.get('RP_TEST_STANDARD', 'pal')}_{args.reu}"
    with probe_disk(args.products, True, frame_companion(symbols)) as (folder, disk):
        sources = {name: fixture for name, (fixture, _) in variants.items()}
        install_sources(folder, disk, {"recroot": root, "plain": provider, **sources})
        run_monitor(disk, None, symbols, watch_graph, reu_kib=args.reu)


if __name__ == "__main__":
    main()

# Canonical objects and relocations

A canonical object records one unit's native payload, public entry offsets, required interfaces and fixups. It is the form stored in REU and written to disk. Activation copies it to CPU RAM and applies relocation to the copy. The canonical bytes retain image offsets and import identities, so a later activation can choose a different page without recompiling.

There are three address spaces to keep distinct when inspecting a DLL.

| Address space | Example | Meaning |
| --- | --- | --- |
| Payload offset | `$0034` | Byte within the canonical code/payload image |
| Disk stream offset | `$0110` | Byte in the complete SEQ file |
| Linked CPU address | `$6434` | Runtime address with payload based at `$6400` |

CPU staging and REU storage put metadata before the adjacent code pages. The traditional disk stream places the metadata between those two code pages. Use the right ordering for the buffer you are examining.

## Traditional SEQ layout

Use Ctrl-O to save the selected canonical object. The Commodore file type is SEQ and there is no two-byte PRG load header. File sizes are 514 or 770 bytes including the checksum. Normal one-page payloads use an odd object version beginning with 7. The even partner has a second payload page and can encode `$100` through `$1FF` bytes. Version 6 is an older one-page exception.

```text
512-byte canonical extent              768-byte canonical extent
┌─────────┬──────────┬────────┐        ┌─────────┬──────────┬─────────┬────────┐
│ code 0  │ metadata │ s, r   │        │ code 0  │ metadata │ code 1  │ s, r   │
│ 256 B   │ 256 B    │ 2 B    │        │ 256 B   │ 256 B    │ 256 B   │ 2 B    │
└─────────┴──────────┴────────┘        └─────────┴──────────┴─────────┴────────┘
```

| Complete disk offset | Length | Field |
| --- | ---: | --- |
| `$000` | 256 | First payload page |
| `$100` | 2 | ASCII `RP` |
| `$102` | 1 | Format version |
| `$103` | 1 | Payload length low byte |
| `$104` | 1 | Relocation count |
| `$105` | 1 | Import count |
| `$106` | 8 | Unit name, lowercase ASCII padded with zeroes |
| `$10E` | 1 | Export count |
| `$10F` | 1 | High entry-offset bits by export ordinal in two-page layouts |
| `$110` | 40 | Four export rows. Each has an eight-byte name, signature byte, and entry offset low |
| `$138` | Varies | Imports, relocations, and version-specific metadata |
| `$200` | 256 | Second payload page in the paired even versions |
| `$200` or `$300` | 2 | Canonical rolling checksum |

Payload length includes executable code and any image scratch, initialization or trailer used by the object. The canonical linker finds the executable boundary according to the image version. An exact `$100`-byte extended image has an all-zero second page in a complete SEQ file. Cached or linked placement can represent that omission implicitly.

### Metadata families

Versions 6–16 use inline imports with eight bytes each for unit and symbol names, followed by one signature byte. In versions 6–12 the relocation table begins at `$1C0`. In versions 13–16 it follows the live inline imports.

Versions 17 and later use an import dictionary. At `$138` a byte gives the number of unit names. Each is stored once in eight bytes. Each retained import is then ten bytes containing a zero-based unit index, an eight-byte export name, and a signature byte. The relocation stream follows those import rows. As an example, in the early packed family with no competing trailer, 10 imports using 3 unit names leave `floor((199 - 3 × 8 - 10 × 10) / 2) = 37` two-byte relocation records. The compiler also enforces each version's count limits.

Later versions use additional metadata for typed descriptors and initializers. Compact typed scalar descriptors begin at versions 79 and 80. Later counted tables use a descriptor-data offset expressed as four times its one-based word index and can give an exact array shape or a Record schema instead of a single word. Versions 87 and 88 add typed pointer results to the counted format. Versions 117 and 118 use an extended descriptor for bounded string values. Versions 119 and 120 extend the scheme to fixed array values. Versions 123 and 124 carry the signed private ordinal guard. Treat the version as a capability and layout tag. The F1 emitter selects a family according to the features present in the emitted image and its page count. A scalar DLL built with the signed tool can still be version 7.

## Relocation classes

A record contains a low operand offset byte and a kind byte. Bit 6 of the kind records the high operand-offset bit when the object spans two code pages. The offset is for the operand or data being patched. JSR opcode inspection, where required, uses the preceding byte.

| Kind with page bit removed | What Link binds |
| --- | --- |
| `$00` | This image's scratch storage |
| `$01–$0D` | One-based named import. The linker resolves a gate or built-in entry |
| `$80` / `$84` | Local call / local absolute jump, using an image-relative target |
| `$81` | Absolute address of a near state operand |
| `$82` / `$83` | Far state read / write gateway and its slot-relative operand |
| `$88–$8A` | Native multiply, quotient and remainder helpers |
| `$8B` | Native stack guard |
| `$8C` / `$8D` | Absolute in-image address word / high-byte-only image page |
| `$90` | Private ordinal range guard in versions 123 and 124 |

Some earlier versions additionally have specialized increment records. Each accepted combination of kind, operand size, opcode and object family is checked. Named imports must describe an existing or transactionally loadable unit and matching interface. Image patches must stay inside their validated target and patch spans. Object activation restores canonical bytes before applying these patches, so relocation always starts with the original operands.

For example, place the code on page `$64`. A local address word containing `$0134` becomes `$6534`. An immediate label low-byte expression retains `$34` at any page-aligned placement. Its high-byte expression changes from canonical `$01` to `$65` by the high-byte relocation. A local relative branch whose source and target move together retains its displacement. The assembly frontend computes signed branch range during layout and can widen an explicitly relaxable branch to an inverse branch over an absolute JMP. The JMP then uses a local relocation.

An ordinal guard is a JSR with a zero canonical target followed by inclusive lower and upper bounds as two little-endian words. Link checks all six bytes from the start of the operand, validates the bound order and patches the JSR. The helper consumes the inline bounds, preserves the checked value for a valid call, and reports `$1A` for out-of-range input. This guard supports private ordinal storage and calls while public signatures stay within the signed DLL type matrix. [Calls, frames and type contracts](calling.md)

## A shipped object worked example

Read the existing `D.RPD` from the [module-session disk](../../downloads/runtimepascal-module-session.d81). This is the saved replacement from the demo, whose `Value` returns `$21`. The `,s` in the `c1541` filename selects the SEQ stream.

```sh
c1541 module-session.d81 -read d.rpd,s d.rpd
```

| Item | Observed bytes | Meaning |
| --- | --- | --- |
| Header `$100–$10F` | `52 50 07 21 07 03 64 00 00 00 00 00 00 00 01 00` | `RP`, v7, 33 payload bytes, 7 fixups, 3 imports, unit `d`, 1 export |
| Export `$110–$119` | `76 61 6C 75 65 00 00 00 01 00` | `value`, byte result with zero arguments, entry offset zero |
| Relocations `$1C0–$1CD` | `01 01 05 02 08 00 0D 00 11 03 14 00 19 00` | Calls to imports 1, 2 and 3, interleaved with scratch operands |
| Checksum after byte `$1FF` | `79 98` | Rolling sums of the 512 canonical extent bytes |

The import rows hold `c.value`, `b.value`, and `a.value` in that order. The first instruction is `20 00 00`, a JSR with a canonical zero operand. The record `01 01` replaces bytes `$01–$02` with the gate for the first import. A scratch record `08 00` binds the operand at `$08` to the location of the first scratch byte, at payload offset `$1F`. The executable ends in RTS at `$1E`. After the three calls it adds the literal two that distinguishes this replacement from `D.PAS`.

For a complete SEQ file the checksum is computed over all canonical bytes in disk order, including padding.

```python
from pathlib import Path

data = Path("d.rpd").read_bytes()
assert len(data) in (514, 770) and data[256:258] == b"RP"
s = r = 0
for byte in data[:-2]:
    s = (s + byte) & 0xFF
    r = (r + s) & 0xFF
assert data[-2:] == bytes((s, r))
```

The same values support exact-length disk checks and verified REU restore. The object loader also validates structure and expected interfaces before publication. A checksum alone expresses byte consistency.

## Compact disk and cache representations

Ctrl-P writes a compact SEQ where the selected one-page object has a 1–128 byte payload and an all-zero tail. The bytes are metadata, `$FF` as the compact-stream marker, the code prefix, and the same two checksum bytes. The loader reconstructs the canonical checksum from the implied zero padding. A compact save of the 33-byte `D` object would use 292 bytes, saving 222 bytes.

The REU cache chooses a representation independently of the disk stream. An eligible final code prefix fits a half page. An extended object can use its fixed metadata/code pages plus that half-page prefix from the overflow pool. A full extension owns a whole page there. Bankless ReadyOS has eight halves in four overflow pages. When the stored representation omits padding, staging makes the implied zero bytes available for validation and placement. The slot's stored checksum and layout metadata are checked before relocation.

A saved object carries initializers, so first publication can create its declared static state. Working state, a linked image and live allocation handles belong to the current session. This separation is what lets the demo's source-free Ctrl-L rebuild the dependency graph while preserving the normal rules for a new session.

[Architecture index](README.md) · [Library and runtime state](library.md) · [ReadyOS and diagnosis](readyos.md)

# Architecture and ABI

Runtime Pascal is a native development environment for the C64. Its editor, Pascal compiler, assembler, linker and runner execute on the 6510. The host tools assemble and package that environment. Once it boots, an F1 Build parses the source on the machine, emits native code, validates the finished object and publishes a unit into the current session.

A **DLL** is a Runtime Pascal unit with a named public interface. The directory records what a unit exports. A canonical object in REU holds its relocatable program image. CPU RAM holds a linked copy when the unit is active. These three forms let a published unit keep its identity when its execution pages move or when a compatible Build replaces its code.

```text
       C64 source buffer                       The live session
              │                          ┌────────────────────────┐
              ├─ Pascal ──────┐          │ name, interface, gates │
              │              ▼          └───────────┬────────────┘
              └─ Assembly → canonical object ── publish
                                 │                   │
                   .RPD disk  ←──┤ REU object cache  │ stable JMP
                                 │                   ▼
                                 └─ activate ──→ linked CPU code
                                                     │
                                                     ▼
                                           mutable unit state
```

The terms **published**, **parked**, and **saved** describe different things. A published unit has a directory entry. A parked unit also has that entry, with its current code available from REU for activation. Saving writes the canonical object to disk. Mutable working data follows its own lifetime.

## Read by question

| Question | Chapter |
| --- | --- |
| Who owns C64 RAM while I edit, build or run? | [Phase ownership and memory profiles](phases.md) |
| How much time do Build and repeated DLL calls take? | [Measured performance](timing.md) |
| How does a rebuilt provider keep a caller working? | [Library registry, replacement and runtime state](library.md) |
| What do registers, stack words and reference descriptors mean? | [Calls, frames and type contracts](calling.md) |
| What is actually inside a saved `.RPD`? | [Canonical objects and relocations](objects.md) |
| What survives a trip to the ReadyOS launcher, and how can I debug a handoff? | [ReadyOS and practical diagnosis](readyos.md) |

## The contracts worth carrying into your code

- Public names and their order are part of the live interface. Preserve the existing export prefix when replacing a published unit.
- Cross-unit calls bind through stable gates. A Pascal caller and an Assembly caller use the same public signature and ownership rules.
- A source Build resolves needed interfaces against registered units and built-in providers. Ctrl-L starts from an existing compiled file and can discover missing compiled dependencies.
- Activation reconstructs a linked image from the canonical bytes when needed. Keep persistent data in declared state, a supported reference target, a Buffer, or a live Heap handle.
- A unit executes synchronously. The resident shell changes phases at command boundaries, after the active overlay has returned.
- Treat absolute addresses in the architecture guide as a view of this implementation. Use public declarations, named helpers, and the symbol map from your own build when writing or debugging machine code.

This guide principally describes the signed experiment disk. Smaller development builds use earlier object capabilities and can expose different memory limits. Check the package described in the [project README](../../README.md) before reproducing a measurement.

[Project and downloads](../../README.md) · [Tutorial](../tutorial/README.md) · [Language reference](../reference/README.md)

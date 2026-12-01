# Native application library

Link these ACME sources into an application that runs directly on the 6510.
The application has its own entry point and state. It can run from BASIC or
as an app in the ReadyOS Precog 0.5 launcher.

## Launch and resume

Include `applib/rp_app.inc` before emitting the application:

```asm
!cpu 6510
!source "applib/rp_app.inc"

!if rp_app_hosted = 0 {
    * = $0801
    +rp_app_basic
}

* = $1000
+rp_app_entry my_cold,my_resume,my_suspend

my_cold:
    ; Initialize and run the application.
    rts
my_resume:
    ; Repaint or restart the main event loop using retained app data.
    rts
my_suspend:
    ; Close IO and save any state outside the app snapshot.
    rts
```

`rp_app_hosted` defaults to zero. In a BASIC build, `+rp_app_basic` emits a
`SYS 4096` launcher. Cold entry returns to BASIC on RTS and restores the
original processor-port mapping. `rp_app_suspend` returns carry set in this
mode.

Assemble with `-Drp_app_hosted=1` for a ReadyOS PRG. The launcher enters at
`$1000` on cold start and warm resume. Code and data in `$1000–$C5FF` are
part of the app snapshot. The library sets up the processor port and stack,
then dispatches the appropriate callback. Returning from either callback or
jumping to `rp_app_suspend` calls `my_suspend` and hands the machine to the
ReadyOS shim. The resume callback is a fresh call, so keep continuation state
in app memory or REU. Reinitialize any zero-page, screen, or device state your
app relies on during resume.

The API leaves KERNAL and I/O visible and banks BASIC ROM out for app code and
data. Reserve the resident `$C600–$C9FF` shim in a ReadyOS build.

## REU storage

For a desktop `.RPA` project, add `@REU` to link the library as `AppReu`.
It exports Assembly entry points and scalar Pascal calls for bank claims and
byte transfers. [Desktop project REU calls](../appimage/README.md#build-a-project-from-the-desktop)

Include `applib/rp_reu.asm` once after the application routines. All REU
calls are synchronous and use carry for failure. Call them from the foreground
code path. They clobber A, X and Y, preserve the processor port and the CPU's
IRQ and decimal flags, and use no application zero-page workspace. The DMA
service configures the REU for synchronous transfers with incrementing
addresses and its own interrupt mask clear.

| Entry | Input | Success with carry clear |
| --- | --- | --- |
| `rp_reu_init` | Call on cold start and ReadyOS resume | A = 0 |
| `rp_reu_claim` | A = logical slot | A = the slot's physical bank |
| `rp_reu_bank` | A = claimed slot | A = its physical bank |
| `rp_reu_release` | A = claimed slot | A = 0 |
| `rp_reu_stash` | A = claimed slot, transfer descriptor set | A = 0, CPU RAM copied to REU |
| `rp_reu_fetch` | A = claimed slot, transfer descriptor set | A = 0, REU copied to CPU RAM |
| `rp_reu_tail_stash` | ReadyOS snapshot-tail descriptor | A = 0, CPU RAM copied to the app's tail |
| `rp_reu_tail_fetch` | ReadyOS snapshot-tail descriptor | A = 0, app tail copied to CPU RAM |

Set the little-endian words `rp_reu_addr` (CPU address), `rp_reu_offset`
(REU address within the slot) and `rp_reu_length` (byte count) before a
transfer. Use an address in `$0200–$C5FF` on ReadyOS or
`$0200–$CFFF` on standalone, and choose a span the app owns. A transfer stays
within its bank and has a nonzero length. The ReadyOS tail calls take an
offset relative to `$B600`, so they can access `$0000–$49FF` of tail data.
The app can use this tail even when every whole bank is allocated.

Standalone ownership is local to the program. The library probes physical
banks with restored scratch bytes and assigns each free bank to one logical
slot. ReadyOS uses the live token, bank types, and app-owned resource records
in the Precog schema. The launcher can reclaim those records on app eviction.
Calling Claim again for the same slot returns its existing bank. Set
`rp_reu_tag` to four ASCII bytes before a ReadyOS claim to label the resource.
The default logical slot count is 16. Set `rp_reu_slots` at assembly time to
choose a count from 1 to 32.

| Failure with carry set | A |
| --- | ---: |
| Standalone could not detect an REU | `rp_reu_no_device` = 1 |
| Invalid ReadyOS context, stale lease, or service not initialized | `rp_reu_bad_context` = 2 |
| Logical slot out of range | `rp_reu_bad_slot` = 3 |
| No free bank or ReadyOS resource record | `rp_reu_full` = 4 |
| The logical slot has no current lease | `rp_reu_not_claimed` = 5 |
| Transfer length or range is invalid | `rp_reu_bad_span` = 6 |

## Try it

```sh
mkdir -p build/applib
acme -f cbm -o build/applib/appstand.prg examples/apps/reu-demo.asm
acme -Drp_app_hosted=1 -f cbm -o build/applib/appdemo.prg examples/apps/reu-demo.asm
python3 tests/applib_vice.py
```

Load `appstand.prg` in BASIC and type `RUN` with a 128 KiB REU.
For ReadyOS, add `appdemo.prg` as `APPDEMO` in the Precog launcher catalog.
Press Ctrl-B to suspend, then choose the app again to exercise resume. With a
256 KiB REU the demo stores data in an owned bank and releases it after
resume. With a 128 KiB REU it uses the snapshot tail and reports whole-bank
exhaustion.

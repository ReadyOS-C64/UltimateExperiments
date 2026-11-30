# Editor, Build and Run gallery

The captures come from the packaged C64 application running in VICE. The [live session guide](guide.md) shows the same sequence. The [demo disk](../releases/module-session.d81) contains the five saved DLLs for the cold-load example.

## Edit the provider

In `D.PAS`, change the last addition to `+ 2`. The reverse-video marker shows the caret. The hexadecimal status is the byte offset of that position.

![Standalone editor showing the new + 2 literal in D](../screenshots/01-edit-d.png)

## Publish from the editor

F1 builds the current source buffer and returns to Edit. `BUILT` reports that the replacement is published. F3 runs this provider for `$21`. The existing `CHECKD` caller can now call the new provider.

![Runtime Pascal editor reporting BUILT](../screenshots/02-built-d.png)

## Read a rejected edit

Replacing the literal with a right parenthesis gives `ERROR $02`. The caret moves to the parser diagnostic. The previous registered provider can still run.

![Source error $02 and the relocated caret in D](../screenshots/03-rejected-d.png)

## Release linked pages and run again

The shell shows `RESULT $42` for the existing caller. F6 releases execution pages, then F3 restores the graph from REU and produces the same value.

![CHECKD returns $42 after linked RAM was released](../screenshots/04-live-and-restored.png)

## Load the compiled graph on a new boot

Ctrl-L loads `CHECKD.RPD`. The runtime finds its missing dependencies on disk. `DLL LOADED` reports a successful load. F3 returns `$42`.

![Cold DLL load of CHECKD.RPD and result $42](../screenshots/05-cold-library.png)

## ReadyOS uses the same editor and language

On ReadyOS, the signed `ORDLOCAL.PAS` sample uses private ordinal arguments and results, `Ord`, and a stepped `for` loop. The visible result is `$0101`.

![ReadyOS Runtime Pascal showing the ordinal sample result $0101](../screenshots/06-readyos-run.png)

# Pasture Hop

Jump fences with **Space** or joystick fire in **port 2**. The same button starts the game and retries after a bump. The score counts terrain columns traveled and wraps after 255.

![The cow clearing a fence in VICE, beneath the Everything64 Discord greeting and credits](screenshots/pasture-hop.png)

## Play

Open the [standalone game PRG](../downloads/pasture.prg) in VICE, or mount the [workshop D64](../downloads/cow64.d64) on drive 8 and type the following.

```basic
LOAD"PASTURE",8,1
RUN
```

## Compile it yourself

From the D64, load `COW64` and run it. Enter `PASTURE.MOO` at the source prompt and give the output a new name such as `MY PASTURE`. Press **Y** after the compiler saves the PRG to drive 8. The COW source uses the shared C64 commands to install sprites, draw the scenery, poll controls, and drive the VIC-II. [Pasture Hop source](examples/pasture.moo) · [C64 runtime guide](runtime.md)

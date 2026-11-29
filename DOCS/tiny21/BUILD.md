# Build C64 LLM v0.7 from source

The [v0.7 ZIP](DOWNLOAD.md) is ready to run. The commands here are for
development and packaging. From the Tiny21 project directory, use Python 3,
a C++20 compiler, ca65, and ld65.

## Build the two-model package

The console requires **64 MHz C64 Ultimate turbo**, **a 16 MB REU**, and
**Command Interface enabled** for Ultimate DOS. Use the C64U Turbo Registers
setting so that the console can select and verify full speed.

```sh
make reference all build/group8/core.bin
python3 -m tools.model reference/TINY.BIN build/group8-model.reu --layout group8
python3 -m probe.package_models --out build/Tiny21-v0.7-C64PROGINFO.zip \
  --tiny build/group8-model.reu --programmer models/C64PROGINFO.BIN
```

Unzip the package. Copy `PROBE.PRG`, `MODEL.BIN`, and `C64PROGINFO.BIN` to
`/USB1/TINY64-MODELS` on the Ultimate and run `PROBE.PRG` from its menu.
Press **F1** for Tiny 2.1 or **F3** for C64PROGINFO. Pass `--remote`
to choose a different USB path at build time. See the [setup guide](DOWNLOAD.md)
for the packaged defaults.

Tiny 2.1 resides at REU `$000000` and C64PROGINFO at `$100000`. The second
image carries its name in the T64M header. The console checks the active
model's image CRC and loads a matching file with Ultimate DOS if needed.
Each successful switch resets the shared KV cache's logical position.
The active model and its context size are determined when it is admitted.
See the [native probe build notes](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/Tiny21/probe/README.md) for Peddle and hardware verification.

Try `show assembler code to set border to red` or
`show basic code to clear the screen and print ready` in C64PROGINFO.
The assembler answer is displayed as two separate lines, `LDA #$02`
followed by `STA $D020`.

For a longer example, ask
`show assembler code to start only sprite 0 at x 64 y 80 using data at 3072 on the default screen`.
The reply fills ten lines. This example assumes the normal VIC bank and
screen addresses. A pattern must already be at decimal address 3072.
[More checked prompts](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/Tiny21/training/native_checks.txt).

## Build the v0.8 three-model console

Use the prebuilt `models/E2JROMAJI.BIN` included on the v0.8 branch. Build the
group-eight core and create a package with all three model files.
The [Japanese training pipeline](https://github.com/ReadyOS-C64/UltimateExperiments/blob/main/Tiny21/training/JAPANESE.md) documents how to
reproduce the model.

```sh
make reference all build/group8/core.bin
python3 -m tools.model reference/TINY.BIN build/group8-model.reu --layout group8
python3 -m probe.package_models --out build/Tiny21-v0.8-English-Japanese.zip \
  --tiny build/group8-model.reu --programmer models/C64PROGINFO.BIN \
  --japanese models/E2JROMAJI.BIN
```

Unzip the package and copy `C64LLM.PRG`, `MODEL.BIN`, `C64PROGINFO.BIN`, and
`E2JROMAJI.BIN` into `/USB1/TINY64-MODELS`. Run `C64LLM.PRG` from the
Ultimate menu. Press **F5**, wait for **Model ready.**, then type a short English
sentence and press **RETURN**.

The Japanese model lives at REU `$200000`. The existing model slots remain
at `$000000` and `$100000`, and the active model uses the shared attention
cache. You can also pass `--third-model models/E2JROMAJI.BIN` to the
interactive probe builder to get labels and an identity manifest for testing.

## Build the v0.8 REU edition

Use the [REU edition source tag](https://github.com/ReadyOS-C64/UltimateExperiments/tree/v0.8-reu/Tiny21)
with the same group-eight core and model files described above.

```sh
python3 -m probe.build --reu-only --out build/reu-edition --core-dir build/group8 \
  --model-image build/group8-model.reu --second-model models/C64PROGINFO.BIN \
  --third-model models/E2JROMAJI.BIN
python3 -m probe.package_reu --bundle build/reu-edition \
  --out build/C64LLM-v0.8-REU.zip
```

[Run in VICE and switch models](REU.md)

## Build the v0.8 BASIC Edition

From the Tiny21 directory, use Python 3 and VICE's `petcat` utility. The builder tokenizes the BASIC V2 listing and expands the tracked C64PROGINFO model into the 4 MiB REU image.

```sh
python3 -m basic.build --out build/basic --zip build/Tiny21-v0.8-BASIC.zip
```

[BASIC Edition setup and design](BASIC.md)

## Development models with up to 255 positions

The v0.7 group-eight core accepts T64M layout 4. Use a TNY2 checkpoint with
the same 97 character tokens, width 96, four layers, four heads and 256-wide
feed-forward layers. Include one learned position row per supported token
position, between the token embedding and the first layer. Each source row
has a float32 scale followed by 96 signed weight bytes. The converter derives
the context length from the checkpoint size and accepts 128–255 positions.
The original Tiny 2.1 checkpoint has 128 learned absolute positions.

```sh
python3 -m tools.model path/to/checkpoint.bin build/extended.reu --layout group8-context
python3 -m tools.run_peddle --verify --core-dir build/group8 --layout group8-context \
  path/to/checkpoint.bin 'your prompt'
```

Pass `--model-image build/extended.reu` to the native probe builder to produce a
matching PRG with the model's CRC. A single-model development PRG reads its image at REU offset zero. The context is a shared budget for the prompt, delimiter and
generated tokens. The editor reserves 56 positions for the delimiter and
response, allowing up to 199 prompt characters with a 255-position model.

Layout 4 keeps the original directory and first 128 position rows in place.
Header byte 52 stores the position count, and the extra rows follow the gains
in the same tiled format. The loader validates the count, image length and
directory. A longer model uses REU `$080000–$0BFFFF` with a 64 KiB stride per
layer. Scores for all heads fit in CPU RAM under KERNAL at `$E000–$FFDF`.

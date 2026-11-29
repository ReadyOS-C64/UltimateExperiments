# C64 LLM v0.8 BASIC Edition

The BASIC Edition runs **C64PROGINFO**, the C64 hardware and programming model, in Commodore BASIC V2. The ZIP contains the tokenized `PROGINFO-BASIC.PRG`, the 4 MiB `PROGINFO-BASIC.REU` image, and the readable `PROGINFO.BAS` listing. The model covers the 6510, VIC-II, SID, CIA chips, KERNAL calls, BASIC V2, and assembly.

**You need a compatible REU with at least 4 MiB.** Load the supplied image at REU address zero before asking a question. The program checks for the image each time it starts. It uses the same preloaded image on hardware and in VICE.

## C64 Ultimate

1. Unzip the package and copy `PROGINFO-BASIC.REU` and `PROGINFO-BASIC.PRG` to a USB drive. Any folder the Ultimate file browser can open is fine.
2. In **C64 and Cartridge Settings**, enable **RAM Expansion Unit** and choose **16 MB**. In **U64 Specific Settings**, set **Turbo Control** to **C64U Turbo Registers**. The **64 MHz** turbo setting makes this edition practical to try on hardware.
3. In the Ultimate file browser, highlight **PROGINFO-BASIC.REU**, press **RETURN**, and select **Load into REU**. This replaces the beginning of the REU. Save any REU contents you want to keep first.
4. Highlight **PROGINFO-BASIC.PRG** and choose **Load**. When you return to the BASIC prompt, enter `POKE53297,143` to select **64 MHz**, then enter `RUN`.
5. Wait for **Model ready.** Type `cpu?` and press **RETURN**. The reply is `A MOS 6510.` Short answers can take many minutes in BASIC.

If the console asks for the image, load **PROGINFO-BASIC.REU** in the Ultimate browser and press **RETURN** in the console to check again.

## VICE or other C64 hardware

1. In VICE's RAM Expansion Module settings, enable the REU, set its size to **4096 KiB**, and choose `PROGINFO-BASIC.REU` as the image. Leave image write-back disabled.
2. Autostart `PROGINFO-BASIC.PRG` with **Warp mode** enabled.
3. At **Model ready.**, type `cpu?` and press **RETURN**.

```sh
x64sc -reu -reusize 4096 -reuimage PROGINFO-BASIC.REU +reuimagerw \
  -autostartprgmode 1 -warp -autostart PROGINFO-BASIC.PRG
```

On other C64 hardware, use your REU loader to restore the supplied raw image at `$000000`, then load and run the PRG. [VICE REU reference](https://vice-emu.sourceforge.io/vice_7.html)

## Enter questions

Use **DEL** to edit and **RETURN** to submit. Each dot marks one processed question character. The reply then appears one character at a time. **RUN/STOP** returns to BASIC. Type `RUN` to start the console again.

Input is normalized to lowercase ASCII for the model. The C64 editor uses mixed-case PETSCII for display, including `#$`, parentheses, comparison signs, and the native up arrow for BASIC exponentiation. Generated ASCII symbols the stock character set cannot display are shown as `?`.

| Prompt | Subject |
| --- | --- |
| `cpu?` | Which CPU the C64 uses |
| `what is the resolution of c64 hires bitmap` | High-resolution bitmap dimensions |
| `where is the sid volume register` | SID master volume |
| `show assembler code to set border to red` | Register writes for the border color |

[More C64PROGINFO prompts and the programming demo](https://readyos-c64.github.io/UltimateExperiments/tiny21/#try-c64proginfo)

## How it works

C64PROGINFO has 375,744 parameters and a 224-character context window. It was trained on 3,507 C64 facts and code examples expanded into alternate phrasings. The BASIC port uses the same released quantized weights as the assembly editions. The image builder applies each row's scale to its signed weights and writes the result in the C64 ROM's five-byte floating-point format.

BASIC uses `POKE` to DMA one weight row at a time from the REU into a BASIC array. It evaluates dot products, RMS normalization, causal attention with the ROM's `EXP`, ReLU, and greedy character selection in interpreted BASIC. Each layer's cache retains the key and value vectors for every earlier character in the current question and answer. The engine reads those vectors back as it generates each new character.

| REU address | Contents |
| --- | --- |
| `$000000` | Original packed C64PROGINFO image |
| `$080000` | BASIC edition format marker |
| `$081000–$0BFFFF` | Expanded token, position, and normalization rows |
| `$100000–$2FFFFF` | Expanded weights, one 512 KiB bank per layer |
| `$300000–$3FFFFF` | Key and value caches, one 256 KiB bank per layer |

The screen clock counts C64 jiffies at 60 per second. VICE in warp runs those emulated jiffies faster than real time.

## Measured performance

The benchmark starts at **RETURN** and ends when inference completes, including the final step that ends the reply. Loading the REU image is outside the measurement. The test uses `cpu?` and checks for the full reply `A MOS 6510.`

| Machine | Host wall time | BASIC screen clock |
| --- | ---: | ---: |
| C64 Ultimate, 64 MHz turbo, 16 MB REU | 17m 08s | 17m 07s |
| VICE 3.10 `x64sc`, warp, 4 MiB REU, Apple M3 Max | 1h 13m 28s | 19h 05m 47s |

Both machines ran the same PRG and REU image and returned the same answer. The Ultimate finished **4.3× faster**. It displayed the first character after 5m 11s. It rejected a cleared 16 MB REU and recognized the 4 MiB image after it was loaded separately at address zero. VICE ran in PAL mode with sound and drive 8 disabled. Its BASIC screen clock is emulated time.

![The BASIC Edition on the Ultimate displays cpu?, A MOS 6510., and the elapsed time](https://readyos-c64.github.io/UltimateExperiments/tiny21/screenshots/basic-ultimate-answer.png)

![VICE warp displays the same prompt and answer with its emulated elapsed time](https://readyos-c64.github.io/UltimateExperiments/tiny21/screenshots/basic-vice-answer.png)

## Credits and license

The project is distributed under the MIT license. C64 LLM originated as a port of [WollyMonjac’s Tiny 2.1 for Pentium/486 DOS](https://github.com/WollyMonjac/Tiny-2.1). C64PROGINFO training tools adapt parts of [jaydarkseed757’s c64-dungeon](https://github.com/jaydarkseed757/c64-dungeon). The ZIP includes both upstream notices.

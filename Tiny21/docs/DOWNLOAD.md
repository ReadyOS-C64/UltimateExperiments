# Download C64 LLM v0.8

## Choose your edition

The Ultimate and REU packages include Tiny 2.1, C64PROGINFO, and English-to-Japanese translation. The BASIC package includes C64PROGINFO.

| Edition | What you need | Who loads the model | Download and setup |
| --- | --- | --- | --- |
| **Ultimate Edition** | C64 Ultimate with 64 MHz turbo, a 16 MB REU, and USB | The PRG automatically loads the selected BIN from USB through Ultimate DOS or reuses its verified copy in REU. | [Ultimate ZIP](../releases/Tiny21-v0.8-English-Japanese.zip) · [Ultimate setup](#ultimate-edition-setup) |
| **REU Edition** | VICE or a C64 with a compatible REU of at least 1 MiB and a way to restore REU images | You attach or restore one supplied `.REU` image at address zero. F1, F3, and F5 show the filename to load before you press **RETURN** to verify it. | [REU ZIP](https://github.com/ReadyOS-C64/UltimateExperiments/releases/download/v0.8-reu/C64LLM-v0.8-REU.zip) · [VICE and hardware setup](REU.md) |
| **BASIC Edition** | VICE or a C64 with a compatible REU of at least 4 MiB. Use 64 MHz turbo on the Ultimate. | You attach or restore the ready-to-run C64PROGINFO image at address zero. | [BASIC ZIP](../releases/Tiny21-v0.8-BASIC.zip) · [VICE and hardware setup](../basic/README.md) |

## Ultimate Edition setup

All three models were verified on a C64 Ultimate at 64 MHz with a 16 MB REU and firmware 3.14.

**Required hardware — a C64 Ultimate with 64 MHz turbo support, a 16 MB REU, and a USB drive.** Enable the RAM Expansion Unit and Command Interface before starting.

### Install and run

1. Unzip the archive. On the drive shown as **USB1** in the Ultimate menu, create **TINY64-MODELS** at the root. Copy **C64LLM.PRG**, **MODEL.BIN**, **C64PROGINFO.BIN**, and **E2JROMAJI.BIN** into that folder. The packaged PRG looks for the model files at `/USB1/TINY64-MODELS` when it needs to load them.
2. Open the Ultimate menu and press **F2** to check the settings.

   | Ultimate menu | Setting | Value |
   | --- | --- | --- |
   | C64 and Cartridge Settings | RAM Expansion Unit | **Enabled** |
   | C64 and Cartridge Settings | REU Size | **16 MB** |
   | C64 and Cartridge Settings | Command Interface | **Enabled** |
   | U64 Specific Settings | Turbo Control | **C64U Turbo Registers** (called **U64 Turbo Registers** on some firmware) |

3. In the Ultimate file browser, select **C64LLM.PRG** and choose **Run**. The program selects and verifies **64 MHz** at startup. It starts with Tiny 2.1 and loads `MODEL.BIN` through Ultimate DOS if needed.
4. Type `what is 7 times 8` and press **RETURN**. The expected answer is `7 times 8 is 56.`

All three model files are ready to use. The console checks each model's REU slot before loading from USB and reuses a verified resident copy. Keep the USB drive connected for a model's first use and after powering off.

### Switch models and ask questions

| Key | Model | Example question |
| --- | --- | --- |
| **F1** | **Tiny 2.1** for general short questions | `what is 7 times 8` |
| **F3** | **C64PROGINFO** for C64 hardware, BASIC V2, and 6502 assembly | `show assembler code to set border to red` |
| **F5** | **English to Japanese** in spaced romaji | `i ate an apple` |

1. Wait until the console is ready. To interrupt a running answer, hold **RUN/STOP** until **Cancelled. Ready.** appears.
2. Press **F1**, **F3**, or **F5**. If you selected a different model, wait for **Model ready.** and check its name on the **Model:** line. A successful switch clears the previous question and answer.
3. Enter your next question. **RETURN** submits it and **DEL** edits it. An answered question stays visible until you start typing again.

C64PROGINFO returns multiline BASIC and assembly examples. [Watch the programmers’ demo](../README.md#video) · [Try 17 example prompts](../README.md#try-c64proginfo)

### Translate English to Japanese

Press **F5**, wait for **Model ready.**, and check the model name. Type the English sentence directly, then press **RETURN**. Try `this is a book` for `kore wa hon desu` or `i ate apples` for `watashi wa ringo o tabemashita`. [Fifteen examples and the Japanese demo](../README.md#try-english-to-japanese)

### If a model fails to load

Check the folder, filenames, and settings above. If the first model fails, return to the Ultimate browser and run the PRG after correcting the setup. If a switch reports **Load failed. Current model kept.**, correct the setup and press the model key again.

| Packaged model | SHA-256 |
| --- | --- |
| `MODEL.BIN` | `ba89630a6bb1fd2d385e6daeae6bbc27a919996703e12e4beb4ab06136f61a1b` |
| `C64PROGINFO.BIN` | `439c2203b8f8084808c08de4f06249026feb91e262246054482d3f56d3ee0b2e` |
| `E2JROMAJI.BIN` | `ab903f354012fd71fa86676ca76b917bb641144c529aa6a57ad1cb8417e37bea` |

## Earlier package

[v0.7 ZIP with Tiny 2.1 and C64PROGINFO](../releases/Tiny21-v0.7-C64PROGINFO.zip) · [v0.7 GitHub release](https://github.com/ReadyOS-C64/UltimateExperiments/releases/tag/v0.7)

[Project overview and screenshots](../README.md) · [Technical details](TECHNICAL.md) · [Original Tiny 2.1 for Pentium/486 DOS](https://github.com/WollyMonjac/Tiny-2.1)

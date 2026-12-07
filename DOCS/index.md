# Ultimate Experiments

[Source repository on GitHub](https://github.com/ReadyOS-C64/UltimateExperiments)

Outside ReadyOS—and sometimes before ReadyOS—we do random experiments for the Commodore 64 Ultimate. Some may become supported projects; some are one-offs and throwaways. Pick an experiment below for its guides, examples and downloads.

## SuperEditor

A standalone 6510-assembly editor for PETSCII Markdown-lite, with 40, 60 and
80-column source views plus editable GEOS-font hires and a formatted preview.
It includes color syntax for C64 BASIC and assembler, folding, wrapping and
panning, menus, session appearance settings, selection, clipboard, Undo/Redo,
search, navigation, and native D81 file dialogs. It remains a development
preview while performance and wider standalone qualification continue.

![SuperEditor editing a diverse PETSCII document in 40 columns](supereditor/screenshots/editor-40.png)

[Explore SuperEditor](supereditor/index.md) · [Download the preview ZIP](downloads/SuperEditor-preview.zip) · [Complete user guide](supereditor/USER_GUIDE.md) · [Screenshot gallery](supereditor/SCREENSHOTS.md)

## ReadyFS

ReadyFS aims to provide a full set of command-line tools and a coherent way to work with Ultimate DOS drives, mounted disk images or real C64 drives, SOFTIEC, and SD2IEC. That includes mounting disk images and accessing disk images on the Ultimate **without mounting them**, as if they were folders. A **unified path syntax** spans all these drive types, and disk operations such as **copy and move work between drive types**, so files can move from one kind of storage to another.

![ReadyFS command-line editor on a physical C64](readyfs/guide-assets/06-long-line.png)

[Explore ReadyFS](readyfs/index.md) · [Illustrated guide](readyfs/READYFS_USER_GUIDE.md) · [Screenshot walkthrough](readyfs/tours/editor.md)

## DOS64 Ultimate

An 8088 PC/XT emulator written in 6502/6510 assembly for a C64 Ultimate at 64 MHz, with 640 KiB of guest RAM backed by REU. It boots genuine DOS 3.3 and demonstrates 40/80-column text, GW-BASIC and original Turbo Pascal. **Development preview:** 2 MiB native installation passes; 20 MiB native creation and final disk-management qualification remain open.

![DOS prompt, directory, Turbo Pascal source and colour picture on the physical Ultimate](dos64/screenshots/overview.png)

[Explore DOS64](dos64/index.md) · [Install the prebuilt preview](dos64/INSTALL.md) · [Build and tests](dos64/BUILD.md) · [Examples](dos64/examples/index.md)

## ReuSQL64

ReuSQL64 explores a SQL-like database engine that keeps its data in a 512 KB–16 MB REU. Create tables, query and join rows, group and aggregate results, and use explicit indexes through a C64 shell or a reusable engine API.

This is the real three-source sales benchmark: three explicit indexes, numeric and Boolean filters, a CHAR pattern, and five aggregate forms.

```sql
SELECT C.REGION,
       P.CATEGORY_ID,
       COUNT(*),
       SUM(O.ORDER_TOTAL),
       AVG(O.ITEM_COUNT),
       MIN(O.ORDER_TOTAL),
       MAX(O.ORDER_TOTAL)
FROM SALES_ORDERS AS O USING INDEX ORDER_BUYER_PROD
JOIN CUSTOMERS AS C USING INDEX CUSTOMER_ID_REGION
  ON C.CUSTOMER_ID = O.CUSTOMER_ID
JOIN PRODUCTS AS P USING INDEX PRODUCT_ID_CATEGORY
  ON P.PRODUCT_ID = O.PRODUCT_ID
WHERE O.ORDER_TOTAL >= 1000
  AND O.ITEM_COUNT >= 2
  AND O.DETAILS LIKE 'A%'
  AND C.ACTIVE = TRUE
  AND P.ACTIVE = TRUE
GROUP BY C.REGION, P.CATEGORY_ID;
```

> **Performance: some advanced queries are very slow right now.**
>
> Repeated relationship scans can be expensive. [Staging the work into indexed TEMP tables](reusql/performance.md) made this benchmark's full pipeline about 5.4× faster; the project guides explain the tradeoffs.


[Explore ReuSQL64](reusql/index.md) · [SQL language](reusql/sql-language.md) · [Interactive shell](reusql/shell.md)

## C77 Cyberpunk 77

A reconstructed dual-bank character ROM and Cyberpunk palette, explored across ReadyOS applications. Clean and CRT galleries show the same screens with different display treatments.

![ReadyOS launcher with the C77 character ROM and palette](c77/screenshots/c77-cyberpunk-77-charrom/01_launcher.png)

[Explore C77 Cyberpunk 77](c77/index.md) · [Clean gallery](c77/screenshots/c77-cyberpunk-77-charrom/README.md) · [CRT gallery](c77/screenshots/c77-cyberpunk-77-crt/README.md)

## Runtime Pascal

Edit and compile Pascal and 6510 assembly directly on the C64. Publish relocatable DLLs, replace a provider while its caller stays registered, or load a saved dependency graph with Ctrl-L. The same disk supports standalone and ReadyOS.

![Runtime Pascal loads a compiled caller on a fresh boot and displays RESULT $42](runtimepascal/screenshots/05-cold-library.png)

[Explore Runtime Pascal](runtimepascal/index.md) · [Download the demo D81](downloads/runtimepascal-module-session.d81) · [Tutorial book](runtimepascal/tutorial/README.md) · [Language and editor reference](runtimepascal/reference/README.md)

## C64 LLM

The Ultimate and REU editions run Tiny 2.1, C64PROGINFO, and English-to-Japanese translation in native 6502/6510 assembly. The BASIC Edition runs the C64PROGINFO model in interpreted Commodore BASIC V2.

- **Ultimate Edition** for a 64 MHz C64 Ultimate with a 16 MB REU. The PRG automatically loads the selected model from USB through Ultimate DOS. [Ultimate ZIP and setup](tiny21/DOWNLOAD.md#ultimate-edition-setup)
- **REU Edition** for VICE or a C64 with a compatible REU of at least 1 MiB. You attach or restore the supplied model image into REU yourself. [REU ZIP and setup](tiny21/REU.md)
- **BASIC Edition** for a C64 Ultimate, VICE, or a C64 with at least 4 MiB of compatible REU memory. Load the C64PROGINFO image before running the BASIC console. [BASIC ZIP](downloads/Tiny21-v0.8-BASIC.zip) · [Setup](tiny21/BASIC.md)

![The v0.7 console displays a two-line BASIC program from C64PROGINFO](tiny21/screenshots/c64proginfo-basic.png)

[Explore C64 LLM](tiny21/index.md) · [Video](tiny21/index.md#video) · [C64PROGINFO examples](tiny21/index.md#try-c64proginfo) · [Technical details](tiny21/TECHNICAL.md) · [Download and setup](tiny21/DOWNLOAD.md)

## COW64

Compile the twelve original COW instructions to native 6510 code on the C64. The workshop disk includes small keyboard, joystick, and VIC-II examples plus Pasture Hop, a one-button jumper with a hardware-scrolled PETSCII pasture.

![Pasture Hop running in VICE](cow64/screenshots/pasture-hop.png)

[Explore COW64](cow64/index.md) · [Workshop ZIP](downloads/cow64-workshop.zip) · [Compiler reference](cow64/compiler.md) · [C64 I/O guide](cow64/runtime.md) · [Pasture Hop](cow64/pasture-hop.md)

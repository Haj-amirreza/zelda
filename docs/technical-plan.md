# Original N64 Persian translation: technical findings

Inspected on 2026-10-26. This document describes research and remaining work; it does **not** establish that a Persian ROM, RTL engine, or full translation has been completed. The initial research below preceded the user's ROM upload. The final execution update records the subsequently supplied, verified ROMs and successful original-game baseline build; it supersedes the earlier availability statements.

## Public sources inspected

| Project | Inspected revision | Useful capabilities | Limits |
| --- | --- | --- | --- |
| [zeldaret/oot](https://github.com/zeldaret/oot) | `14759abf9abb4295de142cdc1452998630ea70fb` | N64 decompilation, original message/font implementation, per-version metadata, extraction and compression tools | Requires the user's original game assets. Its default build is GameCube MQ debug, not the requested retail N64 version. Do not assume the entire repository has an open-source license; individual files may have explicit licenses. |
| [Vrilya/Hylian-Grimoire](https://github.com/Vrilya/Hylian-Grimoire) | `6a65033cd8153e13fec61fb1f07ea67b43739fc3` | MIT-licensed message codecs, version profiles, ROM glyph/width editing, texture tools, compressed/decompressed ROM round-tripping | Windows application; even its core project targets `net8.0-windows10.0.19041.0`. Source inspection found no Persian shaping or RTL engine. Existing glyph editing does not expand the original N64 character repertoire. |

The source checkouts used for this inspection were temporary research copies. They are not game assets or part of this repository's build inputs. No game ROM was downloaded.

## Hylian Grimoire: concrete reusable parts

Links below are pinned to the inspected revision:

- [MIT license](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/LICENSE): retain its notice if copying or adapting substantial code.
- [RomFontService.cs](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/src/HylianGrimoire.Core/Rom/RomFontService.cs): locates glyph data by DMA entry or the `Font_LoadChar` MIPS instruction pattern; locates widths by a float-table prefix; reads/writes one existing glyph or width in place.
- [RomFontResources.cs](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/src/HylianGrimoire.Core/Rom/RomFontResources.cs): stock OoT repertoire begins at byte `0x20`, has **139 image slots**, **144 width entries**, and **128 bytes per glyph**.
- [RomVersionDatabase.OcarinaOfTime.cs](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/src/HylianGrimoire.Core/Rom/RomVersionDatabase.OcarinaOfTime.cs): explicit NTSC 1.0, 1.1, 1.2 and PAL 1.0/1.1 profiles. This is preferable to mixing addresses from unrelated builds.
- [RomMessageService.PatchPlan.cs](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/src/HylianGrimoire.Core/Rom/RomMessageService.PatchPlan.cs): preserves section boundaries, permits message-bank growth only into the gap before the next DMA file, and updates the DMA virtual end. It throws if the payload exceeds that capacity. This is **bounded in-place growth**, not general message/font relocation.
- [RomMessageService.Save.cs](https://github.com/Vrilya/Hylian-Grimoire/blob/6a65033cd8153e13fec61fb1f07ea67b43739fc3/src/HylianGrimoire.Core/Rom/RomMessageService.Save.cs), `RomCompressionService.cs`, `N64Checksum.cs`: useful reference for save/recompression/checksum behavior. A successful save still requires actual emulator validation.

This project can help export/import and inspect a future Persian build on Windows. Its `.o2r` output is for PC ports and does not satisfy the requested original N64 ROM format. No existing font expansion or RTL implementation was identified in the inspected core source.

## Original engine constraints

The [font interface](https://github.com/zeldaret/oot/blob/14759abf9abb4295de142cdc1452998630ea70fb/include/font.h) defines 16×16 I4 textures: 4-bit intensity, two pixels per byte, 128 bytes per glyph. The stock message texture buffer contains 120 glyphs per decoded textbox. A TrueType font such as Vazir must be rasterized; an emulator cannot use its TTF directly.

[z_message.c](https://github.com/zeldaret/oot/blob/14759abf9abb4295de142cdc1452998630ea70fb/src/code/z_message.c) renders one glyph and advances X by `sFontWidths[character - 0x20]`. It implements progressive text reveal, choices, colors, item/controller icons and dynamic inserts. These behaviors must survive translation.

Persian support therefore needs all of:

1. Correct joining forms for Persian letters, including پ چ ژ گ ک ی; normalization of Arabic/Persian variants and ZWNJ behavior.
2. Per-line bidirectional ordering, punctuation mirroring and predictable treatment of numbers, Latin names, controller icons and inserted values.
3. Right-to-left **reveal order**, not merely a visual reversal of the final string. Reversing a Persian line offline while retaining the stock renderer reveals it from the wrong end.
4. Glyph metrics that preserve connections and baselines at native resolution. A legible desktop-font preview does not prove legibility at 16×16 or on a filtered N64 framebuffer.
5. Separate treatment for player-name entry, saved names, file-select, item names, pause menus, title textures and credits. Dialogue translation alone does not translate all interfaces.

Capacity is a real design issue. The Persian core letters plus آ and ء have 117 Unicode contextual forms before adding other hamza forms, punctuation, digits or Latin. Replacing every stock Latin slot would damage untranslated messages and dynamic player names. An engine-level expanded glyph mapping, a separate Persian glyph bank, or a carefully designed use of the wider Japanese message path should be evaluated against the **actual supplied ROM**. None of those engine changes has been implemented or emulator-tested here.

Do not reverse raw message bytes. Control opcodes have argument lengths, and some operands are numerically identical to ordinary character bytes. Preserve their structure in a token stream and apply bidi only to text runs and atomic inline inserts. Color spans, choices, page boundaries, script events, sound effects and chained message IDs must remain semantically correct.

## Version facts for the first supplied ROM

The actual base version must be verified by checksum; a filename or header alone is insufficient. Prefer choosing one clean retail base first. Do not apply a PAL Arabic patch to an NTSC ROM.

For **NTSC 1.0 only**, verified from zeldaret's configuration and extraction source:

| Item | Value |
| --- | --- |
| Compressed US ROM MD5 | `5bd1fe107bf8106b2ab6650abecd54d6` |
| DMA table start | `0x7430` |
| `nes_font_static` DMA index | `21` (entry at `0x7580`) |
| English message segment DMA index | `22` (entry at `0x7590`) |
| `code` DMA index | `27` (entry at `0x75E0`) |
| `code` VRAM base | `0x800110A0` |
| English message table VRAM | `0x8010EA8C` |
| English message table offset within extracted `code` | `0xFD9EC` |

Sources: [NTSC1.0 config](https://github.com/zeldaret/oot/blob/14759abf9abb4295de142cdc1452998630ea70fb/baseroms/ntsc-1.0/config.yml), [segment ordering](https://github.com/zeldaret/oot/blob/14759abf9abb4295de142cdc1452998630ea70fb/baseroms/ntsc-1.0/segments.csv), [message extraction](https://github.com/zeldaret/oot/blob/14759abf9abb4295de142cdc1452998630ea70fb/tools/extract_text.py).

DMA entries are big-endian `>IIII`: virtual start/end, physical start/end. A nonzero physical end indicates compression; symbolic/deleted entries need separate handling. Message records are `>HBxI`: 16-bit ID, packed textbox type/position, padding, segmented message pointer. ID `0xFFFF` terminates the table. ID `0xFFFC` is the ordered-font message and must not be treated as ordinary dialogue.

For the Arabic patch's reported **PAL 1.1** base, Hylian Grimoire's inspected profile instead uses DMA table `0x7950`, with the English table at decompressed-ROM offset `0xB8021C`. These are profile facts, not evidence that the Arabic patch was applied or tested.

If using decompilation, explicitly run `make setup VERSION=ntsc-1.0` and a matching build command for an NTSC1.0 input, or select the supplied version's equivalent. Modding builds use `NON_MATCHING=1`; pristine checksum comparison must first pass separately. Never present a debug/GameCube/PC-port build as a retail N64 translation.

## Next execution steps and completion gates

1. Obtain the user's clean ROM, normalize byte order, verify the complete checksum and retain an untouched local copy outside source control.
2. Extract text and metadata locally. Verify that untouched extraction/repacking is lossless before introducing translation. Keep extracted original game text/assets out of public commits.
3. Select the renderer approach after inspecting the actual base and, if useful, the Arabic patch's binary behavior. An Arabic patch without published source/license is a research reference, not automatically reusable open-source code.
4. Implement and test a small in-game proof: connected Persian letters, a multiline message, an item/controller icon, colored text, a choice, a saved player name and a number. Rasterize the licensed Vazir font and inspect native-resolution output for clipping and visible joins.
5. Translate every extracted message with consistent terminology; preserve event controls and review line/page limits. Translate UI graphics and name-entry behavior separately. Report untranslated/omitted content explicitly.
6. Recalculate the correct N64 CIC checksum after binary changes; validate DMA ranges and resource sizes. Produce a BPS/xdelta patch tied to the verified base checksum and optionally a private patched ROM for the user.
7. Test a cold boot, new game, intro, saved-game reload, early gameplay and representative dialog/menus on at least two N64 emulator implementations. Retain screenshots and exact emulator/version/graphics-core settings. Full-game correctness needs wider playtesting, especially timed/minigame/cutscene/choice dialogs.

No `mupen64plus`, `retroarch`, `xvfb-run` or `.NET` executable was found in PATH during this inspection. Emulator execution and Hylian Grimoire execution were therefore **not performed**. Synthetic font/codec tests can run without a ROM; they do not establish in-game compatibility. The user-supplied ROM remains the prerequisite for actual extraction, final ROM production, and gameplay validation.

## Comparison of the published game sources and related projects

The following additional repositories were actually inspected, rather than inferred from project names. Revisions pin this comparison; they are not claims about future upstream releases.

| Candidate | Inspected evidence | N64 ROM suitability / decision |
| --- | --- | --- |
| [zeldaret/oot](https://github.com/zeldaret/oot/tree/14759abf9abb4295de142cdc1452998630ea70fb) | README lists original N64 builds and requires externally supplied assets; `src/code/z_message.c`, `z_kanfont.c`, version configs and `include/message_data_fmt.h` expose the original engine. | **Primary engine and version reference.** It can rebuild original N64 targets when set up with the matching user ROM. These are reverse-engineered published sources, not an official Nintendo source release. No root license was found; do not describe the whole tree or extracted assets as freely licensed open source. |
| [OoTRandomizer/OoT-Randomizer](https://github.com/OoTRandomizer/OoT-Randomizer/tree/ea59907ab2641dc2117c8e1b6d35803a0782c4b0) | README explicitly requires NTSC-US 1.0 and emits `.z64` for N64/emulators. `Messages.py` contains token argument lengths, message read/repack logic and expansion into the Japanese message bank. `Rom.py` maintains DMA/header updates; `crc.py` implements the game's N64 CRC. | **Strong native-ROM patching reference.** Reuse appropriately licensed small tooling components, not the randomizer's gameplay changes. Its root license is MIT except specifically identified GPLv2+ folders. Current README requires Python 3.13+; this Python 3.12 environment has not executed the randomizer. |
| [HarbourMasters/Shipwright](https://github.com/HarbourMasters/Shipwright/tree/2827fc2a0f56a9cdc18a87adf8c1bb7e91315f41) | README describes Windows/Linux/macOS applications, extraction of supplied ROM assets into `.o2r`, and DirectX/OpenGL/Metal rendering using libultraship. | **Do not use as the output platform.** A Persian Ship of Harkinian mod is a PC-port mod, not a ROM for an N64 emulator. Useful only as secondary source-reading/UI reference. No blanket root license was found in the inspected checkout; component rights must be checked individually. |
| [HarbourMasters/libultraship](https://github.com/HarbourMasters/libultraship/tree/759b13401cd6903daa67a00a753066f791622e78) | README explicitly calls it reimplementations of libultra on modern hardware, with `.otr`/`.o2r` assets. README and GitHub license metadata identify MIT; third-party libraries have separate licenses. | **Exclude from the native N64 runtime.** Useful host-side porting infrastructure, not the original N64 SDK or a drop-in way to build an emulator-compatible ROM. Note Shipwright pins its own `kenix3/libultraship` submodule revision, so this canonical repository's HEAD is not asserted to be Shipwright's exact dependency. |
| [N64Recomp/N64Recomp](https://github.com/N64Recomp/N64Recomp/tree/ffb39cdad1da5de07eaaa48bd1db4a89a7986771) | MIT license. README says it translates N64 instructions into C functions for a host compiler and requires a modern runtime; its patch mode replaces functions in the host recompiled executable. | **Exclude from the deliverable path.** It is valuable for native ports and analysis, but producing host C is the opposite direction to building a MIPS N64 ROM. Its “patches” are not automatically N64 ROM patches. |
| [z64dev/zzrtl](https://github.com/z64dev/zzrtl/tree/6aedb0c37fa9d7b701424fcf5a07dac660f30198) | GitHub resolves old `z64tools/zzrtl` and `z64me/zzrtl` URLs to this repository. README documents scripted OoT/MM filesystem dumping/injection and compression for projects intended for real N64/VC. GitHub metadata identifies GPL-3.0. | **Possible packaging alternative**, particularly if a native renderer hook requires additional files. It does not supply a verified Persian renderer. Keep GPL obligations if incorporating code; using an external tool does not make its source MIT. |
| [z64dev/z64rom](https://github.com/z64dev/z64rom/tree/b23d8813cbaf4cfa728ecbc8b50e87895bd5ca5e) | GitHub metadata says GPL-3.0 and not archived; README provides Linux/Windows build steps. `z64tools/z64rom` at `acc7d5a3883a0f2394bdcceca7deb45d8aa749ac` is archived and directs readers to the newer fork; `z64utils/z64rom` resolves to `z64dev/z64rom`. | **Secondary native modding tool candidate**, not proof of a working translation path. Do not recommend the archived upstream as maintained. Only README/metadata were inspected here; no build or renderer capability was verified. |
| [xdanieldzd/sharpocarina](https://github.com/xdanieldzd/sharpocarina/tree/ea2220be12256eedaf859061a297c49a4af4dafb) | GitHub confirms the actual repository, whose root contains `MapDev.sln` and `MapDev/`; no README endpoint or detected license was available. `z64tools/SharpOcarina` returned 404. | **Do not select as the translation foundation.** Source visibility and a familiar Zelda tool name do not establish text/RTL capabilities or reuse permission. No unsupported capability or license is assumed. |

For independent inspection, the particularly relevant randomizer files are [Messages.py](https://github.com/OoTRandomizer/OoT-Randomizer/blob/ea59907ab2641dc2117c8e1b6d35803a0782c4b0/Messages.py), [Rom.py](https://github.com/OoTRandomizer/OoT-Randomizer/blob/ea59907ab2641dc2117c8e1b6d35803a0782c4b0/Rom.py), [crc.py](https://github.com/OoTRandomizer/OoT-Randomizer/blob/ea59907ab2641dc2117c8e1b6d35803a0782c4b0/crc.py) and [LICENSE](https://github.com/OoTRandomizer/OoT-Randomizer/blob/ea59907ab2641dc2117c8e1b6d35803a0782c4b0/LICENSE).

`repack_messages()` is not a safe drop-in untouched-game repacker: its inspected defaults enable skipping and speed up text; it transforms message contents and assumes the randomizer's expanded table/bank arrangements and associated runtime patches. Its added opcodes `0xF0`–`0xF3` likewise are not stock-game opcodes. Use it to understand tested native-ROM techniques, while preserving original controls, timings, events and table assumptions in this translation project.

## Chosen implementation direction

**Choose an independently authored extension of the original N64 message renderer, with an expanded Persian glyph bank and a version-checked ROM patch, using zeldaret's original-engine/version information and permissively licensed tooling references.** Keep source and translation catalogs in this repository, and consume the user's ROM locally. This makes RTL behavior, contextual shaping, glyph mapping and bug fixes inspectable without depending on unpublished Arabic implementation code. The choice is an engineering decision; the renderer remains work to implement and test.

Use offline Unicode shaping/layout to prepare static Persian text and the licensed Vazir glyphs, but keep runtime handling for player names, scores, timers and progressive reveal. The runtime must render prepared glyph sequences in the correct reveal order, preserve the original control stream, and support dynamic directional inserts. Do not rely on replacing ASCII bytes with one presentation-form glyph each as the complete solution.

**Default first target: clean NTSC-US 1.0**, because both the original decompilation metadata and mature native-ROM patching examples cover that exact revision. This choice also avoids requiring the user to possess PAL 1.1 solely for an Arabic dependency. Preserve original gameplay; selecting the randomizer as a reference does not authorize randomizing the game.

**PAL 1.1 remains a valid alternate target if that is the user's supplied clean ROM.** Its Arabic patch is useful evidence of an existing right-to-left localization, but a binary patch without published source and reuse terms is not a substitute for an auditable renderer. Inspect it only against its verified matching base. Do not transplant NTSC addresses into PAL, and do not silently change the game's region or require a different ROM before inspecting what the user actually provides.

No candidate inspected here removes the need for the user's game assets or for in-emulator testing. No candidate was found to provide a verified complete Persian Ocarina of Time N64 translation ready to relabel and release.

## Execution update after the user's ROM upload

The user subsequently supplied original ROMs through their Drive folder. Both local files were verified against known complete-file checksums:

- US NTSC 1.0, 33,554,432 bytes, MD5 `5bd1fe107bf8106b2ab6650abecd54d6`.
- PAL 1.1, 33,554,432 bytes, MD5 `d714580dd74c2c033f5e1b6dc0aeac77`.

The original N64 **US NTSC 1.0** baseline has now been successfully built from the pinned zeldaret source at `/tmp/zelda-oot-reference`, using the user's own assets. Source files remained unchanged. Required MIPS binutils and libxml2 development files were downloaded through Debian's signed APT indexes, checksum-verified by APT and extracted without root into `private/toolchain/root`. Upstream IDO and EGCS compiler archives passed their existing SHA-256 checks. Dependencies were installed in the upstream checkout's separate virtual environment.

Executed successfully from the upstream checkout:

```sh
. /workspace/zelda/private/toolchain/activate.sh
make setup VERSION=ntsc-1.0 -j4
make VERSION=ntsc-1.0 REGION=US -j4
make compress VERSION=ntsc-1.0 REGION=US N_THREADS=4 -j4
```

`REGION=US` is essential for the build: upstream defaults `VERSION=ntsc-1.0` to `REGION=JP`. Asset setup itself is selected by version and did not need repeating.

| Validated output | Result |
| --- | --- |
| Original decompressed N64 ROM | Expected MD5 `6829a16db1a34e8ce989847cd8da8d9a`; upstream comparison **OK** |
| Original recompressed 32 MiB N64 ROM | Expected MD5 `5bd1fe107bf8106b2ab6650abecd54d6`; upstream comparison **OK** |
| Recompressed ROM vs supplied US ROM | Full byte-for-byte comparison **identical** |
| Recomputed CIC-6105 header checksum | `EC7011B7 7616D72B` |
| Tracked upstream source changes | None |

Build evidence is saved in ignored local `private/baseline-build.json`; logs are `private/oot-baseline-{setup,build,compress}.log`. Local activation, reproducible build commands, Python dependency versions and downloaded Debian package hashes are retained in `private/toolchain/`. The compiled ELF and linker map are available under the upstream checkout's `build/ntsc-1.0/` directory. These files contain or derive from the user's game assets and must remain private.

This proves that the native original-game toolchain, extraction, compilation, recompression and checksum path work in the current machine. It does **not** prove that a Persian renderer has been integrated, that all dialog is translated, or that a modified ROM has passed emulator testing. Keep modified builds in a separate build directory, with original baseline checks retained; intentionally changed ROMs cannot match the original game checksum.

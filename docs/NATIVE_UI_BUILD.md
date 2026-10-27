# Combined native-v2 UI texture build

This separate, unreleased build combines the 1,089-message supported bank with
29 generated simple menu labels. Compilation, stock PNG conversion and complete
ROM readback passed. It does not translate every UI surface or validate
Android/M64Plus FZ or Windows. Existing original, v1, NAME and supported-bank ROMs
are immutable. UI gameplay capture remains a separate gate.

The selected generated directory is `private/ui-font/simple-labels-v1`, manifest
SHA256 `678e79a88b4c5fccb76cd3b2b93fd88e8535c627554d2193a5d41e6950219b45`.
Its 29 successes were installed; all 327 refused catalog rows were excluded.
Five combining-mark labels remain outside this v1 selection.

`native/ui_adapter/build.py` independently copies `/tmp/zelda-oot-v2-supported`
to `private/builds/oot-v2-ui` using `copytree/copy2`, preserving symlinks and
checking every regular file for distinct inodes. It refuses an existing tree.
The durable build record is `private/ootfa-v2-ui-build.json`; the result ROM is
`private/ootfa-v2-ui.z64`. Detailed texture hashes and ROM offsets stay private.

The preparer checks the pinned revision, `title_static.xml` SHA256, every one of
its 117 extracted PNG hashes/dimensions, and the explicit selected manifest hash.
Only successfully generated labels with the renderer's reviewed identity and
geometry are installed. Rejected labels are excluded. The generated PNG must
reencode to its exact exported IA8/IA16 bytes before installation. Original
dimensions, texture offsets, Japanese labels, font, game source, dialogue runtime
and message bank are preserved.

Each installed PNG replaces only its corresponding extracted English texture in
the new tree. Only the changed texture's stale `.inc.c` is removed. The normal
upstream `build_from_png` make rule regenerates it, then the original IDO flags
compile the ROM. No private conversion shortcut or raw ROM injection is used.

Verification reads the compressed ROM through its actual DMA table and finds
`title_static` from the linker map. Every installed range at its XML offset must
equal the exported IA bytes, and each stock converter `.inc.c` must match too.
All remaining bytes of `title_static` are compared with the supported-bank ROM.
Every non-UI DMA file must also be byte-identical, except for the physical DMA
table and the CIC6105 header words. Virtual ranges and DMA entry count remain
identical. The complete English dialogue bank is compared byte-for-byte with
the 1,089-message checkpoint; Japanese/text/font data are covered by the same
non-UI comparison. CIC6105 is independently recalculated and checked.

Run from the project root, using the exact hash of the reviewed generated UI
manifest. The output directory must already contain `manifest.json`,
`fit-report.json`, and their generated PNG/IA files:

```bash
.venv/bin/python -m unittest discover -s native/ui_adapter -p 'test_*.py' -v
.venv/bin/python native/ui_adapter/build.py --textures private/ui-font/SELECTED \
  --manifest-sha256 EXACT_REVIEWED_MANIFEST_SHA256
```

Build and compression logs are `private/ootfa-v2-ui-build.log` and
`private/ootfa-v2-ui-compress.log`. The helper checkpoints after clone,
installation, compilation, compression and readback. Resume a fully installed
tree with the same arguments plus `--stage build`, or a completed compression
with `--stage verify`. An interrupted partial clone/install requires inspection;
it is never silently merged or overwritten.

Completed checkpoint, 2026-10-27 UTC:

- Three host checks passed: strict stock-converter parsing/endianness, exact
  selected byte readback with unchanged-range enforcement, and manifest file
  path/symlink rejection.
- The independent copy checked 77,729 regular files for distinct inodes and
  preserved five symlinks. The build log contains exactly 29 normal
  `build_from_png` conversion commands.
- All 29 textures matched exported IA bytes in the converter output and actual
  compressed ROM. `title_static` is DMA entry 939, VROM `0x01A4E000`. Every other
  byte in that file remained identical, including all 88 unselected textures.
- 1,508 non-UI DMA files were byte-identical to the supported-bank ROM, apart
  from the two header CRC words. The separate DMA-table entry changed physical
  locations through normal recompression; its virtual layout stayed identical.
- The complete 501,760-byte English bank stayed identical, SHA256
  `aec83a8d7afe517e2da9d83b85d57d01c435f086c18385450825f14d0870a034`.
  All protected source and original/previous-ROM hashes remained unchanged.
- The 33,554,432-byte result has SHA256
  `355761875460d8ea59c2fd1d43f8b64e596e93e6d3fc31dfbeb46fea0d07dec6`.
  Independently verified CIC6105 header words: `75658821 0B6917B6`.

Exact successful build command:

```bash
.venv/bin/python native/ui_adapter/build.py \
  --textures private/ui-font/simple-labels-v1 \
  --manifest-sha256 678e79a88b4c5fccb76cd3b2b93fd88e8535c627554d2193a5d41e6950219b45
```

Current exact next step: capture file-select, name-entry and options screens on
Linux, inspect native-size readability/placement, then prepare a separate BPS
milestone. Do not infer actual UI appearance from the successful byte readback.
No BPS, upload or commit is performed by this helper.

## Scoped actual UI observation

Root run `private/emulator/runs/v2-ui-menus-01` completed with Rice/Linux and
standard4MB. Persian file-select heading, Copy/Erase/Options and Name/Confirm
were visually inspected. The Latin keyboard still accepts K; File1/2/3 and
controller-help remain original. Exact scope/hashes are recorded separately in
`private/emulator/v2-ui-validation.json`; this does not validate every29state.
The optimized BPS independently reproduced the exact UI ROM with CIC6105 valid.

Options run `v2-ui-options-02` also visibly reached the Persian options screen,
changed Stereo to Mono and Switch to Hold, and returned with B. All10options
labels were inspected there. Dummy audio was used, so this checks selection
state and text, not audible output. The first options-input attempt stayed at
title and is recorded as an input-timing attempt, never an options pass.

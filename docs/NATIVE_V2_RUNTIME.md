# Native v2 runtime work checkpoint

This is a built implementation with a scoped in-game observation, not a full release.
The v1 ROM and pristine build tree must remain unchanged.

The typed compiler and runtime agreed on six-byte records:

- `03 01 gid_hi gid_lo x y`: positioned static atlas glyph, one decoded slot.
- `03 02 run_id x y reserved_width`: run anchor, no decoded slot, followed
  immediately by the stock NAME opcode (`0F`).

Coordinates are pixels relative to `(40, R_TEXTBOX_Y + 8)`. Glyph positions
remain in logical reveal order; stock controls keep their decoded order. The
200-entry sidebuffer marks custom placeholders and actual stock NAME characters.
Static glyphs draw the custom I4 atlas directly and never consume charTexBuf.
NAME retains the original saved-character conversion and cache loads. Only
nonspace dynamic glyphs advance the draw-side stock cache index.

NAME uses stock textures at 100% scale, with stock widths (spaces are six pixels).
The eight-character worst case is `WWWWWWWW`, 120 pixels. Each line reserves
this width offline, then runtime shifts glyphs visually to the left of that run
right by `reserved-actual`. A run's own left edge also receives its own shrink.
All transforms use original coordinates, so multiple run shrinks compose once.

Runtime arrays are separate static bounded objects; MessageContext and PlayState
sizes stay unchanged. Raw and decoded bounds, atlas IDs, run IDs and NAME width
are checked. Errors terminate the current page safely and set a diagnostic flag.

The active-v2 quicktext scanner is bounded and follows atomic stock control
operands. In particular, `09` or `02` inside SFX operands cannot prematurely end
quicktext. The original scanner remains in use for unmodified messages.

## Build completed

`native/oot_v2/prepare.py` checks the pristine `z_message.c` SHA256 and the
extracted US message-source SHA256. It refuses output or installation anywhere
inside either protected reference/v1 tree, before writing files. It generates
the custom atlas, patches only the selected English MSG field, and adds hooks
to the original English decoder/draw path. Japanese, credits and other message
IDs retain their original paths. It does not replace the gameplay state machine.

The archive `private/checkpoints/oot-build-trees.tar.gz` was verified against
PROJECT_STATE.json and restored after the transient `/tmp` trees disappeared.
The reference tree was copied into `/tmp/zelda-oot-v2`. The actual pinned IDO
build and compression both completed, with original flags:

```bash
.venv/bin/python native/oot_v2/prepare.py \
  --source /tmp/zelda-oot-reference \
  --translation translations/fa/kokiri-1070-10df.json \
  --output private/ootfa-v2-generated --apply-to /tmp/zelda-oot-v2
source /workspace/zelda/private/toolchain/activate.sh
make -C /tmp/zelda-oot-v2 VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4
make -C /tmp/zelda-oot-v2 compress VERSION=ntsc-1.0 REGION=US COMPARE=0 N_THREADS=4 -j4
```

The generated manifest remains conservative (`generated-not-built...`); the
separate actual build record is `private/ootfa-v2-build.json`. The build command
logs are `private/ootfa-v2-build.log` and `private/ootfa-v2-compress.log`.

The separate ROM is `private/ootfa-v2-name.z64`, 33,554,432 bytes, SHA256
`d2ff16eb875c66558d24fcd19f76450251df784986cf3ed7e52a838a915428f5`.
Independent CIC6105 recomputation matched header `D5A3D5F9 35CE6613`.
This v2 test changes only message `0x1095`, two pages with actual saved NAME.
The v1 seven-message Persian overlay is preserved in its own ROM/tree; it is
not included in this separate runtime experiment.

The atlas is 31,616 bytes / 247 glyphs. The compiled message is 412 bytes after
discarding original bank alignment padding; the authoring report's 415 includes
that old padding. The page decoded upper bounds are 36 and 68 bytes, with at
most eight stock texture slots per page. No stock buffer was enlarged.

The rebuilt ROM's relocated `sNesMessageEntryTable` was found in its linker map
and parsed from the actual decompressed code/message DMA files. Its `0x1095`
wire bytes match the generated typed stream. The other 2113 ordinary entries
are byte-for-byte identical to the original. Internal final `0xFFFD` still
contains END, with final bank zero padding changing from 11 to 15 bytes.
The pristine `z_message.c` and v1 ROM hashes remained unchanged.

## Checks and next validation

The exact runtime include passes strict C99 and AddressSanitizer/UBSan checks:

```bash
.venv/bin/python -m unittest discover -s native/oot_v2 -p 'test_*.py' -v
cc -std=c99 -Wall -Wextra -Werror -pedantic \
  -fsanitize=address,undefined native/oot_v2/test_runtime.c \
  -o /tmp/ootfa-v2-runtime-tests
/tmp/ootfa-v2-runtime-tests
```

Four Python tests cover source-hash refusal, destination protection before any
write, English-only bank replacement and the actual pinned source edit. C
checks cover direct atlas texture addressing, stock NAME cache parity including
interior spaces, saved-name width, multiple shrink transforms, bounds, invalid
atlas IDs, page reset and quicktext operands which resemble opcodes. An
independent agent reran these checks and reviewed the installed game source.

The optimized version-bound BPS was independently applied and reproduced the ROM
exactly. Run `private/emulator/runs/v2-name-01` completed with core-frame input
and standard4MB. Both pages were visually inspected: saved K, connected Persian,
red Deku name and blue surrounding prose, partial logical reveal and advancement
into subsequent original dialogue. SRAM word-swapped bytes were normalized and
its `ZELDAZ` marker, saved K encoding and checksum independently verified.
Exact hashes/scope: `private/emulator/v2-validation.json`; the recoverable patch
is `patches/ootfa-native-name-v0.2.bps` (apply only to original base, never v1).

Next: build the larger supported subset separately, then cover long/mixed/short
names and further controls. Actual
Android/M64Plus FZ and Windows application validation remain unrun. Only NAME
is integrated as a dynamic run; the compiler explicitly refuses other runtime
insertions, icons, choices, SHIFT, backgrounds and ocarina controls. Full corpus
translation/layout integration and a full game playthrough remain incomplete.

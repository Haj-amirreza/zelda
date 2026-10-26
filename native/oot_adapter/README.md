# Native OoT proof adapter

This directory contains an original, deliberately limited integration for the
original USA NTSC 1.0 N64 build of `zeldaret/oot` at commit
`14759abf9abb4295de142cdc1452998630ea70fb`. It does not port the game to PC.

`prepare.py` reads a verified user-supplied USA 1.0 ROM and a pristine source
tree, shapes the Persian-only page definitions using Vazirmatn, emits aligned
16×16 I4 textures, layouts, source includes and a narrowly checked source diff.
It never changes the inspected source tree. Outputs go into an ignored build
directory. Copy those outputs onto **a separate build tree**, preserving the
matching baseline and its verification results.

```sh
.venv/bin/python native/oot_adapter/prepare.py \
  --source /tmp/zelda-oot-reference \
  --rom private/base-us-10.z64 \
  --output build/ootfa-proof-adapter
```

The adapter preserves original message byte streams, decoder, page boundaries,
delayed breaks, fades, sounds, text IDs, events and game state transitions.
Only the glyph drawing for an explicitly compiled message ID + raw page-start
offset is suppressed and replaced with the native Persian layout. All other
messages and unsupported pages retain the stock path. Selected pages containing
dynamic inserts, choices, backgrounds or button icons are refused at generation.
The original font remains unmodified for all stock messages and menus.

This is a proof, **not a complete translation engine**. Persian reveal order
uses logical clusters and native glyph placements, while its timing is mapped
proportionally onto the original page's reveal progression. Selected pages use
one text color, not the original inline color spans. Runtime player names,
choices, icon alignment, general pagination, memory streaming, complete menu
translation and a translated bytecode stream are future integration work.

The small proof font bank resides in the rebuilt code segment. This does not
establish a safe memory budget for every message or for a full-game bank.
The verified incremental build command is `make VERSION=ntsc-1.0 REGION=US
COMPARE=0`, retaining the matching baseline's compiler flags. `COMPARE=0`
disables the original-ROM equality check because modified code intentionally
differs. Do not change `NON_MATCHING` on cached objects without rebuilding the
affected objects consistently. Building this directory does not establish ROM
bootability: verify CIC-6105 checksums and run the emitted N64 ROM in an emulator.

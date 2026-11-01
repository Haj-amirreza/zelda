# V4 bounded raw/layout profile

Source-integrated adapter with a **built, scoped-tested v0.6 ROM**. It retains v3's
six-byte positioned records and stock page/control skeleton. A separate aligned
8192-byte raw buffer handles long selected English-bank messages without
changing `Font`, `MessageContext` or `PlayState`.

`OotfaV4_LoadRaw` checks selection, actual DMA length and capacity before copying.
Unselected and short messages keep the stock buffer. Invalid loads produce END
without DMA. The stock font-order, Japanese and credits paths must stay stock.
`prepare.py` pins the original source and installs the raw macro, guarded NTSC
English DMA wrappers and selected-message callback bypass. Japanese/credits/PAL
load calls and wide draw remain unchanged. Three adapter tests cover these edits.

Normal messages retain the byte-exact approved atlas/100% draw. Its actual size
is12px (the generator's14px upper bound auto-selected12px to fit16x16 cells).
Compact messages use a second12px Vazirmatn atlas, measured row packing,4px top inset and60px colored
height. Stock NAME/icon textures draw at the original English75% scale; NAME
measurement includes conservative scaled real-I4 ink and unchanged space/cache
semantics. No source page is added or removed.

Host checks already executed:

```bash
cc -std=c99 -Wall -Wextra -Werror -pedantic native/oot_v4/test_runtime.c -o /tmp/ootfa-v4-runtime-tests
/tmp/ootfa-v4-runtime-tests
cc -std=c99 -Wall -Wextra -Werror -pedantic -fsanitize=address,undefined -fno-omit-frame-pointer native/oot_v4/test_runtime.c -o /tmp/ootfa-v4-runtime-sanitized
/tmp/ootfa-v4-runtime-sanitized
.venv/bin/python -m unittest discover -s native/oot_v4 -p 'test_runtime_pixels.py' -v
```

The real-I4 strict/sanitizer tests passed2/0skip, including the external buffer,
exact8192 boundary, oversize/truncated/unknown loads, compact NAME and geometry.
The old normal-mode matrix remains covered. Pixel fixtures/ROM data stay private.
Five Python profile tests also compile0x109A/0x10D1/0x1034 with10/6/2unchanged
pages. IDO build, all1862message/UI readback, CRC and independent BPS apply now
passed. All10pages of109A, its4row page, old NAME/colors and Linkhousegameplay
were visually inspected onLinux/Rice4MB. Android/Windows, naturalMido/item
cases, fullgame/audio/gameplay-save remain pending. Preserve v0.5 and v0.6.

Full-corpus fit:1862 messages/2958 pages,543 added,0 lost,252 refused. Both atlas
banks total497 cells/63616 bytes. All1319 older wires were independently compared
unchanged. `supported-ids.json` pins this exact selection;34 UI labels remain
the same as v0.5. Name keyboard and unsupported dynamic inserts remain pending.

Durable build pipeline (already executed successfully for current defaults):

```bash
.venv/bin/python native/oot_v4/build.py --stage generate
.venv/bin/python native/oot_v4/build.py --stage build
```

It independently clones the pristine tree under private/builds, freezes all
generated/installed inputs, verifies the entire real message bank, original
unselected/Japanese/font assets, UI bytes and all unrelated DMA relocations.
Default outputs are fresh v4-sample-20261101 paths; v0.5 is protected by hash.
**Do not regenerate the completed sample.** Use a new version and paths for a
concrete source/translation change. Read docs/HANDOFF_V06_20261101_FA.md for the
current operational next step. Main tests137/nativev4 tests12 passed. ROM40MiB
does not imply8MB console RAM: the opening was observed with expansion disabled.

# V4 bounded raw/layout profile

Host-stage source, **not yet an integrated or built ROM**. It retains v3's
six-byte positioned records and stock page/control skeleton. A separate aligned
8192-byte raw buffer handles long selected English-bank messages without
changing `Font`, `MessageContext` or `PlayState`.

`OotfaV4_LoadRaw` checks selection, actual DMA length and capacity before copying.
Unselected and short messages keep the stock buffer. Invalid loads produce END
without DMA. The stock font-order, Japanese and credits paths must stay stock.
The source adapter that installs these hooks is the next step and is not yet
present: merely compiling this include does not route the game's real loader.

Normal messages retain the approved14px atlas/100% draw. Compact messages use a
second12px Vazirmatn atlas, measured row packing,4px top inset and60px colored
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
pages. These results are host evidence; IDO/readback/emulator/Android remain
pending for v4. Preserve the accepted v0.5 sample and its source revision.

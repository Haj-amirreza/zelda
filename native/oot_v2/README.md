# Native escaped text stream v2

`prepare.py` emits a hash-checked patch for the pinned original US decoder/draw
source and only the selected English message bank entries. Generated game
source, glyph assets and ROMs belong in ignored private build directories.

The runtime include adds no fields to `MessageContext` or `PlayState`. It uses
200 decoded-position descriptors and eight page-local dynamic anchors. Glyph
records draw the custom atlas directly. Stock saved-name conversion and cache
loads are retained, and only nonspace NAME glyphs advance the draw cache index.
Stock controls execute in their original logical order; static glyphs occupy
one decoded reveal position each. Coordinates express the visual RTL order.

The compiler is `src/ootfa/stream.py`. The six-byte wire protocol and actual
build/test evidence are documented in `docs/NATIVE_V2_RUNTIME.md`. This is an
experimental implementation for message 0x1095, not a complete ROM translation.

Run the four generator checks with:

```bash
.venv/bin/python -m unittest discover -s native/oot_v2 -p 'test_*.py' -v
cc -std=c99 -Wall -Wextra -Werror -pedantic native/oot_v2/test_runtime.c -o /tmp/ootfa-v2-tests
/tmp/ootfa-v2-tests
```

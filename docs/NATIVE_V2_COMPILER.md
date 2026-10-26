# Typed stream compiler checkpoint

`src/ootfa/stream.py` implements an experimental compiler and a lossless typed
codec. This checkpoint is not a full translation release or an in-game result.
The v1 opening proof is unchanged. Native integration is described separately in
`docs/NATIVE_V2_RUNTIME.md`.

The agreed six-byte records are:

| Record | Bytes | Meaning |
| --- | --- | --- |
| Glyph | `03 01 gid_hi gid_lo x y` | One logical glyph, atlas ID and visual position |
| Anchor | `03 02 run_id x y reserved_width` | One atomic layout run, immediately before original NAME |

`gid` is unsigned big-endian. Coordinates are pixels relative to
`(40, R_TEXTBOX_Y + 8)`; default width is 240, line spacing 16, and maximum
three lines. Descriptor X is bounded to 255 and Y to 80. Compiler options can
request more lines within these bounds, but that does not verify textbox fit.
The catalog's 2,115 original messages were parsed with their operand widths;
none contains an actual unknown `03` opcode. Operand or padding bytes equal to
`03` do not conflict with the escape. No source dialogue is stored in this file.

Implemented behavior:

- Source tokens plus either logical replacement strings or logical translation
  tokens compile into `.data`, `.records`, and an explicit `.report`.
- All source controls, their arguments, page boundaries, and padding stay in
  logical order. Static glyph descriptors appear in logical reveal order.
- Adjacent text is shaped across color/style boundaries. Each actual line gets
  its own bidi pass, preserving the source span and style of each glyph. ZWNJ
  and ZWJ influence joining and do not consume a visible reveal step. Unsupported
  marks/clusters and presentation-form input are refused.
- Source NEWLINEs remain hard line breaks. Optional greedy word wrapping can add
  NEWLINEs within one source line; it never creates or moves a page boundary.
  A too-long word or page produces a fit error for rephrasing.
- NAME is a strong LTR atomic layout item. Each reserves 120 pixels, enough for
  eight stock `W` glyphs at 100% scale. The runtime keeps the saved-name character
  conversion; the compiler never substitutes a literal player name.
- A reference shrink transform uses original visual positions once. Shorter
  names keep their reserved right edge, and content to their visual left shifts
  right by the unused width. Multiple same-line inserts compose in visual order,
  independently of their logical reveal order.
- Complete raw length is limited to 1,280 bytes, conservatively decoded length
  to 200 bytes per page, stock texture use to 120 slots, and anchors to eight per
  page. Static custom glyphs require no stock texture slots. NAME reserves eight.
- Atlas preparation includes printable ASCII and all required Persian forms.
  It selects representative input lines for previews, so compiling the whole
  corpus does not allocate a preview image with thousands of text rows.

The compiler explicitly refuses controller/item icons, two/three choices, SHIFT,
BACKGROUND, OCARINA, and inserts other than NAME. The low-level codec can still
round-trip their atomic original tokens; codec support does not imply layout or
runtime support. Time, score, tokens, fish data, choice cursor positions and icons
remain separate implementation milestones. Original English wrapping is not yet
globally reflowed; source lines are deliberately retained by default.

The first actual target, `0x1095`, compiles as two pages into 415 bytes including
its three original padding bytes. It uses 62 custom glyphs, two NAME anchors,
decoded upper bounds of 36/68 bytes, and eight stock texture slots per page.
Its dedicated atlas contains 247 glyphs / 31,616 bytes. The native source
generator strips old padding and lets the source message macro supply END, so
the corresponding generated bank entry is 412 bytes. Assets and exact reports
are private under `private/native-stream-v2/compiler-1095/`.

All nine translation batches contain 2,114 drafts. The shared corpus atlas has
249 glyphs / 31,872 bytes. The complete fit run is saved privately under
`private/native-stream-v2/corpus-fit/`; these counts are compiler coverage, not
the count of messages installed or validated in the game:

| Result | Preserve source newlines | Enable word wrapping |
| --- | ---: | ---: |
| Compiled, not game validated | 1,089 | 1,090 |
| Layout refused | 392 | 391 |
| Raw 1,280-byte limit refused | 27 | 27 |
| Internal message skipped | 1 | 1 |

Unsupported features overlap across messages: icons occur in 180 refused
messages, choices in 143, non-NAME inserts in 39, and other unsupported controls
in 272. SHIFT alone occurs in 265. There are 606 unique messages refused for
unsupported features. Most layout failures are source pages with four lines,
beyond this checkpoint's conservative three-line default. Even with more lines,
raw message-bank loading, textbox bounds and translated layout still require
separate checks. The codec round-trips all 2,115 original messages when the
optional private catalog is present; fresh-clone tests skip that private check.

There are 25 distinct unsupported feature names: six control names, seven
dynamic-insert names and twelve button/icon names. Counts below overlap; IDs
are examples for selecting the next incremental test cases.

| Feature | Messages | Example message IDs |
| --- | ---: | --- |
| SHIFT | 265 | `0x000F`, `0x0018`, `0x0019` |
| TWO_CHOICE | 138 | `0x0006`, `0x0018`, `0x001A` |
| ITEM_ICON | 108 | `0x0001`, `0x0002`, `0x0003` |
| OCARINA | 16 | `0x086D`, `0x086E`, `0x086F` |
| THREE_CHOICE | 5 | `0x003B`, `0x1038`, `0x208B` |
| BACKGROUND | 2 | `0x0300`, `0x088B` |
| FISH_INFO | 11 | `0x4080`, `0x4083`, `0x4086` |
| TIME | 10 | `0x0205`, `0x0206`, `0x0219` |
| HIGHSCORE | 8 | `0x022A`, `0x031A`, `0x0328` |
| RACE_TIME | 4 | `0x2004`, `0x2012`, `0x208F` |
| TOKENS | 4 | `0x0024`, `0x0028`, `0x0029` |
| POINTS | 2 | `0x6045`, `0x6047` |
| MARATHON_TIME | 1 | `0x6085` |
| Button C | 55 | `0x0010`, `0x0011`, `0x0012` |
| Button A | 32 | `0x0037`, `0x004A`, `0x004C` |
| Button Z | 26 | `0x004C`, `0x0107`, `0x0119` |
| Button C_DOWN | 19 | `0x0030`, `0x0031`, `0x0032` |
| Button C_LEFT | 19 | `0x0030`, `0x0031`, `0x0032` |
| Button C_RIGHT | 19 | `0x0030`, `0x0031`, `0x0032` |
| Button CONTROL_PAD | 19 | `0x0030`, `0x0031`, `0x0036` |
| Button B | 12 | `0x002E`, `0x004A`, `0x004B` |
| Button R | 8 | `0x004C`, `0x004E`, `0x009F` |
| Button C_UP | 6 | `0x0101`, `0x1017`, `0x103E` |
| Button TRIANGLE | 2 | `0x0343`, `0x1022` |
| Button L | 1 | `0x1039` |

Meaningful synthetic tests cover argument bytes resembling opcodes, bidi across
colors, joining controls, Latin/digit ordering, explicit pages, word wrapping,
two simultaneous names, short/maximal name widths, atomic unsupported choices
and inserts, source-skeleton mutation, raw/decoded limits and ASCII atlas export.
Run `.venv/bin/python -m unittest discover -s tests -p test_stream.py -v`.

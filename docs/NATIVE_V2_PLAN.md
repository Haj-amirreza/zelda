# Native text stream v2: design to implement, not a completed feature

The v1 opening ROM and patch are built and observed in-game. Preserve them as
immutable checkpoints. This document records the next implementation route so
context loss does not lead to rebuilding the same limited overlay again.

## Why a new stream

The current overlay keeps source English pages and proportionally maps their
reveal progress onto static Persian layouts. That was useful for proving N64
rendering, but it does not preserve translated inline colors, exact quick-text
timing, dynamic names/numbers, or choices. Putting every translated layout in
static RAM would also be unsuitable for the complete game.

Prefer version-checked changes to the original English `Message_Decode` and
`Message_DrawText` path, keeping its event/page/fade/input state machine and
message ID table. Prepare Persian glyphs/layout offline, but encode them in the
message bank, with typed layout descriptors around original control opcodes.
Do not use the OoTRandomizer repacker unchanged or overwrite the original font.

## Verified stock constraints

Pinned source: zeldaret/oot `14759abf9abb4295de142cdc1452998630ea70fb`.
`VERSION=ntsc-1.0 REGION=US`; original IDO toolchain already works.

- `Font.charTexBuf`:120 textures of128bytes; `Font.msgBuf`:1280bytes.
- `MessageContext.msgBufDecoded`:200bytes; wide alternative100u16.
- Changing `MessageContext` or `PlayState` size moves many offsets. Prefer
  separate bounded side buffers rather than changing those structures.
- Glyph atlas can be a modest aligned bank (~30–40KB with Persian and Latin),
  whereas encoded messages/layouts must stay in ROM and load on demand.
- Raw multi-byte glyph descriptors can make a long message exceed1280bytes.
  Measure the actual compiled corpus; use a separate bounded raw buffer or
  page-wise loads if needed. Never silently DMA a longer message into stock RAM.

## Candidate typed encoding

Confirm a stock-unused opcode (candidate0x03) by parsing the actual source
tokens, not by searching raw argument bytes. Define explicit subtypes for:

1. A positioned static glyph:16-bit atlas index, bounded X/Y, optional flags.
2. An inline layout anchor followed by an existing NAME/time/score insertion.
3. Choice-line Y anchors if translated line layout differs from the stock one.

At decode time, a positioned glyph becomes a harmless decoded placeholder and
an entry in a small side array indexed by decoded-buffer position. Its texture
is drawn directly from the aligned custom atlas. It should neither call the
stock font DMA routine nor consume a stock character-texture slot. Render in
logical glyph sequence, with precomputed visual X/Y: stock progressive reveal
then naturally follows Persian logical order instead of the v1 ratio.

The draw loop must distinguish static custom glyphs, original glyphs/icons and
dynamic runs that still consumed stock texture slots. Otherwise its
`charTexIdx` diverges from the decoder and can read/write outside the120slots.
Validate decoded length, raw length, glyph indices and pixel bounds before
drawing. Keep credits and unmodified language paths on their stock route.

## Controls, shaping, bidi and wrapping

Preserve COLOR, QUICKTEXT, UNSKIPPABLE, EVENT, SFX, TEXTID, FADE, page breaks,
choices and other source operations as typed controls in logical order. Their
operands are atomic. Do not reverse raw bytes or handle operands as characters.
Colors can then remain the stock renderer's current style while positioned
glyphs appear elsewhere on the line.

Shape across harmless styling boundaries, not one colored fragment at a time.
Keep a mapping from each visible logical character to its source text/control
span. Current reshaper disables ligatures; source drafts have no combining
marks. Remove only supported joining controls from drawable indices and assert
that the remaining mapping is dense. Reject unsupported clusters explicitly.
Run bidi per actual wrapped line; keep icons and inserted runs atomic. The
existing `visual_glyphs` indexing code is a useful starting point.

Original NEWLINEs mostly express English wrapping; translated wrapping may
need reflow. Distinguish paragraphs, page boundaries and choice labels. Do not
silently add a page break to a timed cinematic or move an event. Too-long
translations should produce an actionable fit report for review/rephrasing.
Choice cursor positions must match translated choice rows, not an arbitrary
fixed line spacing while the stock cursor uses another spacing.

## Dynamic inserts

Start with NAME in message0x1095, the English `Hello, NAME / Wake up` dialogue
currently reached at the end of the natural-input test. The stock decoder
already converts the saved character set using `FILENAME_DIGIT/UPPERCASE/
LOWERCASE/SPACE/PERIOD/DASH`; retain those semantics. Do not replace the player's
saved name with literal لینک.

For each dynamic run, compile an atomic reserved layout anchor. Decode the
actual run, measure its actual width, preserve Latin/numeric LTR order inside
the Persian line, and adjust neighboring positioned glyphs consistently.
Unused reserved width should not leave a large hole or overlap punctuation.
Multiple inserts on one line need a bounded list of shrink/offset transforms.
Apply those transforms once to original coordinates, excluding each run's own
width correction, so bidi-reordered earlier glyphs remain correct too.

After NAME, cover time, score, tokens, highscore and fish data using the
original typed handlers. Digits/Latin may use the custom atlas; controller
icons can retain original glyph data. Do not assume a static title preview
validates these runtime cases.

## Build and test gates

1. Implement encoder/decoder records and corpus fit reports with synthetic
   tests covering controls with opcode-like arguments, bidi/colors, multiple
   inserts, long names, digits, icons and two/three choices.
2. Generate from the actual user's catalog and version-bound drafts; keep
   extracted original English and generated game assets private.
3. Rebuild a separate v2 ROM, recompute CIC6105, and validate BPS roundtrip.
   Preserve the pristine baseline and the v1 observed-ROM checkpoint.
4. Use core-frame input, screenshots and saved evidence to exercise0x1095,
   a colored item popup, icons, a choice, chained IDs, fade and save/load.
   Run4MB memory. The screenshot clock was implemented; the frame02 schedule
   reached real Deku dialogue. Persist exact schedules and source/ROM hashes.
5. Translate/review the complete corpus and menus/textures. Test actual
   Android M64PlusFZ and Windows Project64/Mupen64Plus separately; Linux
   evidence is useful but is not a claim those applications were run.

No encoding above is already a release format. Verify each design choice
against source behavior and meaningful tests before broadening the native hook.

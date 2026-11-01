# Persian saved names v1

This module is isolated from the v0.7 renderer and original ordered font. It
does not modify original ROMs, SRAM layouts, save checksums, Japanese glyphs or
existing filename bytes. Generated textures, previews and patched retail source
must remain under ignored `private/`.

The pinned USA NTSC 1.0 source is commit
`14759abf9abb4295de142cdc1452998630ea70fb`. NTSC filenames use digits `00..09`,
Japanese kana `0A..AA`, uppercase `AB..C4`, lowercase `C5..DE`, space `DF`, and
punctuation through `EB`. PAL's space `3E` must never be assumed for this ROM.
The old debug name `81 87 61 DF DF DF DF DF` is Japanese リンク. `F0` is outside
every valid stock NTSC filename and marks this version only.

The eight-byte representation is `F0` followed by eight seven-bit logical IDs,
most significant first. ID zero pads the tail; nonzero data after padding and
IDs 103..127 are malformed. Eight visible letters still fit in eight bytes.
IDs 1 and 35 are space and ZWNJ. The complete table is in
[player_name.py](../../src/ootfa/player_name.py). It includes the 32 Persian
letters, آ, ء/ؤ/ئ, ASCII letters/digits and dot/dash. Arabic ي/ك normalize to
Persian ی/ک at Python authoring time. ZWNJ consumes one position and blocks
joining. ZWJ, combining marks, bidi controls and other unsupported characters
are rejected. Leading/trailing/internal spaces are retained; confirmation
requires a visible character. SRAM contains neither UTF-8 nor presentation
forms. Untagged names pass to the stock path without migration or rewriting.
Malformed tagged names bypass stock texture indexing and display an empty name;
their save bytes are left untouched.

`core.inc` is allocation-free and C89-compatible. `Decode` returns 1 for a
valid packed name, 0 for legacy, and -1 for malformed. `IsTagged` also accepts
malformed tagged data so callers can avoid the stock texture path. `Shape`
returns at most eight visual glyphs, contextual form codes, logical source
indices, advances and positions. RTL run order is preserved while every ASCII
letter/digit run remains LTR. This is a bounded name layout algorithm; explicit
Unicode bidi controls are outside the alphabet.

The separate name atlas uses Vazirmatn Regular 12px, baseline 11. All four ی
forms exist (`FBFC`, `FBFD`, `FBFE`, `FBFF`). A glyph cell's drawing coordinate
must be `penX - sOotfaNameOrigin[code]`; this undoes the texture bearing shift
and preserves joins. Centering every glyph separately breaks connected text.
`sOotfaNameInk` supplies actual quantized I4 ink bounds. Atlas entries are
aligned through 64-bit words, serialized big-endian for the target. On a
little-endian host their in-memory byte order is deliberately different; use
the generated `atlas.i4` for host pixel inspection.

The file-select adapter renders the connected preview and the shared
main/open/copy/erase name display. It rewrites only fresh empty-slot entry to
the tagged format. The Persian keyboard has RTL alphabet rows; entry starts
on ا at `(x=12,y=0)`. R switches between Persian and the complete stock-shaped
ASCII key page. A inserts at the logical cursor and shifts the tail. C-left
moves forward logically (left in a Persian run), C-right moves backward. B or
the delete button removes the preceding logical character; B on an empty name
cancels. Start selects End; A on End validates and calls the ordinary
`Sram_InitSave`. The ZWNJ key has a gap-between-bars icon; space has a bottom
bracket. Full names reject additional insertion instead of overwriting a
character. Cursor motion supports all eight positions plus the insertion end.

Save/load/copy require no layout changes: `z_sram.c` copies the existing eight
bytes, computes the ordinary Save checksum and writes primary and backup.
Actual emulator save/load and natural file-copy validation remain integration
acceptance tasks; host roundtrips do not establish those observations.

Generate assets and source into fresh destinations:

```sh
.venv/bin/python native/persian_name_v1/generate.py \
  --output private/name-v1-atlas-NEW
.venv/bin/python native/persian_name_v1/prepare.py \
  --source-tree private/builds/restored-20261030/zelda-oot-reference \
  --atlas-dir private/name-v1-atlas-NEW --output private/name-v1-hooks-NEW
.venv/bin/python -m unittest discover -s tests -p test_player_name.py -v
.venv/bin/python -m unittest discover -s native/persian_name_v1 -p 'test_*.py' -v
```

`prepare.py` validates exact pristine source hashes and returns/copies patched
file-select sources plus `ootfa_name/` includes. Copy these only into a fresh
build tree. It does not build a ROM and it does not patch `z_message.c`.
Dialogue integration must dispatch tagged names before either stock English
or Japanese `MESSAGE_NAME` conversion/`Font_LoadChar` loop, render the same
contextual run in translated and untranslated messages, and use real ink
bounds when shrinking an atomic NAME reserve. Both decoders exist in the USA
NTSC source. Preserve the original branch for every untagged legacy name.

Current independent checks cover all IDs, malformed padding, byte-exact legacy
dispatch, Unicode policies, 1/8-character names, all ی contexts, mixed runs,
middle insertion/deletion, 3,000 C/Python shape comparisons, 10,000 guarded C
roundtrips under ASan/UBSan, exact I4 readback, and pinned source hooks. Actual
IDO 7.1 compiled both patched file-select sources with original NTSC US flags.
These checks establish source/host behavior, not observed in-game behavior.

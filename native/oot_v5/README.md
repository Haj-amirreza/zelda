# V5 opt-in choices, compact icon baseline and bounded ROM size

Built integration for the reported v0.6 screenshots. **v0.7 has passed actual
ROM/readback/CRC/trim and scoped4MB observations; v0.7 BPS/ZIP are packaged.**
Actual Android/Windows, sword acquisition and full-game/save/audio remain open.
**Preserve the completed build**
SHA256f4190961022cbd1e07f30b54d23a7bdbaa1b0ff857225d9052aefb8a714a7713,
33,882,112bytes. Preserve v0.5/v0.6 and their generated trees. See
`docs/HANDOFF_V07_20261101_FA.md`; E13 representative branch tests passed. E14 is next.

The six-byte wire, original control sequence, page boundaries,
Font/MessageContext/PlayState ABI and8192-byte separate raw buffer are retained.
The compiler opts into two/three-choice pages; it reserves a12px stock cursor
rectangle at localX228 and positions option text inside localwidth220. Original
choiceIndex/order, stick repeat/clamps and actor branches remain stock. A small
ROM table keyed by textId/rawPageStart supplies packed cursorY values. BeginDecode
resets page state; a marker without matching metadata is rejected. The source
adapter adds only guarded cursor placement after stock selection handling.

Compact stock icons can use a2px baseline offset; actual encodedY is drawn while
NAME shrinking uses logicalY=encodedY-offset. All geometry still fits the60px
colored compact region plus4px inset in the original64px box. The12px Vazirmatn
font is preserved. Normal/compact atlas cells that are byte-identical share an
index; original normal indices remain stable. A probe found249cells/31872bytes
instead of497/63616, with no bitmap change.

Host source checks passed16native tests (7stage-integrity,7adapter/metadata and
2strict/ASan/UBSan real-stock-pixel tests) and167main tests. Final pinned fit
selects2057messages/3319pages,138choice pages,195added/0lost versusv0.6;57special
runtime cases remain refused. All selected streams and native tables have also been read back from the actual ROM; scoped actor/choice gameplay is recorded in the handoff.

An opt-in dense style uses the same12px glyphs with63px coloredheight and1px
top inset, still inside the original64px box;13messages need it. Default
compact remains60+4. Only0x507B has a declared source-bound reflow: remove one
duplicated blank NEWLINE in page2, retaining every text/color/event/page token.
Its original sourcehash/token-index mapping and En_Hy actor audit are recorded
by layout_tokens; no other source control changes.44drafts were revised; the
14-message human review packet is untouched.

`build.py` is a resumable independent pipeline copied fromv4 and extended to
read back actual native atlas/bounds/message/choice tables, all selected streams,
other DMA changes/relocations, and a compact ROM prefix. Its selection constants and supported-ids.json now pin the final full fit. It
refuses a different selection/input hash. Do not run it against a prior build tree.

The compressor output remains preserved. `ootfa.rom_padding.trim_oot_rom_padding`
removes only an entirely proven known-pattern tail after the last physical DMA,
preserving CRC and every referenced byte. The compact ROM has a new hash and must
be tested and receive its own BPS. Never trim a delivered artifact in place.

```bash
.venv/bin/python -m unittest discover -s native/oot_v5 -p 'test_*.py' -v
.venv/bin/python -m unittest discover -s tests -v
```

The current defaults have completed generate/build/readback; do not repeat them.
Next: finish scoped three-choice and DekuNo observations, reported item popups
and signs with4MB. `scripts/emulator_check.py --seed-sram` copies a root-created
fixture to a fresh save directory. `scripts/emulator_fixture.py` can trace live
message/choice fields or request an explicitly labeled external scene-entry
fixture. It changes no ROM and is not a controller-only whole-game journey.
All saves, map/ROM/trace/images and fixture data remain private.

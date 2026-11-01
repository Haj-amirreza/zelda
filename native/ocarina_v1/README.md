# Guarded OCARINA header contract, source audit 2026-11-01

This is a read-only audit and a proposed acceptance policy. No OCARINA stream,
compiler opt-in, runtime change, build or emulator result is produced here.
The v0.8 UI candidate is preserved. Root owns subsequent engine integration.

Pinned upstream revision: `14759abf9abb4295de142cdc1452998630ea70fb`.
Run the reproducible audit with:

```sh
.venv/bin/python native/ocarina_v1/audit.py \
  --output private/ocarina-v08-NEW-audit.json
```

The saved first result is
`private/ocarina-v08-source-audit-20261101.json`. It contains exact SHA256 pins
for12 upstream source/header/actor files, seven function bodies, source catalog,
Persian draft and the measured12px font. It also preserves all16 original token
streams privately, verifies each encoded source hash against the catalog/draft,
and measures the translated first row without removing any compiler refusal.
All16 satisfy the proposed bounds. Fifteen have visible headers; `086F` has no
text and can simply remain stock. Maximum measured width is168px using
conservative16px icon reserves; maximum estimated decoded count is47 including
END; maximum estimated raw count is227 including END. These are measurements,
not compiled-stream or execution evidence.

## Exact eligible source shapes

All16 IDs are the contiguous set `0x086D..0x087C`, box type3/position0. Each has
one `OCARINA` immediately followed by `END`, then optional original padding.
Allowed controls are exactly `QUICKTEXT_ENABLE`, `QUICKTEXT_DISABLE`, `SHIFT`,
`COLOR`, `NEWLINE`, `OCARINA`, `END`. Allowed icons are the exact original
per-message A/C/B sequence. There are no inserts, choices, item pictures,
background commands, page breaks, text links, events, waits or sound controls.

| IDs | First row / stock selection |
| --- | --- |
| `086D` | A and C instruction; selected for song playback and MEMORY_GAME |
| `086E` | A/C/B instruction; general checking, recording and hidden free-play paths |
| `086F` | No text, two NEWLINEs; blank staff during spawn playback/recognised-song transitions |
| `0870..0875` | Six warp-song teaching headers; actions02..07 |
| `0876..087B` | Saria/Epona/Lullaby/Sun/Time/Storms teaching headers; actions08..0D |
| `087C` | Same bytes as086E; selected by action0E, named unused in upstream enum |

Every nonempty header is entirely before the first NEWLINE and has three
trailing NEWLINEs. Preserve all original control names/arguments/order and button
identities byte for byte. Empty first text segments in Persian teaching drafts
do not delete their neighboring color controls. Keep English SHIFT bytes in
the stream while positioned Persian glyphs follow the existing RTL shift policy.
Do not remove trailing blank NEWLINEs, synthesize another page or add text to086F.

## Geometry that must be enforced

`Message_StartOcarinaImpl` sets the box to `(34,142,256,64)`.
`z_construct.c` initializes the treble clef rectangle to `(78,166,16,32)`.
`Message_ResetOcarinaNoteState` sets note Y coordinates to
`[189,184,179,174,169]`; `Message_DrawMain` draws16×16 note icons from X98 in18px
steps. Note-drop states only move these notes downward. The music staff artwork
and note/clef textures remain entirely stock.

Use an explicit one-row header profile based on the existing compact12px atlas,
75% stock icons, `compact=1`, top inset4, icon offset at most2, no automatic wrap.
The first-row glyph origin is absoluteY146. All glyphs remain on that first
row; icons may have Y0..2. Require actual colored glyph/icon bounds within
relative `(0,0)..(240,16)` and their existing1px shadow within height17. Thus
the full header ends by absoluteY163, leaving a gap before the clef at166 and
the uppermost note at169. X still uses the native renderer's40px origin.

Retain the four source rows in control processing. Their last three rows are
empty and do not authorize any glyphs there. Generic240×60/64 message fit alone
does not prove OCARINA fit: it would permit text on top of the staff. Reject
multiline visible content, inserts, unsupported source shapes, normal/dense
profile fallbacks or changed debug geometry. Do not squeeze a failed header.

## Decoder, cache and reveal behavior

The stock English decoder copies `MESSAGE_OCARINA` (`0x10`) as one decoded byte,
with zero operands and zero font-cache cells. It continues until END. END's index
becomes `decodedTextLen`; no extra terminator or intermediate END is needed.
Atlas descriptors produce one decoded space placeholder each and consume no
stock cache. A positioned A/C/B descriptor consumes one decoded byte and exactly
one128-byte stock font cell. Therefore only086D uses two stock cells and
086E/087C use three; the other headers use zero. Keep raw8192/decoded200/cache120
limits and the existing ABI unchanged.

Current `OotfaV6_CheckDecode` **rejects0x10** in its final allowed-byte list.
Merely accepting the Python compiler input would abort the page. The needed
change is a dedicated guarded branch: accept0x10 only when the current bound
message has the source-validated OCARINA-header profile, no pending dynamic run,
and the following raw byte is END within the bounded raw length. Consume no
additional decoded/cache/raw operand slots. Keep0x10 rejected for all other
active translated profiles. A source-pinned generated allowlist/flag is clearer
than a global `allow_ocarina=True` that accepts arbitrary messages.

The existing `OotfaV6_QuicktextEnd` already treats0x10 as a stop and skips stock
operands atomically. Verify it remains so. No reveal rewrite is needed:
`Message_DrawText` invokes `Message_HandleOcarina` only when
`i+1 == textDrawPos`. It then returns before END. The handler changes state only
from `MSGMODE_TEXT_DISPLAYING`. Subsequent draws encounter the same terminal
marker but cannot restart the instrument because the mode has changed. B-skip
sets `textDrawPos=decodedTextLen`; with OCARINA immediately before END it still
hits the handler. Force neither `textDrawPos` nor `msgMode` as a workaround.

The minimal guarded implementation can leave `Message_HandleOcarina` completely
unchanged and position only the translated header. It additionally needs the
compiler's source/profile opt-in, the decoder branch above and header-specific
draw bounds. The existing 60px compact bounds are too broad for this profile.
Runtime metadata must distinguish this profile from arbitrary compact dialogue.

## State-machine ownership and exceptions

`Message_HandleOcarina` dispatches by the existing `ocarinaAction`:

- long recording→`SCARECROW_LONG_RECORDING_START`;
- long/spawn playback→stock instrument/playback staff, buffer reset, timer3 and
  corresponding playback state;
- spawn recording→`SCARECROW_SPAWN_RECORDING_START`;
- memory game/frogs→their stock start states;
- actions0/1 or >=CHECK_SARIA→`OCARINA_STARTING`;
- teaching02..0D→`SONG_DEMONSTRATION_STARTING`;
- remaining cases→`SONG_PLAYBACK_STARTING`.

Do not alter these branches, timers, instruments, staff pointers, note buffers,
song checks, acquired items or result modes. `Message_DrawMain` owns actual
recognition, playback failure, falling notes/retry, song demonstration completion,
acquisition, recording, memory and frogs. Preserve all its existing draw/no-draw
decisions. Its A/C note icons are separate parameter_static assets, unrelated
to header button font cells or translated do_action textures.

Important existing special paths in `Message_StartOcarinaImpl`:

- FREE_PLAY and CHECK_NOWARP use hidden box type0x63 and do not draw the header;
- FROGS starts its own mode without the normal text-header path;
- MEMORY_GAME decodes086D immediately, then clears the first48 font-cache cells
  with Japanese space textures. Memory states do not call DRAW_TEXT, so do not
  force the header to appear or “repair” that cache sequence;
- long scarecrow playback also starts directly and clears those48 cells;
- ordinary teaching/playback goes through TEXT_CONTINUING, whose temporary48
  blank cache cells precede the later real decode. Stock icon DMAs during that
  decode restore the actual header icons normally.

The blank086F transition may be opened after a recognised song, then decoded
later by SONG_PLAYED. Preserve its lack of text. Failure may open088B, which is
outside this16-message header profile; keep it and its later retry untouched.
The ordinary later “song played” text is outside this profile as well.

## Concrete acceptance evidence before claiming support

1. Keep the default OCARINA refusal. Add only the exact source-hashed header
   opt-in, testing wrongID/hash/type/control order, visible second row, wrong
   button sequence and missing/duplicated/nonterminal0x10 as refusals.
2. Build all eligible header streams and compare every original control/icon
   against the source; read back their exact bytes. Check decoded/cache/raw
   counts, one-row colored/shadow bounds and shared atlas indices. Preserve all
   existing2057 streams and34 UI labels.
3. C tests must execute the real stock0x10 draw branch/handler, not just a mocked
   state assignment: reveal through QUICKTEXT, ordinary reveal and B-skip;
   prove one transition from TEXT_DISPLAYING, no restart in later modes,
   unchanged decoded/cache counts, and guard refusal in another message.
   Test the direct MEMORY_GAME/hidden/free-play paths without forcing a header.
4. A concrete visible086D scenario is Guru-Guru's adult windmill lesson:
   `EnFu_TeachSong` calls TEACH_STORMS after5035 closes; stock demonstration
   leads to `TEXT_STATE_SONG_DEMO_DONE`; `EnFu_WaitForPlayback` then starts
   PLAYBACK_STORMS, selecting086D. Use a copied SRAM/scene-entry fixture if
   necessary, declare it, and reach the actors using original controls. Do not
   set song-acquisition flags or inject success to fake completion.
5. Observe the Persian A/C header, stock staff/clef, each played note and audible
   instrument; play a wrong sequence and observe failure/drop/retry088B; play
   Song of Storms (A,C-down,C-up,A,C-down,C-up) and observe actual stock success,
   acquisition/story continuation and next actor dialogue. Also test086E B-stop
   in an ordinary checking/recording context. Compare these modes/flags to the
   stock baseline. Fixture arrival or a screenshot of a header alone does not
   establish song completion, sound, save or device compatibility.

Current evidence: source identity and all16 header measurements pass. Guarded
implementation, behavioral C tests, ROM readback and these emulator scenarios
are **unrun**.

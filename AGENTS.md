# Current task: owner reviews dialogue manually
Read docs/HANDOFF_MANUAL_DIALOGUE_REVIEW_FA.md first. Bilingual review ZIP is
already exported from exact alpha3:43Markdown batches,2114IDs/3416pages/11063
segments, current FA + original EN + editable suggestion/note areas; optionalJSON.
Await returned edited files; no ROM changes or re-export needed. English/packet
stays private, never commit it. Preserve controls/IDs/page bindings and only
review returned changes against the saved baseline. Prior build rules below apply.

# Latest user override
Read docs/HANDOFF_V07_FONT_RESTORE_FA.md first. User rejects thick Medium;
restore exact v0.7 Regular12/baseline11/unstrengthened pixels/metrics.244shared
cells verified against real v0.7 ROM. Full2112 fit d4 passed, new native/oot_v10_v07_font
factory BUILT/readback-verified and packaged as alpha3; do not regenerate. Older successful factories stay frozen. No
whole-game QA requested. Save each stage; prior instructions below still apply.

# Continue from the saved milestone

Read **docs/HANDOFF_FONT_CHOICE_20261104_FA.md** first, then the active E17 card
in docs/continuation/tasks.json. Run `python3 scripts/resume.py --check` BEFORE
editing; inspect source drift before refreshing the checkpoint. Do not read the
whole chat, translate the bank again, or repeat finished font comparisons/builds.
Historical details are in docs/continuation/ARCHIVED_AGENT_CONTEXT_20261104.md
and linked handoffs; read those only for a relevant unresolved issue.

## Current result and user scope

v9-a2 is built and packaged: patches/ootfa-cluster-v0.8-alpha2.zip. All2112
messages use unscaled Vazirmatn Medium500 native12px/gamma0.75; no11px fallback.
200cells25600B,3414pages143choices.26related host/native tests and125targeted
measurements passed; ROM/streams/UI/native tables/CRC/BPS/ZIP readback passed.
ROM e571025d...b7447a; ZIP477cc7b2...895b (full hashes in manifest/handoff).
Latest user restricted tests to problematic-text DIMENSIONS, not full-game QA.
No new emulator runs in this stage. User dropped Yekan Boom; do not pursue it.
Next: scoped device feedback on A02s/M64Plus FZ and any specifically reported
issue. New Android/Windows, full playthrough and human language acceptance are
unrun. Zelda face/FZ default plugin is unresolved, not a proven ROM patch fix.
A-Decide/B-Cancel remains English. PAL native50Hz must be preserved, USA60Hz too;
never convert PAL to USA to claim multi-region support. Only USA1.0 patch exists.

## Mandatory implementation and preservation rules

- Push ONLY `HEAD:codex/ootfa-progress`, never main. Source/docs/Persian drafts,
  licensed fonts and patch-only packets may be committed. ROMs, extracted
  English/assets, screenshots/user images, SRAM and toolchains stay in private/.
  Private backups are LOCAL, not Drive uploads. Never store signed download
  tokens or credentials in files/receipts. Private GitHub URLs need login;
  signed download URLs expire. No Drive tools were available in this stage.
- Successful factories native/oot_v7, oot_v8_font and oot_v9_font_choice and
  historical outputs are frozen; use a separately versioned factory/output
  for further changes. Do not weaken pins, input/hash/byte/ABI guards to reuse
  old objects or builds. The v8 first-font ROM has a known indicator overlap;
  never package it. The v9 runtime preserves v8a2 icon/end-marker fixes.
- Original zeldaret/oot source pin14759abf9abb4295de142cdc1452998630ea70fb and
  pristine private/builds/restored-20261030/zelda-oot-reference stay untouched.
  USA1.0 uses VERSION=ntsc-1.0 REGION=US COMPARE=0 with original IDO/flags.
  v9's tree prefix oot-v6a2-cluster-v7- is intentional for frozen extras guards.
  Host converters must be portable x86-64; old restored native-march binaries
  SIGILL. Never reuse incompatible objects. Check real free space before clone.
- User requires helper terminology/voices: translation-policy/helper-cb61ded3/
  README, glossary and per-character JSON are authoritative.20voices approved,
  61global drafts, humanapproved dialogue0. Great Deku Tree optionA wins over
  obsolete summaries. Preserve source meaning, names, prices/counts, controls,
  page/event/choice boundaries, inserts and character context. Do not invent
  approval, strip combining marks or silently shrink the whole font. Fontv5,
  shapingv3 and wirev4 retain bounds. Optional imported third-party QoL needs
  specific user approval; none was imported. Routine reported bug fixes and
  reversible verification are already authorized.
- Keep passed/failed/unrun separate. An offline fit/readback, Linux title or
  injected scene never proves Android/Windows/save/audio/full-playthrough.
  Run only checks appropriate to an actual new change or unresolved failure.
  Use local scripts and small exception batches to save tokens; don't spawn
  workers without an explicit applicable request, or have two writers/file.

## Save every milestone

Update task card/runbook/PROGRESS/state, run `.venv/bin/python scripts/checkpoint.py`
and `python3 scripts/resume.py --check`, commit/push the authorized ref, verify
remote SHA, then bundle and receipt under private/checkpoints/<milestone>.
CURRENT_FA.md/snapshot.json are generated; never hand-edit. Back up unique
private data with verified manifests before eviction; byte-identical copies
may be evicted after proof. Never depend on live process/conversation memory.

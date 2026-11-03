# Continuing this project

**CRITICAL latest:** read `docs/HANDOFF_V08_BOOT_BLOCKER_20261103_FA.md` first.
The first v0.8/nativev6 ROM bf425db2… passed build/readback but faults from measured
heap exhaustion in Epona Skin_Init before the title. Do not package/deliver it.
Nintendo60 is observed; early "zero VI ever" wording was corrected. Preserve
native/oot_v6 and persian_name_v1 as failed-attempt evidence. New work is isolated
native/oot_v6a2 + persian_name_v2: lazy font DMA from appended uncompressed bank,
stock cache use, one FileChoose atlas. It is not yet built. Original font prefix
is17792bytes/139cells, not18432/144; atlas follows at0x4580 with no padding.
Active Q10 diagnoses/accepts this memory fix, then actual name/save/UI/time/music.
User chose true USA60/PAL50 preservation; independent PAL baseline is underway.


New user request is being implemented in **v0.8 WIP / nativev6**. Read
`docs/UPGRADE_V08_FA.md` and `docs/FEEDBACK_V07_TIME_OCARINA_FA.md` first.
The latest delivered sample remains immutable v0.7 below; no v0.8 ROM/BPS exists.
Current task U13 is integrating the saved Persian keyboard/name codec into both
dialogue decoders/drawers. UI/title/font sources and private candidates are saved;
numeric/OCARINA runtime and full-corpus fit passed host checks:2112messages,
3414pages,55added/0lost. Only two zero-text BACKGROUND messages stay stock.
197main/26v6/6name/9title tests passed without skip; build pins are now fixed.
Next is independent v6 generation/build/readback and real gameplay/save tests.
A newly reported Zelda black-face issue is under separate data/upstream/A-B audit;
no unverified graphics changes or optional third-party features are merged.
The user confirmed the new TIME/OCARINA screenshots came from v0.7. Preserve the
per-message fallback pattern and evidence, not just individual quoted phrases.

Latest build is **v0.7 / nativev5**,2057messages/3319pages+34UIlabels,138choice
pages,33,882,112bytes, SHA256
`f4190961022cbd1e07f30b54d23a7bdbaa1b0ff857225d9052aefb8a714a7713`.
All selected streams/native tables/UI/relocations and compact-prefix CRC passed.
Read `docs/HANDOFF_V07_20261101_FA.md`, `docs/NEXT_V08_FA.md` and active task E14.
Versioned v0.7 BPS/ZIP and Persian guide are packaged; independent application
reproduces this exact ROM. Linux/Rice4MB observed opening/NAME, both house1035
branches, all three1038 branches, shop0083/0089/006B both branches, actual shield
004C acquisition, Deku1016 Yes/No and sign0338. Tests used explicit scene-entry
fixtures and some initial player placement; this is not a natural full journey.
Sword00A4 is installed/read back but actual acquisition remains unobserved:
six test-placement attempts failed to reach the chest. Keep those failures honest.
57 special-runtime messages, most UI/image actions, Persian keyboard, full review,
save/audio/playthrough and actual v0.7 Android/Windows tests remain. E13 is complete
for its representative branch tests. Do not regenerate this completed build.
The user allows a smaller/bolder/custom font if helpful; current12px fits tested
cases and stays unchanged. All samples below are historical, originals immutable.

Historical sample **v0.6**:1862messages/2958pages+34labels,40MiB, SHA256
`b744f29da3a34a3532fb2787e9a95a31ea0fc42432731c34e6d404d7f6d2051b`.
Read `docs/HANDOFF_V06_20261101_FA.md` first. All selected streams/UI and
unrelated relocations were read back; CRC and independentBPS apply passed.
137main+12nativev4 tests passed. All10pages of109A (including4rows), old
1099/1095K/colors/1000 and Linkhousegameplay were observed onLinux/Rice4MB.
v0.6Android/Windows, naturalMido/item cases, audio/fullgame/save remain unrun.
ActiveQ10 continues those natural scenarios; **do not regenerate this completed
sample**. Publicpatch/ZIP/guide v0.6 are saved. Prior v0.5 below is historical.
Actual approved atlas was12px, not14:14was the generator upperbound. Preserve
byte-exact old atlas/1319wires.252messages and mostUI/Persian keyboard remain.


Historical v0.5 sample:1319messages/1706pages+34RAQMlabels, SHA256
`26090e79e419e5782604755fe652abc09895b35f5a3b2f922e3a2a2d0a6787f6`.
Read `docs/SAMPLE_20261030_BUILD_FA.md` and the task registry for current status;
the v1/v2 paragraphs below describe preserved historical checkpoints. Natural
Linux/Rice4MB opening/options plus copied-SRAM f/T/8W NAME cases were observed.
User now reports limited Android success on Samsung GalaxyA02s/M64PlusFZ
(latest available version, exact numbers/build hash unspecified). ActualWindows,
audio, full save/playthrough and all message/UI states remain unrun. Public v0.5 BPS and patch-only ZIP reconstruct this sample from
originalUSA1.0; no full ROM is in Git. Do not regenerate this completed sample
unless a concrete change requires it; continue the active task instead.

Read `docs/PROGRESS_FA.md` and `PROJECT_STATE.json` before doing any work. The
current feature plan is `docs/EXECUTION_PLAN_FA.md`; historical roadmap counts
must not override the current state. Record intermediate implementation source
before long builds; bytecode and generated reports do not replace saved source.
At every resume, read `docs/continuation/README_FA.md` and the active task's
section runbook, then run `python3 scripts/resume.py --check`. Update the relevant
task card in `docs/continuation/tasks.json`, its section instructions and
`docs/PROGRESS_FA.md` after every meaningful substep. The registry's active card
is authoritative for the operational next action; checkpoint.py copies it into
PROJECT_STATE and regenerates CURRENT_FA.md/snapshot.json. Do not edit generated
summaries by hand or reapply completed work. Interrupted/failed work must also
have a saved next action and explicit evidence status before ending the session.
The user explicitly requests durable checkpoints after each meaningful milestone.
Run `.venv/bin/python scripts/checkpoint.py` to refresh artifact hashes and
translation coverage; update the progress document's exact next step as well.
Do not depend on conversation history or a live background process for state.

The goal is a complete Persian translation of original N64 Ocarina of Time,
with fluent Persian, familiar names, Vazirmatn-derived glyphs and a native RTL
renderer. The v1 ROM is a **limited opening proof**, not a full release. A
separate v2 ROM changes only0x1095 and has both pages with saved K/colors
observed in-game. Preserve both; their patches do not stack. Full2114message
draft coverage and356UIlabel drafts do not mean they are all inside a ROM.
The later supported-bank ROM contains1089messages/1398pages; every stream was
read back from actual ROM. Six pages across0x1095/0x1096/0x1000 were observed
with4MB on Linux/Rice. Remaining1025messages and menus stay original in that ROM.
The later UI ROM preserves that1089bank and adds29safe simple labels. File-select
and Name/Confirm were observed with4MB on Linux/Rice; most UI and the keyboard
remain original. Read native_ui validation scope before broadening any claim.
The user's actual targets are **Android / M64Plus FZ** and **Windows /
Project64 or Mupen64Plus**. Deliver one standard `.z64` where compatible; do
not infer actual Android/Windows validation from Linux runs. The user wants the ROM
download link later, not immediately, and requests that every stage be saved.
Do not call Linux Mupen64Plus/Rice testing an actual M64Plus FZ test.
Do not equate compilation, checksum verification, or title-screen boot with
in-game Persian validation or full playthrough compatibility.

User-supplied originals are in ignored `private/`. Never change them. Keep ROMs,
extracted original dialogue/assets, emulator saves/screenshots and toolchain
archives out of Git. Original project code, Persian drafts, build helpers and
metadata can be committed locally. Do not push or share Drive contents.

The baseline source is pinned zeldaret/oot commit
`14759abf9abb4295de142cdc1452998630ea70fb`. Retail US1.0 requires **both**
`VERSION=ntsc-1.0 REGION=US`. Use existing checkout/builds; no worktree is needed.
Baseline matching and recompression already passed byte-for-byte. Preserve it.
Mod builds used unchanged original compiler flags with `COMPARE=0`; this only
disables the pristine expected-ROM comparison for intentionally modified code,
and never disables package/checksum/TLS verification. Do not reuse object files
after changing global compiler flags without rebuilding affected targets.

The proof adapter generator validates the exact upstream source hash and rejects
unsupported dynamic/choice/icon pages. Do not silently broaden its claims.
Translation drafts preserve the original control-token skeleton, and all are
still drafts awaiting linguistic and in-game layout review.

Validate meaningful changes using Python unittest discovery, strict C99 renderer
tests and, for actual game changes, the local Mupen64Plus/Rice harness plus visual
inspection. Glide capture returned black frames and was rejected; do not claim
it passed. Maintain passed/failed/unrun distinctions in the checkpoint.

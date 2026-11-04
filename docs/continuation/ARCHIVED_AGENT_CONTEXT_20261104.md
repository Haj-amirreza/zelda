# Continuing this project

Read **docs/HANDOFF_FONT_CHOICE_20261104_FA.md first**. It supersedes older
font-quality build/playthrough instructions. Latest user scope: compare only
problematic long-text dimensions, no whole-game/emulator QA. Save each milestone
and optimize token use with local tools and focused exception review.

E17 chose unmodified Vazirmatn Medium500 native12px/gamma0.75; new v5 logical
HB/FT raster, stream_v6 centered choice arrows and one source-bound visual reflow.
Fresh fit c3:2112messages/3414pages/143choices, allMedium12, no11pxfallback;
200cells25600B, row200B[-2,0], stock A/B/C exact. SHA2e3cf051...350a1c7.
Native v9-a2 is BUILT/PACKAGED as v0.8-alpha2; factory native/oot_v9_font_choice is frozen. Do not regenerate it. Runtime identical
v8a2 retains OCARINA resident sprites and end-marker fix. Oldfont a1 is known
to occlude marker and must not be packaged. User dropped Yekan Boom; do not research it further or substitute Yekan Bakh. No new emulator runs since the narrower user request. Read latest final section: ROM e571025d...b7447a; ZIP477cc7b2...895b. Next is focused device feedback, not repeat translation/build/playthrough.

Run `python3 scripts/resume.py --check` before work; inspect source drift before
refreshing snapshots. Then PROJECT_STATE/tasksE17 and the latest handoff section.

Latest milestone: complete2114draft bank imported from ootfa-translation@bad2c83;
no need to repeat1989translations. New pinned bank/provenance under
translations/cluster-bank-20261103, old125drafts and frozen translations/fa retained.
Active E16 implements cluster shaping/font/stream/native-row identity then full fit;
user authorized two workers and engine changes. Full host-fit2112/2114 with11px,3414pages/143choices; only2emptyBACKGROUND refused.
NEW v7-a3 ROM built/CRC/readback and4MB title+coldPersianSlot2+opening observed;
patches/ootfa-cluster-v0.8-alpha1.zip is now latest packaged sample (USA1.0 only).
ROM33882112B SHA dab93bfda322f99bc3bad05e37db3a324ec99f6f10e6e304533db94d4a4a01d9.
221main+12extras tests passed using portable stock converter; BPS exact/wrongsource passed.
Next independent atlas compaction197/324used=16256Bpotential; never alteralpha1 builds.
New native/oot_v7 prepare/build/fit-pins are FROZEN after this successful build;
follow the final handoff, not its historical pre-build instructions.
Actual output/nextcommands in new handoff. Never strip
combining marks, increase ABI/cache limits or weaken old build guards to claim fit.

Latest user steering: retranslate everything from the actual ootfa-helper
terminology/character-voice policies. The exact reference is vendored under
translation-policy/helper-cb61ded3/ (head cb61ded3cafe9784c5122bc0a3f21c37a42ecf88).
Read its README and authoritative JSON, not stale source summaries. Approved
per-character choices beat assistant recommendations; Great Deku Tree=A. There
are20approved voices and61global-policy drafts; do not invent approval. Preserve
meaning, source/control/choice/dynamic boundaries and character context. Style
examples are not actual game dialogue. This direct user instruction authorizes
main-project translation despite old helper-only documentation restrictions.

New rewrites go in translations/helper-retranslation-20261103/, separate from
frozen translations/fa. Run scripts/check_helper_retranslation.py after checking
the saved progress. It checks structure/provenance, not meaning or voice quality.
L13 full draft bank is complete but human/context review remains;356UIlabels need separate review.
Keep draft status and per-message review notes. Rewriting a draft invalidates old
fit/build snapshots: produce a fresh fit and independent versioned build later.
Never rewrite old ROMs/patches or weaken snapshot/hash guards to reuse them.

New native a2 ROM IS BUILT: private/ootfa-v6-sample-20261103-a2.z64,
33882112bytes, SHA256 fec4c53b21698bf7fe2fc967defbbd0c1ee0b59383bfe667ac995bd430b3a9e2,
CRC6105 2DB8B4DA/A948AD83. Readback2112messages/3414pages,143choicepages,
286newUItextures/title/name passed. Do not regenerate this completed build.
4MB Linux/Rice title boot observed. A single name run entered connected ظک,
saved exactf02a680000000000 in slot2+backup with all6checksums valid. Intended
علی schedule failed timing. Cold reopen/copy/dialogue NAME/progress save, real
clock/music/UI scenarios, Android/Windows and full game remain unrun.
Bottom file-select A-Decide/B-Cancel remains English; opening gray/blue artifact
needs controlled comparison. The plain a2 candidate was never packaged; the
new helper-bank v0.8-alpha1 packet described above is now ready.
Historical v0.7/a2 snapshots remain immutable. Latest packaged sample is now
v0.8-alpha1 with the full helper draft bank; human/device/fullgame gates remain open.

First v08 bf425db2... is FAILED: measured Epona Skin_Init NULLmalloc564B, arena
173584/free0 vs v07 arena211472/free29040. Preserve native/oot_v6/namev1/titlev1,
failed ROM and partial20261102-a2 tree. New sources native/oot_v6a2/namev2/titlev2
fix resident name atlas and unused title Font. Original font prefix17792B/139cells,
not18432/144; appended atlas24064B, no padding. Title actor retail58136→400B,
not416DEBUGguess. Current working tree is private/builds/oot-v6a2-sample-20261103.
Hostchecks30nativea2/10titlev2/5namev2 passed;197main unchanged lastpass.
Historical source/build/failure details remain in the handoffs and Git history.

User wants native N64 Persian/RTL/Vazirmatn, Android GalaxyA02s/M64PlusFZ and
NothingPhone3a plus Windows Project64/Mupen. Never equate Linux/title/readback
with real Android/Windows/save/audio/playthrough acceptance. Screenshot English
v07 families: TIME entire-message fallback;5078starving,71B1stone,0205/0206ghost,
5067graveyard; OCARINA086D..087C, Returnaction03/Next16. They are installed/read
back in a2, not yet observed in those scenes. Empty0300/088B have no text.

Zelda meeting uses En_Zl4/object_zl4; base/v07 assets exact+639relocations and
Rice4MB courtyard A/B normal. FZdefault plugin unknown; upstreamissue907 is a
match, not a proven patch fix. Optional third-party QoL needs specific user
approval per their instruction; none imported. Reported bug investigation/fixes
and reversible verification are already authorized. Region policy is native
USA60/PAL50 preservation, never PAL→USAconversion. PAL1.1 pristine matched;
foundation2091bindings/23controlrefusals/5wordingreviews/9hosttests, no PersianPALROM.

Originalsource zeldaret/oot pin14759abf9abb4295de142cdc1452998630ea70fb.
RetailUS1.0 needs VERSION=ntsc-1.0 REGION=US; originalcompilerflags/IDO preserved,
COMPARE=0 for intentional mods. Never reuse incompatible objects acrossflags.
Validate actual changes with appropriate existing Python/C99/sanitizer/readback
checks and visually inspect claimed screenshots. Keep passed/failed/unrun distinct.
No need to repeat completed checks without a related change or unresolvedfailure.

Save partial implementation source before long builds. After each milestone:
update task card/runbook/PROGRESS, run checkpoint.py and resume.py --check,
commit/push HEAD:codex/ootfa-progress, verify remote SHA, then save bundle/push
receipt under private/checkpoints/<milestone>. Never push main. No parallel
writer per file; originals and old outputs immutable. No secrets in Git.

User originals, ROMs, extracted English/assets, toolchains, SRAM/screenshots
remain in ignored private/. Private backups are verified LOCAL archives, not
Drive/GitHub uploads. Public Git may contain original project code, Persian
drafts, user policy docs, metadata and patch-only packets. Never depend on a
live process/conversation history for continuation. CURRENT_FA.md/snapshot.json
are generated by checkpoint.py and must not be hand-edited.

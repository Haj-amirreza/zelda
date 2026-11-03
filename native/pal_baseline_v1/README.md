Original helper for a pristine **PAL 1.1 / EU / 50Hz** baseline at the project’s
pinned zeldaret revision. It does not port the Persian runtime or convert PAL to
USA. User ROMs, extracted assets, logs and built ROMs stay in ignored `private/`.

Run stages from `/workspace/zelda` in order:

```bash
.venv/bin/python native/pal_baseline_v1/build.py --stage prepare
.venv/bin/python native/pal_baseline_v1/build.py --stage setup
.venv/bin/python native/pal_baseline_v1/build.py --stage rom
.venv/bin/python native/pal_baseline_v1/build.py --stage compress
.venv/bin/python native/pal_baseline_v1/build.py --stage verify
```

The fresh clone uses `--no-hardlinks`. Existing verified compiler archives are
copied; compiler extraction and all host tools are built locally. The existing
pristine-build virtualenv is the sole reuse symlink. The setup skips the phony
`venv` update recipe and disables bytecode writes; pip is never run. Game flags
remain matching IDO defaults with explicit `COMPARE=1`, `NON_MATCHING=0`,
`VERSION=pal-1.1`, `REGION=EU`, `N_THREADS=2`, and at most `-j2`.

Each command records its start/result and log hashes in
`private/reviews/pal11-baseline-20261102/record.json`; present blockers are recorded
without treating an incomplete command as a match. Existing originals, pristine
source and its US baseline are hashed and checked before/after each stage.

Completed 2026-11-03: both original MD5 checks passed. The compressed output is
byte-identical to the existing 32MiB PAL1.1 original, SHA256
`74f9266fd7fa23cc700b5b46a21fbe99cdc6ea10438bc4b48eeb625763b8611c`.
This is a pristine regional baseline; no Persian port or PAL emulator validation
is included.

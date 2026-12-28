#!/usr/bin/env bash
# NEGATIVE CORPUS — code that MUST NOT be flagged.
#
# A detector that has only ever been shown its positives has an unmeasured false-positive
# rate, and "none noticed yet" is not a measurement. Every case below is a real shape from
# working shell that discards output or deletes files WITHOUT giving hearsay, and hearsay
# must stay silent on all of them.
#
# The first four are not invented: they are the false positives hearsay produced on its
# first real run, triaged by hand. They are the seed of this file and the specification
# for v1.

# ── N1. A PROBE. Failure has exactly one meaning, so nothing diagnostic is lost. ─────────
if ! command -v zig >/dev/null 2>&1; then
    echo "zig not installed"
    exit 2
fi

# ── N2. A PREDICATE on content already in hand. No stream is discarded. ──────────────────
if ! grep -q "pub fn main" "$main" 2>/dev/null; then
    echo "NOMAIN $name"
    return
fi

# ── N3. AN EVIDENCE RESCUE before the shred. The verdict sits next to `rm -rf`, but the
#        diagnostic was copied out first, so nothing is lost. hearsay v0 FLAGS THIS and
#        should not: it sees verdict-adjacent-to-shred without seeing the rescue.
run_thing >/dev/null 2>"$wdir/err.txt"
if [ $? -ne 0 ]; then
    cp "$wdir/err.txt" "$OUT/evidence/$name.err"
    echo "FAILED $name"; rm -rf "$wdir"; return
fi

# ── N4. A DEFENSIVE discard on HOUSEKEEPING inside a verdict block. The `2>/dev/null`
#        belongs to `cp`, not to the command being classified. hearsay v0 MIS-ATTRIBUTES
#        it to the classified command.
build_thing "$src" 2>"$berr" || {
    mkdir -p "$OUT/evidence" 2>/dev/null
    cp "$berr" "$OUT/evidence/$name.err" 2>/dev/null
    echo "BUILD_FAILED $name"
    return
}

# ── N5. Discard with NO classification. Output is noise; nothing is asserted about why. ──
tidy_up >/dev/null 2>&1
rm -rf "$scratch"

# ── N6. A retry loop that KEEPS the last error and reports it. ───────────────────────────
attempt=0
while [ $attempt -lt 3 ]; do
    do_work 2>"$errfile" && break
    attempt=$((attempt + 1))
done
if [ $attempt -eq 3 ]; then
    echo "GAVE_UP after 3 tries:"
    cat "$errfile"
fi

# ── N7. stdout discarded, stderr KEPT. The diagnostic stream survives. ──────────────────
compile_it "$f" >/dev/null 2>"$log" || { echo "CFAIL $f"; cat "$log"; return; }

# ── N8. A verdict with no discard anywhere near it. ─────────────────────────────────────
if [ "$count" -eq 0 ]; then
    echo "EMPTY $name"
    return
fi

# ── N9. A PREDICATE VERDICT that deletes a directory which DOES hold a diagnostic -- but
#        one written by a different, SUCCESSFUL command. This is N2 after the evidence fix
#        landed upstream: `emit.err` is really there, so a naive "did this directory ever
#        hold evidence?" test passes and the finding looks sound. It is not. NOMAIN rests
#        on a grep over a file in hand, not on anything that failed.
#
#        COPIED VERBATIM from tools/full_sweep.sh:73-82, spacing included, because the
#        first draft of this case was COMPRESSED and did not reproduce the bug: with the
#        `cp` three lines above instead of five, an unrelated guard (RESCUE's backward
#        window) suppressed the finding and the case passed against the very version it
#        was written to catch. A negative case that cannot go red proves nothing.
local eerr="$wdir/emit.err"
if ! timeout 40 "$ZEBRA" --emit-zig "$REPO/$rel" --output-dir "$wdir" >/dev/null 2>"$eerr"; then
  mkdir -p "$OUT/evidence" 2>/dev/null
  cp "$eerr" "$OUT/evidence/$name.emit.err" 2>/dev/null
  echo "EMITFAIL $name"; rm -rf "$wdir"; return
fi
local main="$wdir/$name.zig"
if [ ! -f "$main" ] || ! grep -q "pub fn main" "$main"; then
  echo "NOMAIN $name"; rm -rf "$wdir"; return
fi

#!/usr/bin/env bash
# hearsay's own gate. Compares SETS, never counts.
#
# The count is what fooled its author: 11 -> 8 read as "three true positives lost" when it
# was three false positives removed. A count cannot tell you WHICH, so it cannot tell you
# whether a drop is a win or a loss -- and the reassuring reading of an unexplained drop is
# always available. A set diff names the lines and the direction.
set -u
cd "$(dirname "$0")/.."
PY="${PY:-python3}"   # override for a specific interpreter: PY=/path/to/python bash tests/check.sh
rc=0

# LEG 0 -- THE COORDINATES MUST STILL REFER. expected.txt pins LINE NUMBERS in the corpus,
# and the corpus files are executable scripts sitting in a working tree. Edit one comment
# and every entry shifts: the tool is unchanged and the gate reports mass recall loss. The
# other direction is worse -- a shift that lands a REJECTED site on an expected slot reads
# as PASS. The corpus is frozen source extracted from a pre-fix commit, so freezing it is
# not a restriction; leaving that freeze as an assumption rather than a check is.
if ! sha256sum -c tests/corpus.sha256 >/dev/null 2>&1; then
  echo "REFUSE  corpus/ has changed; the line numbers in tests/expected.txt no longer refer."
  echo "        Re-triage the findings against the rules, then re-pin: sha256sum corpus/*.sh > tests/corpus.sha256"
  sha256sum -c tests/corpus.sha256 2>&1 | grep -v ': OK$' | sed 's/^/        /'
  exit 2
fi

norm() { sed -n 's|^ *\(H[12]\)  corpus/\([^ ]*\)$|\1 \2|p'; }

$PY src/hearsay.py corpus/ 2>/dev/null | norm | sort > /tmp/hs_actual.txt
grep -E '^H[12] ' tests/expected.txt | awk '{print $1, $2}' | sort > /tmp/hs_expect.txt

missing=$(comm -23 /tmp/hs_expect.txt /tmp/hs_actual.txt)
extra=$(comm -13 /tmp/hs_expect.txt /tmp/hs_actual.txt)

if [ -n "$missing" ]; then
  echo "FAIL  recall lost -- these are in tests/expected.txt and were NOT found:"
  echo "$missing" | sed 's/^/        /'
  rc=1
fi
if [ -n "$extra" ]; then
  echo "FAIL  precision lost -- found, but not in tests/expected.txt."
  echo "      Triage each against the RULE, then either fix the tool or justify the line."
  echo "      Check the REJECTED block first: these three are known-innocent."
  echo "$extra" | sed 's/^/        /'
  rc=1
fi
[ $rc -eq 0 ] && echo "PASS  corpus: $(wc -l < /tmp/hs_expect.txt | tr -d ' ') expected findings, exact set match"

# The negative corpus must stay silent. A detector shown only its positives has an
# UNMEASURED false-positive rate, and "none noticed yet" is not a measurement.
n=$($PY src/hearsay.py tests/negative_corpus.sh 2>/dev/null | grep -cE '^  H' )
if [ "$n" -ne 0 ]; then
  echo "FAIL  negative corpus: $n finding(s); every case there is working code that must not be flagged"
  $PY src/hearsay.py tests/negative_corpus.sh 2>/dev/null | grep -E '^  H'
  rc=1
else
  echo "PASS  negative corpus: silent on all $(grep -c "^# ── N" tests/negative_corpus.sh) innocent shapes"
fi

# ...AND SILENT ONE AT A TIME. scan_shell reaches ACROSS cases: RESCUE looks 4 lines back
# and the H2 evidence test 25, neither respecting a case boundary any more than a branch
# boundary. So a case can be silenced by whatever its NEIGHBOUR happens to end with, and a
# clean whole-file run is partly an adjacency artifact. N9's first draft was suppressed
# exactly this way. Scanning each case alone is the measurement that separates "innocent"
# from "standing next to something innocent".
split=$(mktemp -d); trap 'rm -rf "$split"' EXIT
awk -v d="$split" '/^# ── N[0-9]/{n++} n{print > (d "/n" n ".sh")}' tests/negative_corpus.sh
iso=$($PY src/hearsay.py "$split" 2>/dev/null | grep -cE '^  H')
ncases=$(ls "$split" | wc -l | tr -d ' ')
if [ "$iso" -ne 0 ]; then
  echo "FAIL  negative corpus in ISOLATION: $iso finding(s) across $ncases case(s)."
  echo "      A case that is silent only beside its neighbour is not a tested case."
  $PY src/hearsay.py "$split" 2>/dev/null | grep -E '^  H'
  rc=1
else
  echo "PASS  negative corpus in isolation: $ncases cases scanned alone, silent"
fi

# CONTROL. If the tool has stopped detecting altogether, both checks above still pass
# vacuously on an empty corpus. Prove it can still fire.
c=$($PY src/hearsay.py corpus/before_full_sweep.sh 2>/dev/null | grep -cE '^  H')
if [ "$c" -eq 0 ]; then
  echo "REFUSE  control failed: the known-guilty full_sweep corpus produced NO finding."
  echo "        A checker that has stopped checking must not look like a checker that found nothing."
  exit 2
fi
exit $rc

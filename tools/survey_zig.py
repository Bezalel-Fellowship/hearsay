#!/usr/bin/env python3
"""Survey Zig `catch` sites: what call failed, and what the failure produces.

WHY THIS IS NOT A REGEX. The obvious `[A-Za-z_.]+\\([^()]*\\)? *catch \\{\\}` cannot cross a
nested paren, so on real Zig it silently classifies 63 of 91 sites and reports a tidy
bucket table for the subset it managed. That is the failure this repository exists to name:
not an error, a confident partial answer that reads as complete. It was caught by the
buckets not summing to the total, which is why RECONCILIATION IS A REFUSAL here rather than
a note -- every occurrence found must also be classified, or the survey does not report.

The fallback taxonomy is the point. `catch` is not one thing:

  DISCARD      `catch {}`            the failure produces nothing and says nothing
  DEGRADE      `catch "assert failed"`  a worse but still TRUE answer -- legitimate
  FABRICATE    `catch ""` / `catch 0`   a failure that yields a value indistinguishable
                                        from a real one, on a path that feeds a decision
  REFUSE       `catch @panic(...)` / `catch unreachable` / `catch return ...`
  HANDLE       `catch |e| ...`       the error is bound and something is done with it

Only FABRICATE is inherently suspect, and only when the value flows into a comparison or a
branch -- which is why this tool SURVEYS and does not judge. Judgement needs the triage
that a survey makes possible.
"""
import io
import os
import re
import sys

IDENT_TAIL = re.compile(r'[A-Za-z_][A-Za-z0-9_.]*$')


def strip_noise(src):
    """Blank out line comments and string/char literal CONTENTS, preserving offsets.

    Offsets must be preserved because every position this tool reports is a coordinate into
    the original file. Replacing rather than deleting is what keeps them referring.
    """
    out = list(src)
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            while i < n and src[i] != '\n':
                out[i] = ' '
                i += 1
        elif c == '\\' and i + 1 < n and src[i + 1] == '\\':      # Zig multiline string
            while i < n and src[i] != '\n':
                out[i] = ' '
                i += 1
        elif c in '"\'':
            q, i = c, i + 1
            while i < n and src[i] != q:
                if src[i] == '\\':
                    out[i] = ' '
                    i += 1
                if i < n:
                    out[i] = ' '
                    i += 1
            i += 1
        else:
            i += 1
    return ''.join(out)


def call_before(src, pos):
    """The call expression ending at `pos` (exclusive). Walks the parens, so nesting is fine."""
    j = pos - 1
    while j >= 0 and src[j].isspace():
        j -= 1
    if j < 0 or src[j] != ')':
        m = IDENT_TAIL.search(src[:j + 1])
        return (m.group(0) if m else '<expr>'), j
    depth, j = 1, j - 1
    while j >= 0 and depth:
        if src[j] == ')':
            depth += 1
        elif src[j] == '(':
            depth -= 1
        j -= 1
    m = IDENT_TAIL.search(src[:j + 1])
    return (m.group(0) if m else '<expr>'), j


def classify_fallback(src, pos):
    """What does the failure PRODUCE? Returns (kind, text)."""
    m = re.match(r'\s*(\|[^|]*\|)?\s*(.*)', src[pos:pos + 120], re.S)
    bound, rest = m.group(1), m.group(2).lstrip()
    if bound:
        return 'HANDLE', bound
    if rest.startswith('{}'):
        return 'DISCARD', '{}'
    for kw in ('@panic', 'unreachable', 'return', 'break', 'continue', '@compileError'):
        if rest.startswith(kw):
            return 'REFUSE', kw
    if rest.startswith('{'):
        return 'HANDLE', '{ ... }'
    lit = re.match(r'("(?:[^"\\]|\\.)*"|-?\d[\w.]*|null|true|false)', rest)
    if lit:
        v = lit.group(1)
        empty = v in ('""', '0', 'null', 'false')
        return ('FABRICATE' if empty else 'DEGRADE'), v
    # An EMPTY AGGREGATE is the same fabrication as `""`, just harder to grep for: a
    # failed allocation becomes a slice the caller reads as "there were no elements".
    agg = re.match(r'(&?\.\{\s*\}|\.empty\b)', rest)
    if agg:
        return 'FABRICATE', agg.group(1)
    # A NAMED FALLBACK is a different animal and usually legitimate -- `parseInt(s) catch
    # default_port` is the documented contract of a parse-with-default, not a lie. It still
    # needs triage (the default must be distinguishable from a real result), so it gets its
    # own bucket rather than being folded into either neighbour.
    ident = re.match(r'([A-Za-z_][A-Za-z0-9_.]*)', rest)
    if ident:
        return 'DEFAULT', ident.group(1)
    return 'OTHER', rest[:40]


def survey(path):
    raw = io.open(path, encoding='utf-8', errors='replace').read()
    src = strip_noise(raw)
    rows, total = [], 0
    for m in re.finditer(r'\bcatch\b', src):
        total += 1
        callee, _ = call_before(src, m.start())
        kind, text = classify_fallback(src, m.end())
        rows.append((raw[:m.start()].count('\n') + 1, callee.split('.')[-1], kind, text))
    return rows, total


def main():
    paths = []
    for p in sys.argv[1:]:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                paths += [os.path.join(root, n) for n in names if n.endswith('.zig')]
        elif os.path.isfile(p):
            paths.append(p)
    if not paths:
        print('survey_zig: REFUSING -- no .zig files given', file=sys.stderr)
        return 2

    allrows, alltotal = [], 0
    for p in paths:
        rows, total = survey(p)
        allrows += [(p,) + r for r in rows]
        alltotal += total

    # RECONCILIATION AS A REFUSAL. A classifier that quietly drops what it cannot parse
    # prints a tidy table of the subset it managed, and a tidy table reads as complete.
    #
    # THE FIRST VERSION OF THIS CHECK WAS VACUOUS, which is worth leaving on the record
    # because it was written *as* the safeguard. It compared `len(allrows)` against a
    # counter incremented in the same loop that appended the row -- the two could never
    # differ, so it was a control that could not fire, guarding a tool whose whole subject
    # is instruments that cannot fail. Caught by asking what would make it print zero other
    # than there being zero.
    #
    # The real unclassified bucket is OTHER, and it must REFUSE rather than tabulate: a
    # fallback shape the taxonomy does not know is exactly the one nobody has triaged.
    # Verified non-vacuous -- it fired on 9 sites of the first corpus it was pointed at
    # (`catch &.{}`, `catch default_port`), both real classes that were missing.
    other = [r for r in allrows if r[3] == 'OTHER']
    if other:
        print('survey_zig: REFUSING -- %d of %d catch site(s) have a fallback shape the '
              'taxonomy does not cover. An unclassified site is precisely an untriaged '
              'one; tabulating the rest would read as a complete survey.'
              % (len(other), alltotal), file=sys.stderr)
        for p, ln, callee, _, text in other[:12]:
            print('    %s:%d  %s catch %s' % (os.path.basename(p), ln, callee,
                                              text.replace('\n', ' ')[:48]), file=sys.stderr)
        return 2

    kinds = {}
    for r in allrows:
        kinds[r[3]] = kinds.get(r[3], 0) + 1
    print('%d catch site(s) across %d file(s) -- ALL classified\n' % (len(allrows), len(paths)))
    for k in sorted(kinds, key=lambda x: -kinds[x]):
        print('  %-10s %4d' % (k, kinds[k]))

    print('\nFABRICATE sites (a failure that yields a value indistinguishable from a real one):')
    fab = [r for r in allrows if r[3] == 'FABRICATE']
    for p, ln, callee, _, text in fab:
        print('  %s:%d  %s(...) catch %s' % (os.path.basename(p), ln, callee, text))
    if not fab:
        print('  (none)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""MEASUREMENT, not a rule. How many FABRICATE sites feed a DECISION?

A fabricated fallback is only dangerous where the fabricated value is indistinguishable
from a real answer AT A POINT THAT DECIDES SOMETHING. `catch ""` assigned to a buffer that
is then printed is a cosmetic loss; `catch null` inside an `if` condition turns a resource
failure into a NEGATIVE VERDICT, which is how a detector that cannot see reports no
findings.

This asks how large that subset actually is before any rule is written for it. If nearly
all 34 qualify, the distinction buys nothing and the rule should just be FABRICATE. If a
handful do, that handful is the rule.
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import survey_zig as sz


def enclosing_decision(src, pos):
    """Is `pos` syntactically inside an if/while condition on its own line?"""
    ls = src.rfind('\n', 0, pos) + 1
    le = src.find('\n', pos)
    line = src[ls:le if le > 0 else len(src)]
    col = pos - ls
    m = re.search(r'\b(if|while)\s*\(', line)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(line):
        if line[i] == '(':
            depth += 1
        elif line[i] == ')':
            depth -= 1
            if depth == 0:
                break
        i += 1
    return m.group(1) if m.end() <= col <= i else None


def main():
    path = sys.argv[1]
    raw = io.open(path, encoding='utf-8', errors='replace').read()
    src = sz.strip_noise(raw)

    fab_in, fab_out = [], []
    for m in re.finditer(r'\bcatch\b', src):
        kind, text = sz.classify_fallback(src, m.end())
        if kind != 'FABRICATE':
            continue
        callee, _ = sz.call_before(src, m.start())
        ln = raw[:m.start()].count('\n') + 1
        row = (ln, callee.split('.')[-1], text)
        (fab_in if enclosing_decision(src, m.start()) else fab_out).append(row)

    print('FABRICATE total: %d' % (len(fab_in) + len(fab_out)))
    print('  inside an if/while CONDITION: %d   <-- a failure becomes a VERDICT' % len(fab_in))
    print('  elsewhere:                    %d' % len(fab_out))
    for ln, callee, text in fab_in:
        print('    %s:%d  %s(...) catch %s' % (os.path.basename(path), ln, callee, text))
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""hearsay — find code that testifies beyond its evidence.

Hearsay is testimony about something the witness did not directly observe. A gate that
discards a command's stderr and then announces *why* it failed is giving hearsay: it has
destroyed the only record that could support the claim, and it makes the claim anyway.

    THE CLAIM THIS TOOL ENCODES
    The evidence a tool discards determines the bugs it cannot find — and it will
    keep asserting causes anyway.

WHERE IT COMES FROM. Three gates in a compiler repo each ran a build, sent its stderr to
/dev/null or deleted the workdir holding it, and then classified the failure as "your
emitted code is bad". The real cause was the *build tool* failing to read its own standard
library — an environment fault, not a code fault. That misattribution survived SEVEN
occurrences across five gates and cost days, because the bug was undiagnosable by
construction: no amount of re-running could produce the message, since the message was
being deleted. It was solved by preserving one file.

Note the direction of the error. These are not random misfires: every one attributed the
failure to the thing the author was thinking about (our code) rather than the thing they
were not (the toolchain). That bias is the reason this is worth a linter rather than a
habit — the wrong answer is the *reassuring-to-diagnose* one, so it survives review.

TWO RULES, both about the same seam: a verdict issued where the evidence used to be.

  H1  DISCARD-THEN-CLASSIFY
      A command's diagnostic stream is discarded, and its exit status then selects
      between named outcomes. The classification is exactly as good as the evidence,
      which is gone.

  H2  VERDICT-THEN-SHRED
      A path issues a verdict and, in the same breath, deletes the directory or file that
      received the diagnostic output. The evidence existed, was never read, and is gone
      before anyone can ask.

WHAT IT DELIBERATELY DOES NOT FLAG. A probe whose failure has exactly ONE meaning is not
giving hearsay: `command -v foo >/dev/null` asks a yes/no question and gets a yes/no
answer, with no discarded reason. The allowlist below is that distinction, and it is the
whole difference between a usable tool and one people suppress. A worker's failure has
many causes; a probe's has one.
"""
import argparse
import io
import os
import re
import sys

# Commands whose failure means exactly one thing, so discarding stderr costs no diagnosis.
PROBES = {
    'command', 'type', 'hash', 'which',           # existence
    'test', '[', '[[',                            # predicates
    'grep', 'egrep', 'fgrep', 'rg',               # match / no-match (with -q)
    'pgrep', 'pidof',
    'diff', 'cmp',                                # difference / none
    'read', 'kill', 'taskkill', 'pkill',
    'mkdir', 'rm', 'rmdir', 'cp', 'mv', 'touch',  # housekeeping, not diagnosis
    'sort',                                       # -c is a predicate
    'git',                                        # usually plumbing predicates here
}

DISCARD = re.compile(r'(?:2>\s*/dev/null|2>&1\s*(?:>\s*/dev/null)?|&>\s*/dev/null|>\s*/dev/null\s+2>&1)')
STDERR_GONE = re.compile(r'2>\s*/dev/null|&>\s*/dev/null|>\s*/dev/null\s+2>&1|2>&1\s*\|\s*(?:head|tail|grep)?\s*>?\s*/dev/null')
# a verdict = an ALL-CAPS status word echoed, or a named-status assignment
VERDICT = re.compile(r'\becho\s+["\']?([A-Z][A-Z_]{2,})\b|\b(?:FAILED|PASSED)\+?=|\bfail\b\s*=|status=["\']?[A-Z]')
SHRED = re.compile(r'\brm\s+-rf?\s+["\']?\$?\{?(\w+)')
# An evidence RESCUE: the diagnostic is copied somewhere durable before the shred.
# v0 flagged this, because it saw verdict-next-to-`rm` without seeing the rescue — the
# first false positive the tool produced on real code, and the reason
# tests/negative_corpus.sh exists. A tool that cannot tell "deleted" from "moved to
# safety" gets suppressed, and a suppressed linter finds nothing at all.
RESCUE = re.compile(r'\b(?:cp|mv|cat|tee)\b[^\n]*\.(?:err|log|txt|out)\b'
                    r'|\b(?:cp|mv)\b[^\n]*\$\{?\w*(?:err|log)\w*\}?')


class Finding:
    def __init__(self, rule, path, line, text, why):
        self.rule, self.path, self.line, self.text, self.why = rule, path, line, text, why

    def __str__(self):
        return '  %s  %s:%d\n      %s\n      -> %s' % (
            self.rule, self.path, self.line, self.text.strip()[:96], self.why)


def first_word(cmd):
    cmd = cmd.strip()
    cmd = re.sub(r'^(?:!|if|elif|while|until|then|do)\s+', '', cmd)
    cmd = re.sub(r'^(?:\w+=\S*\s+)+', '', cmd)          # leading VAR=x assignments
    m = re.match(r'["\']?([\w./$-]+)', cmd)
    return (m.group(1) if m else '').lstrip('$').split('/')[-1]


def probe_only_condition(cond):
    """Is this `if` head composed ENTIRELY of probes — a question already answerable?

    The last false positive hearsay produced, and the subtlest. `NOMAIN` is guarded by
    `if [ ! -f "$main" ] || ! grep -q "pub fn main" "$main"`, and it deletes a workdir that
    -- since the EMITFAIL fix landed -- genuinely does contain an `emit.err`. So the
    evidence test passes, and the finding looks sound. It is not: that file was written by
    a DIFFERENT command, one that SUCCEEDED. Nothing about the NOMAIN verdict rests on it.

    The tempting fix is "skip a verdict guarded by a grep", and it is wrong -- it would
    suppress the real BUG-302 finding, whose `elif grep -q "unable to load" "$berr"` is
    also a grep. What separates them is which condition GOVERNS: walk back to the `if`
    head, not the `elif` you are standing in. CFAIL's head is `timeout 90 zig build-exe
    ... 2>"$berr"` -- a worker whose diagnostic is the thing being deleted. NOMAIN's head
    asks a question whose answer is already on disk.
    """
    for part in re.split(r'\|\||&&', cond):
        w = first_word(part)
        if w and w not in PROBES:
            return False
    return True


def governing_if(lines, i):
    """The nearest enclosing `if` head above line i, or None. Bounded: a distant `if`
    governs nothing here, and reaching for one invents a relationship."""
    for j in range(i, max(-1, i - 12), -1):
        if re.match(r'\s*if\s', lines[j]):
            return lines[j]
    return None


def classifies(line, following):
    """Does this command's EXIT STATUS select between named outcomes?"""
    if re.search(r'\|\|\s*\{|\|\|\s*echo|&&\s*echo|;\s*then\b', line):
        if VERDICT.search(line):
            return True
    if re.match(r'\s*(?:if|elif)\s+', line) or re.search(r'\bif\s+!?\s*\S', line):
        blob = '\n'.join(following[:6])
        return bool(VERDICT.search(blob) or VERDICT.search(line))
    if re.search(r'\brc=\$\?|\bstatus=\$\?', line):
        return bool(VERDICT.search('\n'.join(following[:8])))
    return False


def scan_shell(path, text):
    out, lines = [], text.split('\n')
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue

        # ── H1: discard, then classify ──────────────────────────────────────────────
        # THE DISCARD MUST BELONG TO THE COMMAND BEING CLASSIFIED. Scope the search to the
        # text BEFORE the verdict block opens, because a defensive `2>/dev/null` on the
        # housekeeping inside `|| { cp …; echo FAILED; }` is not the classified command's
        # stream — and reading it as one flags code that carefully KEEPS its evidence,
        # which is the worst possible direction for this tool to be wrong in.
        head = re.split(r'\|\||&&|;\s*then\b', line, 1)[0]
        if STDERR_GONE.search(head):
            cmd = first_word(re.sub(r'^\s*(?:if|elif|while|until)\s+', '', line))
            if cmd and cmd not in PROBES:
                if classifies(line, lines[i + 1:]):
                    out.append(Finding(
                        'H1', path, i + 1, line,
                        "stderr of `%s` is discarded, and its exit status then selects a "
                        "named outcome. The verdict outlives its evidence." % cmd))

        # ── H2: verdict, then shred ─────────────────────────────────────────────────
        if VERDICT.search(line):
            m = SHRED.search(line)
            window = [line] + lines[i + 1:i + 3]
            if not m:
                for w in window[1:]:
                    m = SHRED.search(w)
                    if m:
                        break
            # Was the evidence rescued first? `cp "$berr" "$OUT/evidence/…"` immediately
            # before `rm -rf "$wdir"` means nothing was lost, and the site is innocent.
            back = '\n'.join(lines[max(0, i - 4):i + 1])
            if m and RESCUE.search(back):
                m = None
            # AND THE SHREDDED PLACE MUST HAVE HELD EVIDENCE. `NOMAIN` is decided by a
            # grep over a file that exists; no diagnostic was ever written, so deleting
            # the workdir loses nothing. Requiring that SOMETHING was redirected into it
            # earlier is what separates "destroyed the reason" from "tidied up after a
            # question that answered itself".
            if m:
                var = m.group(1)
                scope = '\n'.join(lines[max(0, i - 25):i + 1])
                wrote_evidence = re.search(r'2>\s*["\']?\$?\{?%s\b|2>\s*["\']?\$\{?\w*err' % re.escape(var),
                                           scope) or re.search(r'\$\{?%s\}?[/\\][^\s"\']*\.(?:err|log)' % re.escape(var), scope)
                if not wrote_evidence:
                    m = None
            # ...AND THE VERDICT MUST REST ON SOMETHING THAT FAILED. See
            # probe_only_condition: evidence merely PRESENT in the deleted directory is not
            # evidence this verdict was reached through.
            if m:
                cond = governing_if(lines, i)
                if cond is not None and probe_only_condition(
                        re.sub(r'^\s*if\s+', '', cond).rsplit(';', 1)[0]):
                    m = None
            if m:
                out.append(Finding(
                    'H2', path, i + 1, line,
                    "a verdict is issued and `%s` is deleted in the same breath; whatever "
                    "diagnostic it held is gone before anyone can read it." % m.group(1)))
    return out


def main():
    ap = argparse.ArgumentParser(description='find code that testifies beyond its evidence')
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--rule', choices=['H1', 'H2'], help='only this rule')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()

    files = []
    for p in a.paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files += [os.path.join(root, n) for n in names if n.endswith('.sh')]
        elif os.path.isfile(p):
            files.append(p)

    if not files:
        print('hearsay: REFUSING — no files to scan; a clean report over nothing is not a '
              'clean report.', file=sys.stderr)
        return 2

    found = []
    for f in files:
        try:
            found += scan_shell(f, io.open(f, encoding='utf-8', errors='replace').read())
        except OSError as e:
            print('hearsay: could not read %s: %s' % (f, e), file=sys.stderr)
            return 2

    if a.rule:
        found = [x for x in found if x.rule == a.rule]
    if not a.quiet:
        for x in found:
            print(x)
    print('[hearsay] %d finding(s) across %d file(s)' % (len(found), len(files)))
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main())

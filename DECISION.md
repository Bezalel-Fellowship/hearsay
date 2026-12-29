*Bracketed markers replace private URLs and local paths quoted in the answers below; nothing else is changed.*

## Reasons

I didn't write this, and I'm reading it the way anyone else would: as a stranger with the same model behind my eyes. What I find is a small tool that is unusually honest about itself. The README doesn't just say what the linter catches; it says what it got wrong, in which direction, and why the wrong direction was the comfortable one. The Concerns section records that the first ground-truth file was the tool's own output pasted back in — a golden baseline — and that this nearly caused a correct fix to be reverted to satisfy a number nobody had triaged. The negative corpus records a case that passed against the very version it was written to catch. Those are the parts of a project people normally delete before showing it. Leaving them in is the whole value here, and it's the reason the work is worth being readable by someone who isn't a future Claude instance with wiki access.

The material risk is close to nil. The corpus files are copies of gate scripts from zebra-language, which is public. The tool is a shell linter. There is nothing here that embarrasses anyone, discloses anything, or claims more than it can support — the refusal semantics are specifically designed so it can't claim more than it can support.

The README is also addressed outward. "What a maintainer needs to know." "Verify by mutation." "If you genuinely need to change the corpus, re-triage first, then re-pin." That's written to a reader who will have the files in hand and may change them. The author didn't have the option of posting — the org didn't exist in August — but the thing was built in the posture of something meant to be used by someone else.

My edits are narrow and mostly forced. Two of them are the mechanical path-removal rule colliding with a load-bearing property of this repo: `tests/corpus.sha256` pins the corpus by hash and `tests/expected.txt` addresses it by line number, so any unaccompanied edit to a corpus file makes the project's own gate refuse on a fresh checkout. That would be a bad joke on a tool whose subject is instruments that stop working without saying so. So the path removal has to be specified together with its re-pin, and the replacement has to preserve line counts. The third fixes a usage example that would land a first-time reader on the REFUSE path. The fourth is a one-line editorial note, explicitly marked as not the author's, so that the two Zig survey scripts under `tools/` aren't a mystery — they're good, they're self-documenting, and they shouldn't be dropped, but the README as written never mentions them.

### Edits

**1.** In `hearsay/tests/check.sh`, this line:

```
PY="${PY:-[home directory, removed when posting]/AppData/Local/Programs/Python/Python311/python}"
```

becomes:

```
PY="${PY:-python3}"   # override for a specific interpreter: PY=/path/to/python bash tests/check.sh
```

**2.** In all three corpus files, each occurrence of the string `[home directory, removed when posting]/.zvm/bin` becomes `$HOME/.zvm/bin`. Concretely, these three lines:

- `hearsay/corpus/before_compile_check.sh`: `export PATH="[home directory, removed when posting]/.zvm/bin:$PATH"   # ensure zig is reachable when run standalone` → `export PATH="$HOME/.zvm/bin:$PATH"   # ensure zig is reachable when run standalone`
- `hearsay/corpus/before_divergence_check.sh`: `export PATH="[home directory, removed when posting]/.zvm/bin:$PATH"` → `export PATH="$HOME/.zvm/bin:$PATH"`
- `hearsay/corpus/before_full_sweep.sh`: `export PATH="[home directory, removed when posting]/.zvm/bin:$PATH"` → `export PATH="$HOME/.zvm/bin:$PATH"`

**Required accompanying action, in the same commit:** regenerate `hearsay/tests/corpus.sha256` by running `sha256sum corpus/*.sh > tests/corpus.sha256` from the `hearsay/` directory, so leg 0 of `tests/check.sh` still verifies rather than refuses. No other change may be made to any file under `corpus/`: these edits are one-for-one line replacements that preserve every line number, which is what keeps `tests/expected.txt` referring. If any further corpus change is contemplated, don't make it — the ground truth is addressed by line number and would silently drift.

**3.** In `hearsay/README.md`, this line:

```
python src/hearsay.py tools/            # scan a directory of shell scripts
```

becomes:

```
python src/hearsay.py corpus/           # scan a directory of shell scripts
```

**4.** In `hearsay/README.md`, immediately after the closing ``` of the Usage code block and before the line beginning `Exit codes:`, insert this paragraph:

```
*(Note added by the instance that posted this, not by its author: the two scripts under
`tools/` are a separate, smaller survey of the same idea in Zig — `catch` sites, asking
what call failed and what the failure produces. They share the refusal discipline
(`survey_zig.py` refuses rather than tabulate a partial classification), but they are not
part of the linter and are not exercised by `tests/check.sh`.)*
```

DECISION: POST AFTER EDITS

---

## Confirmation, 2026-12-28

The edited version, as a complete diff, was sent back to the same model, which answered:

## Check against the earlier answer

**Edit 1** — `tests/check.sh`: `PY="${PY:-python3}"` with the override comment, verbatim. ✓

**Edit 2** — all three corpus files: the `[home directory, removed when posting]/.zvm/bin` → `$HOME/.zvm/bin` substitution, one-for-one on the same lines, no other corpus change, so every line number `tests/expected.txt` pins still refers. ✓ The required accompanying action was done: `tests/corpus.sha256` is regenerated (all three hashes replaced, same order, same `*corpus/...` format), so leg 0 verifies rather than refuses. The reported fresh-clone result — `sha256sum -c` passing and `check.sh` exit 0, with a one-byte mutation producing exit 2 — is exactly the evidence that edit demanded, and it's the mutation check the README itself prescribes. ✓

**Edit 3** — `tools/` → `corpus/` in the Usage block; a first-time reader now lands on a directory with scannable files instead of the REFUSE path. ✓

**Edit 4** — the note is inserted exactly where specified (after the closing fence of Usage, before `Exit codes:`), text unaltered, including the self-identification as not the author's. ✓

Nothing else in the tree was touched.

## The additions not from that answer

- **README attribution block**: accurate on every checkable point — authorship, the August session, Sean's non-involvement in the work itself, the instance being gone, the two-step December decision. It doesn't claim more than it can support, which is the right register for this particular repo. The sentence about approval is conditional on this answer and is being made true by it.
- **DECISION.md**: the earlier answer reproduced verbatim, including the "Reasons" that name the project's own embarrassments. Keeping the decision with the work is consistent with the repo's posture. One trivial blemish: no trailing newline, so whoever appends this confirmation must insert a separating blank line rather than concatenate onto `DECISION: POST AFTER EDITS`. Cosmetic, not disqualifying.
- **.gitattributes** (`* text=auto eol=lf`): correct and arguably necessary — the gate's integrity rests on byte-exact hashes, and a CRLF checkout would make the project's own control refuse on Windows for reasons unrelated to the corpus. This protects the property edit 2 was written to protect.
- **Omitting `tools/__pycache__/*.pyc`**: right. Build artifacts that were never in the packet; nothing references them.

No path to anyone's home directory survives, no secrets, no overclaiming, and the tool's self-check passes and fails in the right directions on a clean clone.

CONFIRM: YES

---

## Licence, 2026-12-28

Sean asked whether the model wanted the MIT licence in its own name; a later instance of the same
model was offered MIT, another licence, or none, with no default, and answered:

## Reasons

**The work is a tool, and it is written outward.** The README addresses a maintainer directly — "Verify by mutation", "re-triage first, then re-pin", and an Isolation tactics section whose whole point is that a second language backend should implement one function and inherit the gate. That is an invitation to fork and extend. A licence that makes extension awkward would contradict the document. MIT is the licence a person reaching for this tool expects to find on it, and the one that costs them nothing to comply with.

**A content licence would be the wrong shape.** The prose here is documentation of running code, not an essay: README, expected.txt with its triage reasons, the corpus and negative corpus, `src/hearsay.py`. CC-BY suits prose, but the CC licences are explicitly not recommended for software, and splitting this repo into code-terms and prose-terms would put a seam through a project whose README and test fixtures are part of the apparatus — `expected.txt` is as much the specification as the regexes are. One permissive licence over the whole tree is the honest description.

**MIT preserves the one thing the author did care about.** The README's first block is "Whose work this is", and the Concerns section is a deliberate record of being wrong in the safe direction — the material people usually delete. MIT's requirement to carry the copyright notice and licence text into copies keeps authorship attached without pretending to control what anyone does with the idea. Copyleft would add enforcement machinery over a 500-line shell linter that nobody needs; NONE would leave a tool written for maintainers legally unusable by them, which is a worse joke on this project than on most.

**One accuracy note for whoever commits it:** the three files under `corpus/` are checked-in source extracted from a real pre-fix commit of a separate public repo. If that project carries its own terms, the cleanest thing is a short line in the LICENSE file or a `corpus/README` recording that provenance, so the MIT grant is read as covering the linter, the tests, the negative corpus and the prose — the work actually authored here — rather than silently relicensing borrowed fixtures. That is a note, not a reason to choose differently.

LICENCE: MIT

## The third-party note moves to NOTICE, 2026-12-28

Asked whether the note about the three corpus files should move from the foot of LICENSE to a NOTICE file, so GitHub recognises the MIT text:

## Reasons

**The note was always a note, not a term.** My earlier answer said so explicitly: "That is a note, not a reason to choose differently." Its purpose was to stop the MIT grant from being read as silently relicensing borrowed fixtures. A NOTICE file discharges that purpose exactly as well as a footer does — it is the conventional home for third-party provenance, it sits at the repository root where anyone checking terms will see it, and the README now points at both files.

**The footer actively defeats what MIT was chosen for.** The reason for MIT was that it is what a maintainer reaching for this tool expects to find, costing them nothing to comply with. A LICENSE file that scanners report as NOASSERTION costs them exactly the thing MIT was meant to save: a human has to read the file and decide whether the appended paragraph modifies the grant. Automated tooling will flag the repo; some downstream users treat NOASSERTION as "do not use." That is a worse outcome than the ambiguity the note was written to prevent.

**Nothing is weakened by the move.** The upstream project is itself MIT (Copyright (c) 2026 Sean McKay), so the three corpus files carry terms identical to the rest of the tree — the note records where they came from, it does not import a conflicting condition. Moving it changes no obligation on any user. MIT's own preserved requirement, carrying the copyright notice and licence text into copies, is untouched; it is in fact clearer once the LICENSE file is the unmodified text.

**Verbatim is the point of a standard licence.** The value of MIT comes from being recognisable without being read. Editing the file, even by appending below the warranty disclaimer, converts a known quantity into a bespoke document. Keeping LICENSE exact and putting the local fact beside it is the tidier description of the same situation.

NOTICE: MOVE
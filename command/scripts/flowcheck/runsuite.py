#!/usr/bin/env python3
"""Fixture suite. Asserts WHAT the checker must find. A finding that disappears
fails the suite — a checker regression is invisible unless something asserts
what the checker should find."""
import argparse, flowcheck, sys
EXPECT = {
 "fixtures/clean.md":     set(),
 "fixtures/dead_end.md":  {("Dead End Flow", "DEAD-END")},
 "fixtures/dangling.md":  {("Dangling Flow", "DANGLING")},   # names a target; dangles, does not dead-end
 "fixtures/handoff.md":   set(),
 "fixtures/orphan.md":    {("Orphan Flow", "ORPHAN")},
 "fixtures/thin.md":      {("Thin Flow", "THIN-QUESTION")},
 "fixtures/gloss_stage.md": set(),   # a stage whose label carries a gloss must still register
 "fixtures/paren_stage.md": set(),   # same, when the gloss is parenthetical
 "fixtures/declared_outcome.md": {("Declared Outcome Flow","DANGLING")},  # an arm naming an outcome is not a dead end
 "fixtures/arrowless_handoff.md": set(),   # a bare stage name IS a hand-off
 "fixtures/prose_handoff.md": set(),       # prose "hand off to STAGE" resolves and uses the stage
 "fixtures/terminal_action.md": set(),     # terminal action prose is not a hand-off and not a dead end
 "fixtures/caller_outcome.md": set(),      # FAB v0.16 "follow caller OUTCOME" returns to the call site
 "fixtures/cross_fence_run.md": set(),     # FAB v0.16 named flows can be called across fenced blocks
}
VALID_DISABLES = {"FOLLOW CALLER", "CROSS FENCE"}

parser = argparse.ArgumentParser()
parser.add_argument("--disable", action="append", default=[])
args = parser.parse_args()
disabled = {flowcheck.canon(d) for d in args.disable}
unknown = sorted(disabled - VALID_DISABLES)
if unknown:
    print(f"Unknown disabled flowcheck construct(s): {', '.join(unknown)}")
    sys.exit(2)

fail = 0
for path, want in sorted(EXPECT.items()):
    got = {(f[0], f[2]) for f in flowcheck.run(path, disabled=disabled)}
    if got == want:
        print(f"PASS  {path:26s} {sorted(c for _, c in want) or '(no findings)'}")
    else:
        fail += 1
        print(f"FAIL  {path:26s} expected {sorted(want)} got {sorted(got)}")
print(f"\n{len(EXPECT)-fail}/{len(EXPECT)} fixtures pass")
sys.exit(1 if fail else 0)

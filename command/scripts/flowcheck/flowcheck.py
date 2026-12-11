#!/usr/bin/env python3
"""Reachability checker for Alphalisk flow trees.

Parses fenced trees under "## Flows and Behaviors" and reports, per tree:
  DEAD-END      a leaf arm that neither terminates, loops, nor hands to a stage
  DANGLING      an arm handing to a stage name that is not defined in the tree
  ORPHAN        a stage defined but never handed to
  THIN-QUESTION a node ending in '?' with fewer than two arms

Every finding is (tree, line, code, text). The fixture suite asserts which
findings must appear; a finding that disappears fails the suite.
"""
import argparse, re, sys, io

CONN = re.compile(r"[├└]─")
# DEAD-END and DANGLING answer two different questions and must not be conflated.
# DEAD-END: this arm names no next step at all.
# DANGLING: it names one, and the name does not resolve to a stage in this block.
# An arm ending in "→ SOMETHING" therefore goes SOMEWHERE — it is never a dead end,
# whether SOMETHING is a stage, a declared outcome like PASS or WELL-FORMED, or a
# name that turns out not to resolve. Folding the two made every declared outcome
# in Chain Integrity read as an unfinished arm.
TERMINALS = ("STOP", "loop back", "next cron", "all candidates classified")
# "goes somewhere" means the arrow points at a NAME — a stage or a declared
# outcome, which the corpus writes in capitals. An arrow pointing at lowercase
# prose is an action, and an action that ends the walk is still a dead end.
GOES_SOMEWHERE = re.compile(r"→\s*[A-Z][A-Z0-9 \-]{1,}")
PROSE_HANDOFF = re.compile(r"\b(?:[Tt]hen\s+)?[Hh]and[- ]off to\s+([A-Z][A-Z0-9 \-]{1,})")
RUN_FLOW = re.compile(r"\brun\s+([A-Za-z][A-Za-z0-9 \-]*\bFLOW)\b", re.I)
FOLLOW_CALLER = re.compile(r"\bfollow\s+caller\s+([A-Z][A-Z0-9 \-]{1,})\b", re.I)

def canon(txt):
    return re.sub(r"\s+", " ", txt.strip()).upper()

def refs_in(txt):
    refs = set(re.findall(r"→\s*([A-Z][A-Z0-9 \-]{2,})", txt))
    refs |= set(PROSE_HANDOFF.findall(txt))
    refs |= set(RUN_FLOW.findall(txt))
    return {canon(r) for r in refs}

def is_terminal(txt):
    low = txt.lower()
    return any(k.lower() in low for k in TERMINALS)

def is_caller_return(txt, disabled=None):
    disabled = disabled or set()
    return "FOLLOW CALLER" not in disabled and FOLLOW_CALLER.search(txt) is not None

def parse_blocks(text, section="## Flows and Behaviors"):
    """section=None scans the whole file; a section string scans only that one.
    Blocks stay independently namespaced either way — a stage name resolves
    within its own block and nowhere else."""
    L = text.split("\n")
    if section:
        try: start = L.index(section)
        except ValueError: return []
        end = next((i for i in range(start+1, len(L)) if L[i].startswith("## ")), len(L))
        L = L[start:end]
    blocks, cur, name, sect, inb = [], [], "(unnamed)", "(top)", False
    for raw in L:
        if raw.startswith("## "):  sect = raw[3:].strip(); name = sect
        if raw.startswith("### "): name = raw[4:].strip()
        if raw.lstrip().startswith("```"):   # ```tags / ```bash open a fence too;
                                              # matching only bare ``` inverts the state machine
            if not inb: cur, inb = [], True
            else:
                if cur and any(CONN.search(l) for l in cur):
                    blocks.append((name, cur))   # a fence with no arms is not a tree
                inb = False
        elif inb: cur.append(raw)
    return blocks

def build(lines):
    """Return nodes [(depth, text, lineno)] and stage names defined at col 0."""
    nodes, stages = [], []
    for i, raw in enumerate(lines):
        if not raw.strip(): continue
        m = CONN.search(raw)
        if m:
            nodes.append([m.start(), raw[m.start()+2:].strip(), i])
        else:
            depth = len(raw) - len(raw.lstrip())
            if depth == 0:
                stages.append((raw.strip(), i))
                nodes.append([-1, raw.strip(), i])      # stage/root header
            elif nodes:
                nodes[-1][1] += " " + raw.strip().strip("│ ").strip()  # wrapped continuation
    return nodes, stages

def stage_names(stages):
    out = set()
    for s, _ in stages:
        if s.endswith(":"): continue
        glossless = re.split(r"\s+(?:—|\()", s, 1)[0].strip()
        if glossless.upper().endswith(" FLOW") and len(glossless.split()) <= 6:
            out.add(canon(glossless))
            continue
        # a stage header is a short all-caps-ish label, or a phrase with no verböse tail
        # A stage label is the leading run of CAPITALISED words. Everything after
        # it is a gloss, whatever delimiter introduces it — an em dash, a
        # parenthesis, a colon. Testing length before stripping the gloss loses
        # every stage that explains itself.
        toks, label = s.split(), []
        for t in toks:
            core = t.strip("(),:—")
            if core and core.upper() == core and any(c.isalpha() for c in core): label.append(core)
            else: break
        if label and len(label) <= 6: out.add(canon(" ".join(label)))
        elif s.endswith("?"): continue
    return out

def check(name, lines, global_names=None, global_used=None, disabled=None):
    global_names = global_names or set()
    global_used = global_used or set()
    disabled = disabled or set()
    nodes, stages = build(lines)
    local_names = stage_names(stages)
    names = set(local_names)
    if "CROSS FENCE" not in disabled:
        names |= global_names
    for idx, (d, txt, ln) in enumerate(nodes):
        if d >= 0 and has_child(nodes, idx, d):
            names |= refs_in(txt)
    findings = []
    # children map: node j is a child of the nearest earlier node with smaller depth
    for idx, (d, txt, ln) in enumerate(nodes):
        if d < 0:
            # a stage or root header: not an arm, but it can still pose a question
            if txt.rstrip().endswith("?"):
                kids = arms_of(nodes, idx, d)
                if len(kids) < 2:
                    findings.append((name, ln, "THIN-QUESTION", txt[:70], ""))
            continue
        child = has_child(nodes, idx, d)
        refs = refs_in(txt)
        for r in refs:
            if r not in names and r != "STOP" and not r.startswith("STOP"):
                findings.append((name, ln, "DANGLING", txt[:70], r))
        if not child:
            if re.match(r"^\d+\.\s", txt):     # numbered checklist item, not a decision arm
                continue
            # an arm whose whole text IS a stage name is a hand-off written
            # without an arrow — "└─ MORE CANDIDATES" goes exactly where
            # "└─ → MORE CANDIDATES" goes
            ok = (is_terminal(txt)
                  or is_caller_return(txt, disabled)
                  or bool(refs)
                  or canon(txt.strip()) in names)
            if not ok: findings.append((name, ln, "DEAD-END", txt[:70], ""))
        if txt.rstrip().endswith("?"):
            if len(arms_of(nodes, idx, d)) < 2:
                findings.append((name, ln, "THIN-QUESTION", txt[:70], ""))
    used = set()
    for d, txt, ln in nodes:
        used |= refs_in(txt)
        # only an ARM can hand off; a stage header naming itself is not a reference,
        # or every orphan stage would cite itself into use
        if d >= 0 and canon(txt.strip()) in names: used.add(canon(txt.strip()))
    if "CROSS FENCE" not in disabled:
        used |= global_used
    first = canon(nodes[0][1]) if nodes else ""
    for s in local_names:
        if s not in used and s != first:
            findings.append((name, 0, "ORPHAN", s, ""))
    return findings

def arms_of(nodes, idx, d):
    """Immediate arms of nodes[idx]: the shallowest deeper nodes before depth returns to <= d."""
    rest = takewhile_deeper(nodes[idx+1:], d)
    if not rest: return []
    m = min(n[0] for n in rest)
    return [n for n in rest if n[0] == m]

def has_child(nodes, idx, d):
    return any(nd > d for nd, _, _ in nodes[idx+1:idx+2]) or \
           any(nd > d for nd, _, _ in takewhile_deeper(nodes[idx+1:], d))

def takewhile_deeper(rest, d):
    out = []
    for n in rest:
        if n[0] < 0: break
        if n[0] <= d: break
        out.append(n)
    return out

def min_depth_after(rest, d):
    ds = [n[0] for n in takewhile_deeper(rest, d)]
    return min(ds) if ds else 10**6

def run(path, section="## Flows and Behaviors", disabled=None):
    disabled = {canon(d) for d in (disabled or set())}
    text = io.open(path, encoding="utf-8").read()
    out = []
    blocks = parse_blocks(text, section)
    built = [(name, lines, *build(lines)) for name, lines in blocks]
    global_names = set()
    global_used = set()
    for _name, _lines, nodes, stages in built:
        global_names |= stage_names(stages)
        for d, txt, _ln in nodes:
            global_used |= refs_in(txt)
            if d >= 0:
                global_used.add(canon(txt.strip()))
    for name, lines, _nodes, _stages in built:
        out += check(name, lines, global_names, global_used, disabled)
    return out

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check Alphalisk flow reachability.")
    parser.add_argument("path")
    parser.add_argument("--all", action="store_true", help="Scan every fenced flow tree, not only ## Flows and Behaviors.")
    parser.add_argument("--disable", action="append", default=[], help="Disable a taught construct by name; used by the regression-test harness.")
    args = parser.parse_args()
    sec = None if args.all else "## Flows and Behaviors"
    f = run(args.path, sec, args.disable)
    for name, ln, code, txt, extra in f:
        print(f"{code:14s} {name:38s} {txt}" + (f"   [{extra}]" if extra else ""))
    print(f"\n{len(f)} findings")

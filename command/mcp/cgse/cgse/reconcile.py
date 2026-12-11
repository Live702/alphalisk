"""Completeness reconciliation, checked against the bytes that actually ship.

The tool exists because a browser copy can produce a plausible but truncated
transcript. So a transcript that cannot be PROVEN complete is not returned as a
success — it is retained as an uncommitted diagnostic artifact and the call
fails naming this stage.

The check is a ROUND TRIP: the finished markdown is parsed back into turns and
compared against what came off the wire. No marker is written into the document
to make this possible. Instrumenting the deliverable to make verification
convenient would put housekeeping in front of every future reader, and a check
that reads a proxy is not a check on what shipped.
"""

from __future__ import annotations

import re

from .protocol import CgseError
from .render import ROLE_LABEL

# Only the known speaker labels open a turn. A body containing "### Core
# architecture" is therefore body text, as it should be. A body containing a
# literal "### User" line WILL split wrongly — and that shows up as a count
# mismatch and a hard fail, which is the safe direction to be wrong in.
_LABELS = "|".join(sorted({re.escape(v) for v in ROLE_LABEL.values()}))
HEADING_RE = re.compile(rf"^### ({_LABELS})(?: \((.*)\))?$")


def reparse(doc: str) -> list[dict]:
    """Markdown -> turns, by the same rules a reader's eye would use."""
    turns: list[dict] = []
    current: dict | None = None
    buf: list[str] = []

    # split("\n"), never splitlines(). splitlines() also breaks on CR, VT, FF,
    # NEL and the Unicode separators, so rejoining with "\n" silently rewrites
    # any body containing them — pasted terminal output carries CRLF routinely.
    # A check that normalises its input is comparing something other than what
    # shipped.
    for line in doc.split("\n"):
        m = HEADING_RE.match(line)
        if m:
            if current is not None:
                current["body"] = "\n".join(buf).strip()
                turns.append(current)
            label = m.group(1)
            role = next((k for k, v in ROLE_LABEL.items() if v == label), label.lower())
            current = {"role": role, "author_name": m.group(2)}
            buf = []
        elif current is not None:
            buf.append(line)

    if current is not None:
        current["body"] = "\n".join(buf).strip()
        turns.append(current)
    return turns


def reconcile(parsed: dict, rendered: dict) -> dict:
    """Return the report, or raise CgseError('reconcile', ...).

    Every check reports. A first failure does not end the pass, so the caller
    sees the whole picture rather than the first thing that broke.
    """
    doc = rendered["markdown"]
    turns = parsed["turns"]
    excluded = parsed["excluded"]

    failures: list[str] = []
    checks: dict[str, str] = {}

    # 1. Nothing was exported at all.
    checks["nonempty"] = "PASS" if turns else "FAIL"
    if not turns:
        failures.append("zero turns exported")

    # 2. Accounting: every node on the shared path is either exported or
    #    explicitly excluded with a reason. A node that is neither has vanished.
    accounted = len(turns) + len(excluded)
    expected = parsed["linear_node_count"]
    checks["accounting"] = "PASS" if accounted == expected else "FAIL"
    if accounted != expected:
        failures.append(
            f"node accounting mismatch: {len(turns)} exported + {len(excluded)} excluded "
            f"= {accounted}, but {expected} nodes are on the shared path"
        )

    # 3-5. Round trip: read the shipped document back and compare.
    recovered = reparse(doc)

    checks["roundtrip_count"] = "PASS" if len(recovered) == len(turns) else "FAIL"
    if len(recovered) != len(turns):
        failures.append(
            f"round trip recovered {len(recovered)} turns from the written document "
            f"but {len(turns)} were exported"
        )

    pairs = list(zip(recovered, turns))
    role_mismatch = [i for i, (got, want) in enumerate(pairs, 1) if got["role"] != want["role"]]
    checks["roundtrip_roles"] = "PASS" if not role_mismatch else "FAIL"
    if role_mismatch:
        failures.append(f"{len(role_mismatch)} turns changed speaker in the written document "
                        f"(first at position {role_mismatch[0]})")

    body_mismatch = [i for i, (got, want) in enumerate(pairs, 1)
                     if got["body"] != want["body"].strip()]
    checks["roundtrip_bodies"] = "PASS" if not body_mismatch else "FAIL"
    if body_mismatch:
        failures.append(f"{len(body_mismatch)} turn bodies do not match what was captured "
                        f"(first at position {body_mismatch[0]})")

    report = {
        "checks": checks,
        "turns_exported": len(turns),
        "turns_recovered": len(recovered),
        "nodes_excluded": len(excluded),
        "nodes_on_path": expected,
        "offpath_nodes": parsed["offpath_nodes"],
        "non_text_placeholders": rendered["placeholders"],
        "failures": failures,
    }

    if failures:
        raise CgseError(
            "reconcile", "incomplete",
            "completeness could not be established; refusing to promote a transcript that may be short",
            report,
        )

    return report

"""Turns -> markdown baf, plus the exposure scan that fills the header counts.

The exposure pass COUNTS AND FLAGS. It never rewrites the transcript. A machine
cannot tell a machine token the document needs to do its job from one that
leaked, and the Exposure Antipattern Discovery Flow sends that judgment to the
user. Silently substituting inside a verbatim capture would also destroy the one
property a baf has: being verbatim.
"""

from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone

HEADER_INTERFACE = "2026.01.27-08.47_interface_header.md (Last known at file-time, leaf dominant, root truth)"

ROLE_LABEL = {
    "user": "User",
    "assistant": "Assistant",
    "system": "System",
    "tool": "Tool",
}


def stamp_now() -> str:
    """Live stamp. Read from `date` at the moment of writing, never carried."""
    try:
        out = subprocess.run(["date", "+%Y.%m.%d-%H.%M"], capture_output=True, text=True, timeout=10)
        s = out.stdout.strip()
        if re.fullmatch(r"\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2}", s):
            return s
    except (OSError, subprocess.SubprocessError):
        pass
    return datetime.now().strftime("%Y.%m.%d-%H.%M")


# ---------------------------------------------------------------- theme

_SLUG_STRIP = re.compile(r"[^a-z0-9\s-]")
_WS = re.compile(r"[\s_]+")


def slug_theme(title: str, max_tokens: int = 8) -> str:
    """Theme: lowercase, hyphen-separated, at most `max_tokens` words."""
    t = _SLUG_STRIP.sub(" ", (title or "").lower())
    words = [w for w in _WS.sub(" ", t).strip().split(" ") if w]
    words = [w.strip("-") for w in words if w.strip("-")]
    if not words:
        return "untitled-chatgpt-export"
    return "-".join(words[:max_tokens])


# ---------------------------------------------------------------- exposure

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# An account-linked identifier is not machine exposure and not PII in the usual
# sense — it points back at the account that produced the conversation. A share
# link pasted INSIDE a transcript rides along into every place the baf lands,
# which is the same leak as putting the source URL in the header, arriving by
# the body instead.
SHARE_URL_RE = re.compile(r"https?://(?:www\.)?(?:chatgpt\.com|chat\.openai\.com)/[^\s)\]<>\"']+")
HANDLE_RE = re.compile(r"(?<![A-Za-z0-9_])@[A-Za-z0-9_]{3,}\b")
WIN_PATH_RE = re.compile(r"\b[A-Za-z]:\\\\?(?:[^\s\\\"'<>|]+\\\\?)+")
NIX_USER_RE = re.compile(r"/(?:mnt/[a-z]/Users|home|Users)/[A-Za-z0-9._-]+")
HOSTNAME_RE = re.compile(r"\b(?:DESKTOP|LAPTOP)-[A-Z0-9]{5,}\b")


def scan_exposure(text: str) -> dict:
    """Unique residual tokens per class, counted after nothing was substituted."""
    pii: set[str] = set()
    machine: set[str] = set()

    pii.update(EMAIL_RE.findall(text))
    pii.update(HANDLE_RE.findall(text))

    machine.update(WIN_PATH_RE.findall(text))
    machine.update(NIX_USER_RE.findall(text))
    machine.update(HOSTNAME_RE.findall(text))

    account = set(SHARE_URL_RE.findall(text))

    return {
        "pii_count": len(pii),
        "machine_count": len(machine),
        "pii_tokens": sorted(pii),
        "machine_tokens": sorted(machine),
        "account_count": len(account),
        "account_tokens": sorted(account),
    }


def scrub_author_root(path: str) -> str:
    """Header Author field only — the documented {username} substitution.

    An absent author is declared, never inferred from the write destination.
    A required field met by invention is worse than a gap: the destination is
    where the file landed, which is not who authored it.
    """
    if not path:
        return "&&&tbd&&&"
    p = re.sub(r"(/mnt/[a-z]/Users)/[^/]+", r"\1/{username}", path)
    p = re.sub(r"(/home)/[^/]+", r"\1/{username}", p)
    p = re.sub(r"([A-Za-z]:\\\\?Users\\\\?)[^\\\\]+", r"\1{username}", p)
    return p


# ---------------------------------------------------------------- render

def render_transcript(parsed: dict) -> str:
    """The work product: speaker label and words, nothing else.

    No markers. A consuming agent has no use for them, and a baf is already a
    large context element — housekeeping that rides in the deliverable is paid
    for on every future read. Verification instruments the CHECK, not the file.
    """
    lines: list[str] = []
    for turn in parsed["turns"]:
        label = ROLE_LABEL.get(turn["role"], turn["role"].capitalize())
        if turn.get("author_name"):
            label = f"{label} ({turn['author_name']})"
        lines.append(f"### {label}")
        lines.append("")
        lines.append(turn["body"])
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_document(parsed: dict, *, source_url: str, author_root: str,
                    theme: str | None = None, stamp: str | None = None) -> dict:
    """Returns the clean document plus a SEPARATE diagnostics record.

    `source_url` is accepted so diagnostics can carry it. It is deliberately
    NOT written into the document: a share link is an account-linked identifier,
    and the transcript is the work product while the account that produced it
    is not.
    """
    stamp = stamp or stamp_now()
    theme = theme or slug_theme(parsed["meta"]["title"])

    body = render_transcript(parsed)
    exposure = scan_exposure(body)

    author_field = scrub_author_root(author_root)
    author_note = ""
    if author_field != "&&&tbd&&&":
        if author_field not in exposure["machine_tokens"]:
            exposure["machine_tokens"] = sorted(exposure["machine_tokens"] + [author_field])
        exposure["machine_count"] = len(exposure["machine_tokens"])
        author_note = " (Author root path, required by the header interface)"

    header = "\n".join([
        f"**Interface:** {HEADER_INTERFACE}",
        f"**Author:** {author_field}",
        f"**Created:** {stamp}",
        f"**Updated:** {stamp}",
        "**Purpose:** Verbatim capture of a ChatGPT conversation, taken from the "
        "conversation payload rather than the rendered page.",
        "**Audience:** Any agent or reader needing the exchange as it actually occurred.",
        f"**PII Exposure:** {exposure['pii_count']}",
        f"**Machine Exposure:** {exposure['machine_count']}{author_note}",
        "",
        "",
    ])

    doc = f"{header}# {parsed['meta']['title']}\n\n{body}"

    # Everything the file no longer carries. Goes to the caller and to the
    # short-term scrape log, read once, costing no context thereafter.
    diagnostics = {
        "source": source_url,
        "title": parsed["meta"]["title"],
        "turns_exported": len(parsed["turns"]),
        "nodes_on_path": parsed["linear_node_count"],
        "offpath_nodes": parsed["offpath_nodes"],
        "non_text_placeholders": sum(len(t.get("placeholders") or []) for t in parsed["turns"]),
        "excluded": parsed["excluded"],
        "exposure": exposure,
    }

    return {
        "markdown": doc,
        "theme": theme,
        "stamp": stamp,
        "filename": f"{stamp}_baf_{theme}.md",
        "exposure": exposure,
        "diagnostics": diagnostics,
        "placeholders": diagnostics["non_text_placeholders"],
    }

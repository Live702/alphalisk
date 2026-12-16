"""URL scope guard, payload capture, and payload -> turns parsing.

The authoritative transcript is the JSON the page's own client loads. The
rendered DOM is virtualized — it holds only what is mounted — so it is never
read as the transcript. Scrolling appears here solely as a way to induce the
client to fetch, never as a way to harvest nodes.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable
from urllib.parse import urlparse

from .protocol import CgseError

# ---------------------------------------------------------------- scope

# Deliberately narrow. This is a ChatGPT share-link exporter, not a web scraper.
ALLOWED_HOSTS = {"chatgpt.com", "www.chatgpt.com", "chat.openai.com"}
SHARE_PATH = re.compile(r"^/share/(?:[a-z0-9-]+/)?([0-9a-fA-F-]{16,})/?$")


def parse_share_url(url: str) -> tuple[str, str]:
    """Validate a public share URL. Returns (normalized_url, share_id).

    Anything that is not a share link is refused here rather than fetched and
    discarded later, so the tool cannot be turned into a general fetcher by
    passing it a different address.
    """
    if not isinstance(url, str) or not url.strip():
        raise CgseError("request", "bad_url", "url is required")
    u = urlparse(url.strip())
    if u.scheme not in ("http", "https"):
        raise CgseError("request", "bad_scheme", f"refusing scheme {u.scheme!r}; expected https")
    if u.hostname not in ALLOWED_HOSTS:
        raise CgseError(
            "request", "out_of_scope",
            f"refusing host {u.hostname!r}; this tool accepts ChatGPT share links only",
            {"allowed_hosts": sorted(ALLOWED_HOSTS)},
        )
    m = SHARE_PATH.match(u.path)
    if not m:
        raise CgseError(
            "request", "not_a_share_link",
            "path is not /share/<id>; private conversation URLs are out of scope",
            {"path": u.path},
        )
    share_id = m.group(1)
    return (f"https://{u.hostname}{u.path}", share_id)


# ---------------------------------------------------------------- capture

SHARE_API_HINT = "/backend-api/share/"
PAYLOAD_KEYS = ("linear_conversation", "mapping")


def _looks_like_conversation(obj: Any) -> bool:
    return isinstance(obj, dict) and any(k in obj for k in PAYLOAD_KEYS)


def find_conversation(obj: Any, _depth: int = 0) -> dict | None:
    """Locate the conversation object anywhere inside a captured payload.

    The share payload has been wrapped differently at different times
    (serverResponse.data, props.pageProps, bare). Searching for the shape rather
    than a fixed path means a re-wrap does not silently break extraction — and
    when the shape itself changes, nothing is found and the export hard-fails
    rather than emitting a short transcript.
    """
    if _depth > 12:
        return None
    if _looks_like_conversation(obj):
        return obj
    if isinstance(obj, dict):
        for v in obj.values():
            found = find_conversation(v, _depth + 1)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = find_conversation(v, _depth + 1)
            if found is not None:
                return found
    return None


# ---------------------------------------------------------------- octane shape
#
# Late 2026 the share page stopped streaming React Router loader data. It is now
# an "octane" server-rendered document that ships its state as JSON in
# <script id="__WEB_MOBILE_DATA__" type="application/json">. The transcript is
# `conversation.messages`: a FLAT, already-linearized list of
# {id, role, content: str, maskedUploads, source, ...}. No mapping, no
# linear_conversation, no content parts — so find_conversation() saw nothing.
#
# The same object carries two independent completeness witnesses, and both are
# checked before anything is returned: `userMessageCount` (server's count of
# user turns) and `sharedContent.lastMessageId` / `parentMessageId` (the leaf the
# share points at). A list that fails either is refused, never passed on short.

OCTANE_MARKERS = ("userMessageCount", "sharedContent")


def _octane_conversation_obj(obj: Any, _depth: int = 0) -> dict | None:
    if _depth > 6:
        return None
    if isinstance(obj, dict):
        msgs = obj.get("messages")
        if (isinstance(msgs, list) and "userMessageCount" in obj
                and isinstance(obj.get("sharedContent"), dict)):
            return obj
        for v in obj.values():
            found = _octane_conversation_obj(v, _depth + 1)
            if found is not None:
                return found
    return None


def octane_to_conversation(obj: Any) -> dict | None:
    """Octane page state -> the linear_conversation shape parse_payload reads.

    Returns None when the shape is absent. Raises CgseError when the shape is
    present but cannot be shown complete.
    """
    conv = _octane_conversation_obj(obj)
    if conv is None:
        return None
    msgs = [m for m in conv["messages"] if isinstance(m, dict)]
    shared = conv.get("sharedContent") or {}

    problems = []
    if not msgs:
        problems.append("message list is empty")
    if any(not isinstance(m.get("content"), str) or not m.get("id") or not m.get("role")
           for m in msgs):
        problems.append("a message lacks id, role or string content")
    want_users = conv.get("userMessageCount")
    got_users = sum(1 for m in msgs if m.get("role") == "user")
    if not isinstance(want_users, int) or want_users != got_users:
        problems.append(f"userMessageCount={want_users!r} but {got_users} user messages shipped")
    last_id = msgs[-1].get("id") if msgs else None
    for label, leaf in (("sharedContent.lastMessageId", shared.get("lastMessageId")),
                        ("parentMessageId", conv.get("parentMessageId"))):
        if leaf is not None and leaf != last_id:
            problems.append(f"{label}={leaf!r} is not the last shipped message {last_id!r}")
    if shared.get("lastMessageId") is None and conv.get("parentMessageId") is None:
        problems.append("no leaf id to verify the list against")
    if problems:
        raise CgseError("extract", "octane_incomplete",
                        "octane conversation payload found but its completeness could not be established",
                        {"problems": problems, "messages_seen": len(msgs)})

    nodes = []
    for m in msgs:
        parts: list = [m["content"]] if m["content"] else []
        # Uploads are masked on public shares: the bytes are not there to
        # export. Label each one rather than letting the turn read as empty.
        for kind in m.get("maskedUploads") or []:
            parts.append({"content_type": f"masked_upload:{kind}"})
        nodes.append({
            "id": m["id"],
            "message": {
                "id": m["id"],
                "author": {"role": m["role"]},
                "create_time": None,
                "content": {"content_type": "text", "parts": parts},
                "metadata": {},
            },
        })
    created = shared.get("originalCreatedAt")
    return {
        "title": conv.get("title") or shared.get("title"),
        "create_time": (created / 1000.0) if isinstance(created, (int, float)) else None,
        "conversation_id": (shared.get("source") or {}).get("id"),
        "linear_conversation": nodes,
    }


def scan_scripts_for_payload(script_texts: Iterable[str]) -> dict | None:
    """Second capture route: the hydration payload embedded in a <script> tag."""
    script_texts = list(script_texts)
    for text in script_texts:
        if not text or not all(k in text for k in OCTANE_MARKERS):
            continue
        try:
            obj = json.loads(text)
        except (ValueError, TypeError):
            continue
        found = octane_to_conversation(obj)
        if found is not None:
            return found
    for text in script_texts:
        if not text or not any(k in text for k in PAYLOAD_KEYS):
            continue
        # Whole-script JSON (e.g. __NEXT_DATA__).
        try:
            obj = json.loads(text)
        except (ValueError, TypeError):
            obj = None
        if obj is not None:
            found = find_conversation(obj)
            if found is not None:
                return found
        # Assignment forms: window.__X = {...};  — take the widest brace span
        # and let the JSON parser reject anything that is not actually JSON.
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                obj = json.loads(text[start : end + 1])
            except (ValueError, TypeError):
                continue
            found = find_conversation(obj)
            if found is not None:
                return found
    return None


# ---------------------------------------------------------------- parse

TEXTUAL_CONTENT_TYPES = {"text", "multimodal_text", "code", "execution_output", "thoughts",
                         "reasoning_recap", "system_error", "tether_quote", "tether_browsing_display"}


def _linear_nodes(conv: dict) -> list[dict]:
    """The ordered message nodes on the conversation's visible path."""
    lin = conv.get("linear_conversation")
    if isinstance(lin, list) and lin:
        return [n for n in lin if isinstance(n, dict)]

    mapping = conv.get("mapping")
    if not isinstance(mapping, dict) or not mapping:
        raise CgseError("parse", "no_nodes", "conversation payload carried neither linear_conversation nor mapping")

    # Walk parent links up from current_node, then reverse — this is the path
    # the share page itself displays.
    current = conv.get("current_node")
    if not current:
        leaves = [k for k, v in mapping.items()
                  if isinstance(v, dict) and not v.get("children")]
        current = leaves[-1] if leaves else None
    if not current or current not in mapping:
        raise CgseError("parse", "no_current_node", "mapping present but no usable current_node to linearize from")

    chain: list[dict] = []
    seen: set[str] = set()
    node_id = current
    while node_id and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        node = mapping[node_id]
        if isinstance(node, dict):
            chain.append(node)
        node_id = node.get("parent") if isinstance(node, dict) else None
    chain.reverse()
    return chain


def _part_to_markdown(part) -> tuple[str, str | None]:
    """Render one content part. Returns (text, placeholder_kind_or_None).

    A dict part is not automatically non-text. Voice turns arrive as
    `audio_transcription` dicts whose `text` field IS the spoken words — the
    entire reason this tool exists — so any part carrying real text is rendered
    as text. Only a part with no text to give becomes a labelled placeholder,
    and it is labelled rather than dropped.
    """
    if isinstance(part, str):
        return part, None
    if isinstance(part, dict):
        for key in ("text", "transcript", "content", "result"):
            val = part.get(key)
            if isinstance(val, str) and val.strip():
                return val, None
        ptype = part.get("content_type") or part.get("type") or "unknown"
        ident = part.get("asset_pointer") or part.get("file_id") or part.get("id") or ""
        return f"[non-text part: {ptype}{(' ' + str(ident)) if ident else ''}]", str(ptype)
    return f"[non-text part: {type(part).__name__}]", type(part).__name__


def _thoughts_to_markdown(content: dict) -> str:
    out = []
    for th in content.get("thoughts") or []:
        if not isinstance(th, dict):
            continue
        summary = (th.get("summary") or "").strip()
        body = (th.get("content") or "").strip()
        if summary and body:
            out.append(f"**{summary}**\n\n{body}")
        elif summary or body:
            out.append(summary or body)
    return "\n\n".join(out)


# Extractors for the content types this build knows. A type absent here is not
# guessed at — it becomes a labelled placeholder and is counted, so the gap is
# visible in the file rather than silently empty.
def _content_to_markdown(content: dict) -> tuple[str, list[str]]:
    ctype = content.get("content_type", "text")
    placeholders: list[str] = []
    chunks: list[str] = []

    parts = content.get("parts")
    if isinstance(parts, list) and parts:
        for part in parts:
            text, kind = _part_to_markdown(part)
            if kind:
                placeholders.append(kind)
            if text:
                chunks.append(text)
    elif ctype == "thoughts":
        body = _thoughts_to_markdown(content)
        if body:
            chunks.append(body)
    else:
        known = [k for k in ("text", "result", "content", "model_set_context", "summary")
                 if isinstance(content.get(k), str)]
        filled = [k for k in known if content[k].strip()]
        if filled:
            chunks.append(content[filled[0]])
        elif known:
            # The field this type carries exists and is empty. That is an empty
            # message, not an unrenderable one — calling it unrendered would
            # report a capability gap where the source simply had nothing.
            pass
        else:
            placeholders.append(ctype)
            chunks.append(f"[unrendered content_type: {ctype}]")

    body = "\n\n".join(c for c in chunks if c)
    if ctype in ("code", "execution_output") and body.strip():
        lang = content.get("language") or ""
        body = f"```{lang}\n{body}\n```"
    return body.strip(), placeholders


def _message_text(msg: dict) -> tuple[str, list[str]]:
    content = msg.get("content")
    if not isinstance(content, dict):
        return "", []
    return _content_to_markdown(content)


def _attachment_manifest(meta: dict) -> str:
    """Names of files the user attached to this message.

    Folded into the turn's CONTENT at parse time, not bolted on at render, so
    the round-trip check verifies it like any other text. And because a message
    carrying ten files is not an empty message — treating it as one dropped whole
    turns out of the transcript while reporting them as "empty content", which
    described the bug rather than the conversation.

    Names only. Size and mime are metadata, and a baf pays for metadata on every
    future read.
    """
    atts = meta.get("attachments")
    if not isinstance(atts, list) or not atts:
        return ""
    names = []
    for a in atts:
        if isinstance(a, dict):
            name = a.get("name") or a.get("id")
        else:
            name = None
        if name:
            names.append(str(name))
    if not names:
        return ""
    return "**Attached:** " + "\n".join(names)


def parse_payload(conv: dict) -> dict:
    """Payload -> {meta, turns, excluded, offpath_nodes}.

    Excluded turns are itemized with a reason rather than filtered away. A
    filter that leaves no trace is indistinguishable from a parser that lost
    data, which is the exact confusion this tool exists to remove.
    """
    nodes = _linear_nodes(conv)
    if not nodes:
        raise CgseError("parse", "empty_conversation", "conversation payload linearized to zero nodes")

    turns: list[dict] = []
    excluded: list[dict] = []

    for node in nodes:
        node_id = node.get("id") or (node.get("message") or {}).get("id") or ""
        msg = node.get("message")
        if not isinstance(msg, dict):
            excluded.append({"id": node_id, "reason": "node carries no message (root or placeholder)"})
            continue

        role = ((msg.get("author") or {}).get("role")) or "unknown"
        meta = msg.get("metadata") or {}

        if meta.get("is_visually_hidden_from_conversation"):
            excluded.append({"id": node_id, "role": role, "reason": "flagged hidden from conversation by source"})
            continue

        body, placeholders = _message_text(msg)

        manifest = _attachment_manifest(meta)
        if manifest:
            body = f"{manifest}\n\n{body}" if body else manifest

        if role == "system" and not body:
            excluded.append({"id": node_id, "role": role, "reason": "empty system message"})
            continue
        if not body:
            excluded.append({"id": node_id, "role": role, "reason": "message rendered to empty content"})
            continue

        turns.append({
            "id": node_id,
            "role": role,
            "author_name": (msg.get("author") or {}).get("name"),
            "create_time": msg.get("create_time"),
            "body": body,
            "placeholders": placeholders,
            "recipient": msg.get("recipient"),
        })

    mapping = conv.get("mapping")
    offpath = 0
    if isinstance(mapping, dict) and mapping:
        onpath = {n.get("id") for n in nodes if isinstance(n, dict) and n.get("id")}
        offpath = max(0, len([k for k in mapping if k not in onpath]))

    meta = {
        "title": conv.get("title") or "untitled conversation",
        "create_time": conv.get("create_time"),
        "update_time": conv.get("update_time"),
        "conversation_id": conv.get("conversation_id") or conv.get("id"),
        "model": (conv.get("default_model_slug") or conv.get("model")),
    }

    return {
        "meta": meta,
        "turns": turns,
        "excluded": excluded,
        "linear_node_count": len(nodes),
        "offpath_nodes": offpath,
    }

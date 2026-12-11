"""Decoder for the React Router streaming payload the share page ships.

The page is a React Router app, not Next.js. Its loader data arrives inside
`window.__reactRouterContext.streamController.enqueue("...")` calls as a
turbo-stream document: ONE flat JSON array where every object and array holds
INDICES into that array rather than nested values.

    [ {"_1":2}, "loaderData", {...}, ... ]
      index 0     index 1      index 2

So index 0 is the root, an object whose key is the string at index 1 and whose
value is the thing at index 2. Rehydrating means walking those references.

Why decode it here rather than ask the page: the decoded object lives in the
router's internals, and reaching into a framework's private state is a
dependency on something nobody promised to keep. The wire format is at least
inspectable, and when it changes, nothing is found and the export hard-fails.
"""

from __future__ import annotations

import json
import re
import sys

ENQUEUE_RE = re.compile(r'streamController\.enqueue\(\s*("(?:[^"\\]|\\.)*")\s*\)', re.S)

# Negative slots are turbo-stream sentinels (undefined / null / NaN / +-Infinity
# / negative zero). None of them can carry conversation text, so they collapse to
# None rather than being modelled precisely.
_MAX_DEPTH = 200


def extract_enqueued(html: str) -> str:
    """Join every enqueued chunk in document order into the stream document."""
    out: list[str] = []
    for m in ENQUEUE_RE.finditer(html):
        try:
            out.append(json.loads(m.group(1)))
        except (ValueError, TypeError):
            continue
    return "".join(out)


def decode(document: str):
    """Rehydrate the flat array into ordinary Python values.

    Returns None when the document is not a turbo-stream payload — never a
    partial structure, so a caller cannot mistake a failed decode for thin data.
    """
    if not document:
        return None
    first_line = document.split("\n", 1)[0].strip()
    if not first_line.startswith("["):
        return None
    try:
        flat = json.loads(first_line)
    except ValueError:
        return None
    if not isinstance(flat, list) or not flat:
        return None

    memo: dict[int, object] = {}
    guard: set[int] = set()

    def resolve(idx, depth: int):
        if not isinstance(idx, int) or idx < 0 or idx >= len(flat):
            return None
        if idx in memo:
            return memo[idx]
        if depth > _MAX_DEPTH or idx in guard:
            return None  # cycle or pathological nesting
        guard.add(idx)
        try:
            raw = flat[idx]
            if isinstance(raw, dict):
                obj: dict = {}
                memo[idx] = obj
                for k, v in raw.items():
                    key = k[1:] if isinstance(k, str) and k.startswith("_") else k
                    try:
                        key_val = resolve(int(key), depth + 1)
                    except (TypeError, ValueError):
                        key_val = key
                    obj[key_val if isinstance(key_val, str) else str(key_val)] = resolve(v, depth + 1)
                return obj
            if isinstance(raw, list):
                arr: list = []
                memo[idx] = arr
                for v in raw:
                    arr.append(resolve(v, depth + 1))
                return arr
            memo[idx] = raw
            return raw
        finally:
            guard.discard(idx)

    old_limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(old_limit, 20000))
    try:
        return resolve(0, 0)
    except RecursionError:
        return None
    finally:
        sys.setrecursionlimit(old_limit)


def conversation_from_html(html: str):
    """html -> decoded root, or None. Shape searching is the caller's job."""
    return decode(extract_enqueued(html))

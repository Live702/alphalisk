"""Offline fixture suite: parse -> render -> reconcile, with no browser.

These fixtures ASSERT WHAT THE CHECKER MUST FIND. A reconciliation regression is
invisible unless something states the expected finding and fails when it
disappears — a check that silently stops checking looks exactly like a check
that passed.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cgse import extract, render, reconcile  # noqa: E402
from cgse.protocol import CgseError  # noqa: E402


def msg(mid, role, text, hidden=False, ctype="text"):
    return {
        "id": mid,
        "message": {
            "id": mid,
            "author": {"role": role},
            "create_time": 1.0,
            "content": {"content_type": ctype, "parts": [text]},
            "metadata": {"is_visually_hidden_from_conversation": hidden},
        },
    }


def linear_payload():
    return {"serverResponse": {"data": {
        "title": "Example Conversation",
        "linear_conversation": [
            {"id": "root", "message": None},
            msg("m1", "system", "", hidden=True),
            msg("m2", "user", "first user turn"),
            msg("m3", "assistant", "first assistant turn"),
            msg("m4", "user", "second user turn"),
            msg("m5", "assistant", "second assistant turn"),
        ],
    }}}


def mapping_payload():
    mapping = {
        "root": {"id": "root", "parent": None, "children": ["a1"], "message": None},
        "a1": {**msg("a1", "user", "mapped user"), "parent": "root", "children": ["a2"]},
        "a2": {**msg("a2", "assistant", "mapped assistant"), "parent": "a1", "children": []},
        "b9": {**msg("b9", "assistant", "abandoned branch"), "parent": "a1", "children": []},
    }
    return {"props": {"pageProps": {"conversation": {
        "title": "Mapping Shaped", "mapping": mapping, "current_node": "a2"}}}}


def run(name, fn):
    try:
        fn()
    except AssertionError as exc:
        print(f"FAIL {name}: {exc}")
        return False
    except Exception as exc:
        print(f"ERROR {name}: {type(exc).__name__}: {exc}")
        return False
    print(f"PASS {name}")
    return True


# ---------------------------------------------------------------- url scope

def test_url_scope():
    ok, sid = extract.parse_share_url("https://chatgpt.com/share/12345678-1234-1234-1234-123456789abc")
    assert sid == "12345678-1234-1234-1234-123456789abc", sid
    for bad in ["https://example.com/share/abc",
                "https://chatgpt.com/c/12345678-1234-1234-1234-123456789abc",
                "https://chatgpt.com/",
                "ftp://chatgpt.com/share/12345678-1234-1234-1234-123456789abc"]:
        try:
            extract.parse_share_url(bad)
        except CgseError:
            continue
        raise AssertionError(f"accepted an out-of-scope url: {bad}")


# ---------------------------------------------------------------- parse

def test_parse_linear():
    conv = extract.find_conversation(linear_payload())
    assert conv is not None, "wrapped payload not found"
    parsed = extract.parse_payload(conv)
    assert len(parsed["turns"]) == 4, parsed["turns"]
    assert len(parsed["excluded"]) == 2, parsed["excluded"]
    assert parsed["linear_node_count"] == 6, parsed["linear_node_count"]
    reasons = " ".join(e["reason"] for e in parsed["excluded"])
    assert "hidden" in reasons, reasons


def test_parse_mapping_and_branches():
    conv = extract.find_conversation(mapping_payload())
    parsed = extract.parse_payload(conv)
    assert len(parsed["turns"]) == 2, parsed["turns"]
    assert parsed["offpath_nodes"] == 1, parsed["offpath_nodes"]


# ---------------------------------------------------------------- render

def test_render_and_reconcile():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="https://chatgpt.com/share/SECRET",
                                      author_root="/mnt/c/Users/Someone/source/context/root")
    doc = rendered["markdown"]
    assert "{username}" in doc, "author root was not scrubbed"
    assert "**PII Exposure:** 0" in doc, "expected zero PII on a clean fixture"
    assert doc.startswith("**Interface:**"), doc[:40]
    assert rendered["filename"].endswith(f"_baf_{rendered['theme']}.md")
    assert len(rendered["theme"].split("-")) <= 8, rendered["theme"]
    report = reconcile.reconcile(parsed, rendered)
    assert all(v == "PASS" for v in report["checks"].values()), report
    assert report["turns_exported"] == 4 and report["turns_recovered"] == 4, report


def test_output_carries_no_housekeeping():
    """The work product is the transcript. Everything else goes to the caller."""
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="https://chatgpt.com/share/SECRET",
                                      author_root="/mnt/c/Users/Someone/source/context/root")
    doc = rendered["markdown"]
    for banned in ("cgse:turn", "```capture", "```excluded", "```exposure",
                   "SECRET", "chatgpt.com/share", "nodes on path", "excluded nodes"):
        assert banned not in doc, f"work product still carries housekeeping: {banned!r}"
    # and the same facts are still reachable, just not in the file
    diag = rendered["diagnostics"]
    assert diag["source"] == "https://chatgpt.com/share/SECRET"
    assert len(diag["excluded"]) == 2, diag["excluded"]


def test_share_urls_in_body_are_flagged_as_account_exposure():
    payload = {"linear_conversation": [
        msg("m1", "user", "see https://chatgpt.com/share/12345678-1234-1234-1234-123456789abc for that"),
        msg("m2", "assistant", "ok"),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    exp = rendered["exposure"]
    assert exp["account_count"] == 1, exp
    assert "12345678" in exp["account_tokens"][0], exp
    # verbatim is preserved — flagged, never rewritten
    assert "chatgpt.com/share/12345678" in rendered["markdown"]


def test_exposure_flags_not_rewrites():
    payload = {"linear_conversation": [
        msg("m1", "user", "email me at person@example.com from /mnt/c/Users/Someone/thing"),
        msg("m2", "assistant", "ok"),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    assert rendered["exposure"]["pii_count"] == 1, rendered["exposure"]
    assert rendered["exposure"]["machine_count"] == 1, rendered["exposure"]
    # verbatim: the transcript still carries the original text, unrewritten
    assert "person@example.com" in rendered["markdown"], "exposure scan rewrote the transcript"
    assert "**PII Exposure:** 1" in rendered["markdown"]


# ---------------------------------------------------------------- hard fail

def test_reconcile_hard_fails_on_dropped_turn():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    # Simulate the exact failure this tool exists to prevent: a plausible-looking
    # document that quietly lost a turn out of the middle. No marker is present
    # to make this easy — the round trip has to catch it from the prose alone.
    victim = parsed["turns"][2]
    label = render.ROLE_LABEL[victim["role"]]
    section = f"### {label}\n\n{victim['body']}\n\n"
    assert section in rendered["markdown"], "fixture did not locate the turn it meant to drop"
    rendered["markdown"] = rendered["markdown"].replace(section, "", 1)
    try:
        reconcile.reconcile(parsed, rendered)
    except CgseError as exc:
        assert exc.stage == "reconcile", exc.stage
        assert exc.detail["checks"]["roundtrip_count"] == "FAIL", exc.detail
        return
    raise AssertionError("reconcile passed a document that had lost a turn")


def test_reconcile_hard_fails_on_altered_body():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    rendered["markdown"] = rendered["markdown"].replace("first assistant turn",
                                                        "first assistant turn (edited)", 1)
    try:
        reconcile.reconcile(parsed, rendered)
    except CgseError as exc:
        assert exc.detail["checks"]["roundtrip_bodies"] == "FAIL", exc.detail
        return
    raise AssertionError("reconcile passed a document whose text had changed")


def test_reconcile_hard_fails_on_unaccounted_node():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    parsed["linear_node_count"] += 3          # a node the parser never saw
    try:
        reconcile.reconcile(parsed, rendered)
    except CgseError as exc:
        assert exc.detail["checks"]["accounting"] == "FAIL", exc.detail
        return
    raise AssertionError("reconcile passed a conversation with unaccounted nodes")


def test_no_payload_shape_raises():
    assert extract.find_conversation({"unrelated": {"stuff": [1, 2, 3]}}) is None


def test_author_absent_is_declared_not_invented():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    assert "**Author:** &&&tbd&&&" in rendered["markdown"], "absent author was invented"
    assert "**Machine Exposure:** 0" in rendered["markdown"], rendered["exposure"]


def test_author_root_counts_toward_machine_exposure():
    parsed = extract.parse_payload(extract.find_conversation(linear_payload()))
    rendered = render.render_document(parsed, source_url="u",
                                      author_root="/mnt/c/Users/Someone/source/context/root")
    doc = rendered["markdown"]
    assert "**Machine Exposure:** 1" in doc, "header machine token was not counted"
    assert "Author root path" in doc, "the surviving token was not named"
    assert rendered["exposure"]["machine_count"] == 1, rendered["exposure"]


def test_empty_known_content_is_empty_not_unrendered():
    payload = {"linear_conversation": [
        msg("m1", "user", "real turn"),
        {"id": "m2", "message": {"id": "m2", "author": {"role": "system"},
                                 "content": {"content_type": "model_editable_context",
                                             "model_set_context": ""},
                                 "metadata": {}}},
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    assert len(parsed["turns"]) == 1, parsed["turns"]
    assert len(parsed["excluded"]) == 1, parsed["excluded"]
    assert "unrendered" not in parsed["excluded"][0]["reason"], parsed["excluded"]


def test_audio_transcription_renders_as_speech():
    payload = {"linear_conversation": [
        {"id": "v1", "message": {"id": "v1", "author": {"role": "user"}, "metadata": {},
                                 "content": {"content_type": "multimodal_text", "parts": [
                                     {"content_type": "audio_transcription",
                                      "text": " Can you hear me", "direction": "in"}]}}},
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    assert len(parsed["turns"]) == 1, parsed["turns"]
    assert parsed["turns"][0]["body"].strip() == "Can you hear me", parsed["turns"][0]
    assert not parsed["turns"][0]["placeholders"], "spoken words were marked non-text"


def test_crlf_bodies_survive_the_round_trip():
    """Pasted terminal output carries CRLF. Verbatim means it stays, and the
    check must compare it rather than normalise it away."""
    payload = {"linear_conversation": [
        msg("m1", "user", "line one\r\n  line two\r\n\r\n  line three"),
        msg("m2", "assistant", "ok"),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    assert "\r\n" in rendered["markdown"], "CRLF was rewritten in the work product"
    report = reconcile.reconcile(parsed, rendered)
    assert report["checks"]["roundtrip_bodies"] == "PASS", report


def attach(mid, role, text, names):
    n = msg(mid, role, text)
    n["message"]["metadata"]["attachments"] = [
        {"name": nm, "id": f"file_{i}", "mime_type": "text/markdown", "size": 10}
        for i, nm in enumerate(names)
    ]
    return n


def test_attachment_names_are_retained():
    payload = {"linear_conversation": [
        attach("m1", "user", "say seen", ["spec_one.md", "00_README(2).md"]),
        msg("m2", "assistant", "Seen."),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    body = parsed["turns"][0]["body"]
    assert "**Attached:**" in body, body
    assert "spec_one.md" in body and "00_README(2).md" in body, body
    assert body.rstrip().endswith("say seen"), "the user's words should follow the manifest"
    # names must not cost metadata bloat
    assert "text/markdown" not in body and "file_0" not in body, body


def test_attachment_only_message_is_not_dropped_as_empty():
    """A message carrying ten files is not an empty message."""
    payload = {"linear_conversation": [
        attach("m1", "user", "", ["a.md", "b.md", "c.md"]),
        msg("m2", "assistant", "Seen."),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    assert len(parsed["turns"]) == 2, parsed["excluded"]
    assert "a.md" in parsed["turns"][0]["body"], parsed["turns"][0]
    assert not parsed["excluded"], parsed["excluded"]


def test_manifest_survives_the_round_trip():
    payload = {"linear_conversation": [
        attach("m1", "user", "say seen", ["spec_one.md", "spec_two.md"]),
        msg("m2", "assistant", "Seen."),
    ]}
    parsed = extract.parse_payload(extract.find_conversation(payload))
    rendered = render.render_document(parsed, source_url="u", author_root="")
    assert "spec_one.md" in rendered["markdown"]
    report = reconcile.reconcile(parsed, rendered)
    assert all(v == "PASS" for v in report["checks"].values()), report


FAKE_SHARE = "00000000-0000-4000-8000-000000000000"


def octane_script(msgs, user_count=None, last_id=None):
    """A minimal __WEB_MOBILE_DATA__ script body in the late-2026 octane shape."""
    import json
    users = sum(1 for m in msgs if m["role"] == "user")
    last = msgs[-1]["id"] if msgs else None
    return json.dumps({
        "kind": "conversation",
        "conversationState": {"messages": msgs[-1:], "userMessageCount": users},
        "conversation": {
            "title": "Octane Shaped",
            "messages": msgs,
            "parentMessageId": last if last_id is None else last_id,
            "userMessageCount": users if user_count is None else user_count,
            "sharedContent": {"lastMessageId": last if last_id is None else last_id,
                              "originalCreatedAt": 1700000000000.0,
                              "source": {"id": FAKE_SHARE, "kind": "conversation"},
                              "title": "Octane Shaped"},
        },
    })


def octane_msgs():
    return [
        {"id": "o1", "role": "user", "content": "hello there", "maskedUploads": None},
        {"id": "o2", "role": "assistant", "content": "General Kenobi\\:", "maskedUploads": None,
         "source": {"messageId": "o2", "markdown": ""}},
        {"id": "o3", "role": "user", "content": "", "maskedUploads": ["image"]},
        {"id": "o4", "role": "assistant", "content": "Seen.", "maskedUploads": None},
    ]


def test_octane_page_shape_parses_and_reconciles():
    scripts = ['{"unrelated": 1}', "var x = 1;", octane_script(octane_msgs())]
    conv = extract.find_conversation(extract.scan_scripts_for_payload(scripts))
    assert conv is not None, "octane payload not found"
    parsed = extract.parse_payload(conv)
    assert parsed["meta"]["title"] == "Octane Shaped", parsed["meta"]
    assert [t["role"] for t in parsed["turns"]] == ["user", "assistant", "user", "assistant"], parsed
    assert parsed["turns"][1]["body"] == "General Kenobi\\:", "content was not taken verbatim"
    assert "masked_upload:image" in parsed["turns"][2]["body"], "masked upload not labelled"
    assert not parsed["excluded"], parsed["excluded"]
    rendered = render.render_document(parsed, source_url="u", author_root="")
    report = reconcile.reconcile(parsed, rendered)
    assert all(v == "PASS" for v in report["checks"].values()), report


def test_octane_short_list_hard_fails():
    for kwargs in ({"user_count": 3}, {"last_id": "o9"}):
        try:
            extract.scan_scripts_for_payload([octane_script(octane_msgs(), **kwargs)])
        except CgseError as exc:
            assert exc.code == "octane_incomplete", exc.code
            continue
        raise AssertionError(f"short octane list was accepted ({kwargs})")


TESTS = [
    ("url scope guard", test_url_scope),
    ("parse linear payload", test_parse_linear),
    ("parse mapping + off-path branches", test_parse_mapping_and_branches),
    ("render + reconcile clean", test_render_and_reconcile),
    ("output carries no housekeeping", test_output_carries_no_housekeeping),
    ("share urls in body flagged as account exposure", test_share_urls_in_body_are_flagged_as_account_exposure),
    ("exposure flags, never rewrites", test_exposure_flags_not_rewrites),
    ("HARD FAIL on a dropped turn", test_reconcile_hard_fails_on_dropped_turn),
    ("HARD FAIL on an altered body", test_reconcile_hard_fails_on_altered_body),
    ("CRLF bodies survive the round trip", test_crlf_bodies_survive_the_round_trip),
    ("HARD FAIL on unaccounted nodes", test_reconcile_hard_fails_on_unaccounted_node),
    ("unknown payload shape yields nothing", test_no_payload_shape_raises),
    ("absent author declared, not invented", test_author_absent_is_declared_not_invented),
    ("author root counts as machine exposure", test_author_root_counts_toward_machine_exposure),
    ("empty known content is empty, not unrendered", test_empty_known_content_is_empty_not_unrendered),
    ("voice turns render as speech", test_audio_transcription_renders_as_speech),
    ("attachment names retained", test_attachment_names_are_retained),
    ("attachment-only message not dropped", test_attachment_only_message_is_not_dropped_as_empty),
    ("manifest survives the round trip", test_manifest_survives_the_round_trip),
    ("octane page shape parses + reconciles", test_octane_page_shape_parses_and_reconciles),
    ("HARD FAIL on a short octane list", test_octane_short_list_hard_fails),
]

if __name__ == "__main__":
    results = [run(n, f) for n, f in TESTS]
    passed, total = sum(results), len(results)
    print(f"\n{passed}/{total} passed")
    raise SystemExit(0 if passed == total else 1)

"""Tests for tools/build_paper_draft.py (the assembled paper draft)."""
import importlib.util
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_paper_draft", ROOT / "tools" / "build_paper_draft.py")
bpd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bpd)

ALL_IDS = bpd.WORDING_IDS + bpd.SECTION2_IDS + list(bpd.NEW_CHANGES)


@pytest.fixture(scope="module")
def draft():
    return bpd.build()


def body(text):
    return text.split("\n# REFERENCES\n")[0]


def test_draft_is_up_to_date(draft):
    assert bpd.OUT.read_text(encoding="utf-8") == draft


def test_every_change_is_marked_in_the_text(draft):
    text = draft.split("# Change log of this draft")[0]
    for cid in bpd.SUPERSEDED:
        assert f"**[Δ {cid}]**" not in text, cid  # its text was replaced as a whole
    for cid in [c for c in ALL_IDS if c not in bpd.SUPERSEDED]:
        assert f"**[Δ {cid}]**" in text, cid
    # W9 changes two sentences of one bullet; R1 adds two bullets; every other change is marked once.
    counts = {cid: text.count(f"**[Δ {cid}]**") for cid in ALL_IDS if cid not in bpd.SUPERSEDED}
    assert counts.pop("W9") == 2 and counts.pop("R1") == 2
    assert set(counts.values()) == {1}


def test_change_log_lists_every_change(draft):
    log = draft.split("# Change log of this draft")[1]
    for cid in ALL_IDS:
        assert re.search(rf"^\| {cid} \|", log, flags=re.M), cid


def test_old_proposal_passages_are_gone(draft):
    for old in ("She [21]", "tightly coupled", "unified agentic framework", "achieves high task completion", "metrics.Large",
                "short-term memory", "execution logs", "[1] – [2]", "MCP) compliance",
                "multiplicative- decrease"):
        assert old not in draft, old


def test_sections_in_order(draft):
    heads = re.findall(r"^# (.+)$", draft, flags=re.M)
    assert heads[1:] == ["I. INTRODUCTION", "II. RELATED WORKS", "III. METHODOLOGY", "IV. RESULTS",
                         "V. CONCLUSION", "REFERENCES", "APPENDICES",
                         "Change log of this draft (not part of the paper)"]


def test_no_author_notes_or_comments_in_the_paper(draft):
    text = draft.split("\n", 1)[1]  # the first line is the generated-file comment
    for note in ("<!--", "Notes for the authors", "Provenance (not part", "Review record",
                 "References added in this revision", "(assembled draft)", "[HF96]", "[RFC5681", "[SRE-SLO]",
                 "[BMBP09]"):
        assert note not in text, note


def test_citations_and_reference_list_match(draft):
    refs = draft.split("\n# REFERENCES\n")[1].split("\n# APPENDICES\n")[0]
    entries = [int(n) for n in re.findall(r"^\[(\d+)\] ", refs, flags=re.M)]
    assert entries == list(range(1, len(entries) + 1))
    cited = {int(n) for n in re.findall(r"\[(\d+)(?:, Sec\.[^\]]*)?\]", body(draft))}
    assert cited == set(entries)


def test_figures_exist(draft):
    images = re.findall(r"^!\[\]\(([^)]+)\)$", draft, flags=re.M)
    assert len(images) == 5
    for rel in images:
        assert (bpd.DOCS / rel).is_file(), rel
    assert "(`fig_" not in draft and "(`docs/evidence" not in draft


def test_replace_once_refuses_missing_or_repeated_text():
    with pytest.raises(bpd.PatchError):
        bpd.replace_once(["alpha beta"], "gamma", "x")
    with pytest.raises(bpd.PatchError):
        bpd.replace_once(["alpha beta", "beta"], "beta", "x")
    assert bpd.replace_once(["alpha beta", "gamma"], "beta", "x") == ["alpha x", "gamma"]


def test_insert_after_ignores_line_breaks_and_refuses_ambiguity():
    assert bpd.insert_after("a b\nc. d", "b c.", "NEW") == "a b\nc. NEW d"
    with pytest.raises(bpd.PatchError):
        bpd.insert_after("x. x.", "x.", "NEW")


def test_parse_patch_joins_hyphenated_line_breaks():
    text = "## R9. Title\n\n**Old:**\n> one multi-\n> word\n\n**New:**\n> - a\n>   b\n> - c\n"
    blocks = bpd.parse_patch(text, "##")
    assert blocks["R9"]["old"] == "one multi-word"
    assert blocks["R9"]["new"] == ["- a b", "- c"]

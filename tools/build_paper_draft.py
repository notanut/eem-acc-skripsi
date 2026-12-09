"""Assemble the full paper draft, docs/paper_draft.md, from its parts.

Sections I and II are the proposal's text (docs/paper_sources/proposal_I_II.txt) with the pending patches applied
mechanically and marked: the wording patch r3 (docs/section12_wording_patch.md, W1-W14) and the Section II patch r4
(docs/section2_patch.md, R1-R6), plus three changes first made in this draft (N1, R7a, R7b; texts below). Every
"Old" passage must occur exactly once when its change is applied, or the build stops. Section III is
docs/section3_revised.md, Section IV docs/chapter4.md, the Abstract and Section V docs/chapter5_abstract.md, the
appendices docs/appendices.md and the references docs/paper_references.md. Author notes (HTML comments, "Notes for
the authors", reference lists of the parts) are left out; the change log at the end lists every marked change.

Usage: python tools/build_paper_draft.py           # write docs/paper_draft.md
       python tools/build_paper_draft.py --check   # exit 1 if docs/paper_draft.md is out of date
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PROPOSAL = DOCS / "paper_sources" / "proposal_I_II.txt"
WORDING = DOCS / "section12_wording_patch.md"
SECTION2 = DOCS / "section2_patch.md"
SECTION3 = DOCS / "section3_revised.md"
CHAPTER4 = DOCS / "chapter4.md"
CHAPTER5 = DOCS / "chapter5_abstract.md"
APPENDICES = DOCS / "appendices.md"
REFERENCES = DOCS / "paper_references.md"
OUT = DOCS / "paper_draft.md"

# Citation keys of Sections III and IV and their numbers in docs/paper_references.md.
KEY_NUMBERS = {"RFC5681": 38, "HF96": 39, "SRE-SLO": 40, "BMBP09": 41}

# Order in which the patches are applied (W13 before R5, which appends to the sentence W13 writes).
WORDING_IDS = ["W1", "W2", "W3", "W4", "W5", "W12", "W6", "W7", "W8", "W9", "W10", "W11", "W13", "W14"]
SECTION2_IDS = ["R1", "R2", "R3", "R4", "R5", "R6"]

# Changes first made in this draft (not in an earlier patch file).
N1_TEXT = (
    "In a pre-registered evaluation, EEM was not shown to be non-inferior to an agent without memory when a 7B model "
    "met schema drift. ACC was the only tested method that kept a simulated shared API within its latency, "
    "call-success and overload limits in all eight loaded scenario cells, although a fixed window tuned for each "
    "scenario did slightly better in two of the four regimes. Under load, both agents solved more tasks with ACC than "
    "without a window, but the one pre-registered test was not significant, and for EEM a fixed window of 4 did at "
    "least as well (descriptive)."
)
N2_TEXT = (
    "The two problems are usually studied apart, although they meet in the same deployments, and one can mask the "
    "other: if rate and capacity limits are enforced before a call's arguments are validated, as we assume of API "
    "gateways, a changed interface can go unnoticed while the API is overloaded. In our simulator, which checks its "
    "limits first, the agents met 56.5–60.6 drift errors per run without a concurrency limit against 79.6–81.5 with "
    "ACC (Section IV-D3). We study two "
    "complementary components, each aimed at one problem, alone and together:"
)
# W4's new text is replaced as a whole by N2 (the user's decision of 2026-12-09); W4 stays in the change log.
SUPERSEDED = {"W4": "N2"}
R7A_ANCHOR = 'reported as HTTP 200 with an error body).'
R7A_TEXT = (
    "Renamed parameters, new required fields and moved operations overlap with the API modifications of ToolQA-D "
    "[32] (renamed APIs and parameters, new parameters, changed parameter formats), and type changes do so partly; "
    "enum value changes and silent errors are additions. Unlike SchemaShield-Lite [34], where the "
    "model is given the drifted interface, the agent here is given the old schema while the server enforces the new "
    "one, unless it calls the documentation tool."
)
R7B_ANCHOR = "than C0 [−1.28, 0.11], two-sided $p = 0.117$."
R7B_TEXT = (
    "This is in line with ReliabilityBench [35], in which simpler ReAct agents outperformed Reflexion agents under "
    "injected faults, although C1 retrieves reflections written on other tasks rather than on earlier trials of the "
    "same task, and RQ1 injects drift only."
)
NEW_CHANGES = {
    "N2": ("Introduction, contribution paragraph: motivates the joint study by \"overload hides drift\" instead of a "
           "\"unified framework\" (replaces W4)", "this draft (user's decision, second opinion Q4)"),
    "N1": ("Introduction, last paragraph: one sentence stating the findings (W6 asked for it after Section IV)",
           "this draft"),
    "R7a": ("Section IV-A1, schema drift: overlap with ToolQA-D [32] and difference from SchemaShield-Lite [34]",
            "section2_patch.md R7 (\"Section IV (setup)\")"),
    "R7b": ("Section IV-B3, C1 result: relation to ReliabilityBench [35]",
            "section2_patch.md R7 (\"Section IV/V (discussion)\")"),
}

FIGURES = {
    "fig_rq2_timeseries": "evidence/rq2_v2_analysis_2026-12-08/fig_rq2_timeseries.png",
    "fig_rq2_frontier": "evidence/rq2_v2_analysis_2026-12-08/fig_rq2_frontier.png",
    "fig_rq2_robustness": "evidence/rq2_v2_analysis_2026-12-08/fig_rq2_robustness.png",
    "docs/evidence/s35_results_2026-12-09/fig_rq1_position.png": "evidence/s35_results_2026-12-09/fig_rq1_position.png",
    "docs/evidence/s35_results_2026-12-09/fig_rq3_cells.png": "evidence/s35_results_2026-12-09/fig_rq3_cells.png",
}

HEADER = """<!-- Generated by tools/build_paper_draft.py; edit the parts, not this file. -->"""


class PatchError(ValueError):
    """A patch cannot be applied as written."""


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def marker(change_id: str) -> str:
    return f"**[Δ {change_id}]**"


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->\s*", "", text, flags=re.S)


# --- patch files -------------------------------------------------------------------------------------------------

def _quote_after(lines: list[str], start: int) -> list[str]:
    """The blockquote lines that follow line `start` (blank lines before the quote are skipped)."""
    i = start + 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    out = []
    while i < len(lines) and lines[i].startswith(">"):
        out.append(lines[i][1:].removeprefix(" "))
        i += 1
    return out


def _join(first: str, line: str) -> str:
    """Join a wrapped quote line; a line that ends in a hyphen after a letter continues the word."""
    first = first.rstrip()
    if re.search(r"[A-Za-z]-$", first):
        return first + line.strip()
    return first + " " + line


def _paragraphs(quote: list[str]) -> list[str]:
    """Quote lines -> paragraphs; a line starting with '- ' opens a new bullet, other lines continue."""
    paras: list[str] = []
    for line in quote:
        if line.startswith("- ") or not paras:
            paras.append(line)
        else:
            paras[-1] = _join(paras[-1], line)
    return [collapse(p) for p in paras]


def parse_patch(text: str, heading: str) -> dict[str, dict]:
    """{id: {"title", "old", "new"}} for each block headed `heading` + 'ID. title'."""
    blocks: dict[str, dict] = {}
    pattern = re.compile(rf"^{re.escape(heading)} ([WR]\d+)\. (.*)$")
    lines = text.splitlines()
    current = None
    for i, line in enumerate(lines):
        m = pattern.match(line)
        if m:
            current = {"title": m.group(2).strip(), "old": None, "new": None}
            blocks[m.group(1)] = current
            continue
        if line.startswith("#"):
            current = None
            continue
        if current is None:
            continue
        if line.startswith("**Old:**"):
            current["old"] = " ".join(_paragraphs(_quote_after(lines, i)))
        elif line.startswith("**New"):
            current["new"] = _paragraphs(_quote_after(lines, i))
    return blocks


# --- applying changes to a list of paragraphs --------------------------------------------------------------------

def replace_once(paras: list[str], old: str, new: str) -> list[str]:
    """Replace the single occurrence of `old` (whitespace-collapsed) in `paras`; refuse 0 or >1 occurrences."""
    hits = [(i, p.count(old)) for i, p in enumerate(paras) if old in p]
    total = sum(n for _, n in hits)
    if total != 1:
        raise PatchError(f"expected the old text once, found it {total} times: {old[:80]!r}")
    i = hits[0][0]
    out = list(paras)
    out[i] = out[i].replace(old, new)
    return out


def index_once(paras: list[str], needle: str) -> int:
    hits = [i for i, p in enumerate(paras) if needle in p]
    if len(hits) != 1:
        raise PatchError(f"expected one paragraph containing {needle!r}, found {len(hits)}")
    return hits[0]


def apply_wording(paras: list[str], blocks: dict[str, dict]) -> list[str]:
    for cid in WORDING_IDS:
        b = blocks[cid]
        old, new = b["old"], " ".join(b["new"])
        if "[...]" in old:
            old_parts = [collapse(s) for s in old.split("[...]")]
            new_parts = [collapse(s) for s in new.split("[...]")]
            if len(old_parts) != len(new_parts):
                raise PatchError(f"{cid}: [...] splits Old and New differently")
            for o, n in zip(old_parts, new_parts):
                paras = replace_once(paras, o, f"{n} {marker(cid)}")
        else:
            paras = replace_once(paras, old, f"{new} {marker(cid)}")
    return paras


def apply_section2(paras: list[str], blocks: dict[str, dict]) -> list[str]:
    paras = list(paras)
    # R1: two bullets after the A-MEM bullet.
    i = index_once(paras, "Agentic Memory Evolution:")
    paras[i + 1:i + 1] = [f"{b} {marker('R1')}" for b in blocks["R1"]["new"]]
    for cid in ("R2", "R3", "R4"):
        paras = replace_once(paras, blocks[cid]["old"], f"{' '.join(blocks[cid]['new'])} {marker(cid)}")
    # R5: append to the "Adaptive Rate Control & Microservices" bullet (after W13's DRACO/BLOC sentence).
    i = index_once(paras, "Adaptive Rate Control & Microservices:")
    paras[i] = f"{paras[i]} {' '.join(blocks['R5']['new'])} {marker('R5')}"
    # R6: a closing paragraph after the governance bullet.
    i = index_once(paras, "Agent Governance & Exchange Protocols:")
    paras.insert(i + 1, f"{' '.join(blocks['R6']['new'])} {marker('R6')}")
    return paras


def apply_n2(paras: list[str], blocks: dict[str, dict]) -> list[str]:
    w4 = f"{' '.join(blocks['W4']['new'])} {marker('W4')}"
    return replace_once(paras, w4, f"{N2_TEXT} {marker('N2')}")


def apply_n1(paras: list[str]) -> list[str]:
    return replace_once(paras, "(RQ4). Section II reviews", f"(RQ4). {N1_TEXT} {marker('N1')} Section II reviews")


def insert_after(text: str, anchor: str, insertion: str) -> str:
    """Insert ` insertion` after the single whitespace-insensitive occurrence of `anchor` in `text`."""
    pattern = r"\s+".join(re.escape(w) for w in anchor.split())
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise PatchError(f"expected the anchor once, found it {len(matches)} times: {anchor!r}")
    end = matches[0].end()
    return text[:end] + " " + insertion + text[end:]


# --- parts -------------------------------------------------------------------------------------------------------

def proposal_paragraphs() -> list[str]:
    lines = PROPOSAL.read_text(encoding="utf-8").splitlines()
    return [collapse(l) for l in lines if l.strip() and not l.startswith("[Proposal text")]


def sections_i_ii() -> str:
    paras = proposal_paragraphs()
    wording = parse_patch(WORDING.read_text(encoding="utf-8"), "###")
    paras = apply_wording(paras, wording)
    paras = apply_n2(paras, wording)
    paras = apply_section2(paras, parse_patch(SECTION2.read_text(encoding="utf-8"), "##"))
    paras = apply_n1(paras)
    out = []
    for p in paras:
        if re.fullmatch(r"(I|II)\. [A-Z ]+", p):
            out.append(f"# {p}")
        elif re.fullmatch(r"[A-C]\. [^.]+", p):
            out.append(f"## {p}")
        else:
            out.append(p)
    return "\n\n".join(out)


def number_keys(text: str) -> str:
    def repl(m: re.Match) -> str:
        return f"[{KEY_NUMBERS[m.group(1)]}{m.group(2) or ''}]"
    return re.sub(r"\[(" + "|".join(map(re.escape, KEY_NUMBERS)) + r")(, [^\]]*)?\]", repl, text)


def between(text: str, start: str, stop: str | None) -> str:
    i = text.index(start)
    j = text.index(stop, i) if stop else len(text)
    return text[i:j]


def section_iii() -> str:
    text = SECTION3.read_text(encoding="utf-8")
    text = between(text, "# III. METHODOLOGY", "### References added in this revision")
    text = strip_comments(text).rstrip()
    return number_keys(text.removesuffix("---").rstrip())


def add_figures(text: str) -> str:
    paras = text.split("\n\n")
    out = []
    for p in paras:
        if p.startswith("*Fig. "):
            m = re.search(r"\s*\(`([^`]+)`\)\s*$", p)
            if not m or m.group(1) not in FIGURES:
                raise PatchError(f"figure caption without a known figure: {p[:60]!r}")
            out.append(f"![]({FIGURES[m.group(1)]})")
            p = p[:m.start()]
        out.append(p)
    return "\n\n".join(out)


def section_iv() -> str:
    text = strip_comments(CHAPTER4.read_text(encoding="utf-8"))
    text = text.replace("# IV. RESULTS (assembled draft)", "# IV. RESULTS", 1)
    text = insert_after(text, R7A_ANCHOR, f"{R7A_TEXT} {marker('R7a')}")
    text = insert_after(text, R7B_ANCHOR, f"{R7B_TEXT} {marker('R7b')}")
    return number_keys(add_figures(text.strip()))


def abstract_and_v() -> tuple[str, str, list[str]]:
    text = CHAPTER5.read_text(encoding="utf-8")
    titles = re.findall(r"^\d\. \*\*(.+?)\*\*", between(text, "## Title options", "## Abstract"), flags=re.M | re.S)
    titles = [collapse(t) for t in titles]
    abstract = strip_comments(between(text, "## Abstract", "## V. Conclusion")).removeprefix("## Abstract").strip()
    conclusion = strip_comments(between(text, "## V. Conclusion", "## Notes for the authors")).strip()
    conclusion = conclusion.replace("## V. Conclusion", "# V. CONCLUSION", 1)
    return abstract, conclusion, titles


def appendices() -> str:
    text = strip_comments(APPENDICES.read_text(encoding="utf-8"))
    return "# APPENDICES\n\n" + between(text, "## Appendix A.", None).strip()


def references() -> str:
    text = strip_comments(REFERENCES.read_text(encoding="utf-8"))
    return "# REFERENCES\n\n" + text.split("\n## Entries\n", 1)[1].strip()


def change_log() -> str:
    wording = parse_patch(WORDING.read_text(encoding="utf-8"), "###")
    section2 = parse_patch(SECTION2.read_text(encoding="utf-8"), "##")
    rows = ["| Mark | Where | Source |", "|---|---|---|"]
    for cid in sorted(WORDING_IDS, key=lambda c: int(c[1:])):
        note = f" (superseded by {SUPERSEDED[cid]})" if cid in SUPERSEDED else ""
        rows.append(f"| {cid} | {wording[cid]['title']}{note} | section12_wording_patch.md r3 |")
    for cid in SECTION2_IDS:
        rows.append(f"| {cid} | {section2[cid]['title']} | section2_patch.md r4 |")
    for cid, (where, source) in NEW_CHANGES.items():
        rows.append(f"| {cid} | {where} | {source} |")
    return "\n".join(rows)


def build() -> str:
    abstract, conclusion, titles = abstract_and_v()
    other_titles = "; ".join(f"\"{t}\"" for t in titles[1:])
    front = f"""# {titles[0]}

> **Draft for review, not for submission.** Title: option 1 of {len(titles)} (others: {other_titles}). Author block:
> as in the proposal (left out here). In Sections I and II, **[Δ ID]** follows each passage that differs from the
> proposal; the IDs are listed in the change log at the end, and each patch file gives the old text and the reason.
> Sections III–V and the appendices are new or rewritten as a whole and are not marked, except R7a and R7b in
> Section IV. References [1]–[30] are the proposal's with the corrections of the reference check; [31]–[41] are new;
> renumber in order of first citation when formatting. The Abstract's last sentence ("We release ...") stays only if
> the repository is made public."""
    body = "\n\n".join([
        front,
        f"**Abstract**—{abstract}",
        sections_i_ii(),
        section_iii(),
        section_iv(),
        conclusion,
        references(),
        appendices(),
        "# Change log of this draft (not part of the paper)\n\n" + change_log(),
    ])
    return f"{HEADER}\n\n{body}\n"


def main(argv: list[str]) -> int:
    text = build()
    if "--check" in argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print(f"{OUT.relative_to(ROOT)} is out of date; run python tools/build_paper_draft.py")
            return 1
        print(f"{OUT.relative_to(ROOT)} is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({text.count(chr(10))} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_chapter4", ROOT / "tools" / "build_chapter4.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_chapter4_is_up_to_date():
    assert (ROOT / "docs" / "chapter4.md").read_text(encoding="utf-8") == mod.build()


def test_chapter4_has_all_sections_once_and_no_provenance():
    text = mod.build()
    for h in ("## A. Experimental Setup", "### 1) RQ1 and RQ3: LLM Agents", "### 2) RQ2: Simulated Server",
              "### 3) RQ3: LLM Agents on the Simulated Server",
              "## B. RQ1 Results", "## C. RQ2 Results", "## D. RQ3 Results",
              "## E. RQ4: Sensitivity to Hyperparameters", "## F. Limitations"):
        assert text.count(h) == 1, h
    assert "## Provenance" not in text and "## Review record" not in text


PROV = "## Provenance (not part of the paper text)"
REV = "## Review record (not part of the paper text)"


def test_paper_text_stops_before_provenance(tmp_path):
    p = tmp_path / "part.md"
    p.write_text(f"# title\n\nintro\n\n## X\n\nbody\n\n{PROV}\n\nsecret\n\n{REV}\n\nnotes\n", encoding="utf-8")
    assert mod.paper_text(p) == "## X\n\nbody\n"


def test_paper_text_refuses_a_section_after_provenance(tmp_path):
    import pytest
    p = tmp_path / "part.md"
    p.write_text(f"## X\n\nbody\n\n{PROV}\n\nsecret\n\n## Y. Late section\n\nlost\n", encoding="utf-8")
    with pytest.raises(ValueError, match="after the provenance"):
        mod.paper_text(p)


def test_paper_text_refuses_missing_or_double_provenance(tmp_path):
    import pytest
    for body in ("## X\n\nbody\n", f"## X\n\n{PROV}\n\n{PROV}\n"):
        p = tmp_path / "part.md"
        p.write_text(body, encoding="utf-8")
        with pytest.raises(ValueError, match="exactly one"):
            mod.paper_text(p)


def test_sections_in_order():
    text = mod.build()
    heads = ["## A. ", "## B. ", "## C. ", "## D. ", "## E. ", "## F. "]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)
    assert "## G. " not in text


def test_tables_and_figures_numbered_in_order_of_appearance():
    import re
    text = mod.build()
    romans = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    tables = re.findall(r"^\*Table ([IVX]+)\.", text, flags=re.M)
    assert tables == romans
    figs = re.findall(r"^\*Fig\. ([0-9])\.\*", text, flags=re.M)
    assert figs == ["1", "2", "3", "4", "5"]
    # first citations in the running text (captions and the generated comment excluded) follow the same order
    body = "\n".join(l for l in text.split("-->", 1)[1].splitlines() if not l.startswith(("*Table", "*Fig")))
    first_t, first_f = [], []
    for m in re.finditer(r"Tables? ([IVX]+(?:(?:\s*(?:,|and|–)\s*)[IVX]+)*)", body):
        first_t += [r for r in re.findall(r"[IVX]+", m.group(1)) if r not in first_t]
    for m in re.finditer(r"Figs?\. ([0-9](?:\s*(?:,|and|–)\s*[0-9])*)", body):
        first_f += [r for r in re.findall(r"[0-9]", m.group(1)) if r not in first_f]
    assert first_t == romans
    assert first_f == ["1", "2", "3", "4", "5"]


def test_no_reference_to_an_old_section():
    import re
    text = mod.build()
    assert not re.search(r"IV-G|IV-[B-F][89]", text)
    for ref in re.findall(r"IV-A([0-9]?)", text):
        assert ref in ("1", "2", "3"), ref

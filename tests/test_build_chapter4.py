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
    for h in ("## A. RQ2 Experimental Setup", "## B. RQ2 Results", "## C. RQ1 and RQ3 Experimental Setup",
              "## D. RQ1 Results", "## E. RQ3 Results", "## F. Limitations of RQ1 and RQ3",
              "## G. RQ4: Sensitivity to Hyperparameters"):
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
    heads = ["## A. ", "## B. ", "## C. ", "## D. ", "## E. ", "## F. ", "## G. "]
    pos = [text.index(h) for h in heads]
    assert pos == sorted(pos)

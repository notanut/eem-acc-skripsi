"""Tests for the 6-page IEEE version (docs/paper_ieee/, tools/build_ieee_paper.py)."""
import importlib.util
import pathlib
import re
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_ieee_paper", ROOT / "tools" / "build_ieee_paper.py")
bip = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bip)
TEX = bip.MAIN.read_text(encoding="utf-8")


def test_refs_tex_is_up_to_date():
    assert bip.REFS_OUT.read_text(encoding="utf-8") == bip.build_refs()


def test_references_follow_first_citation_and_all_resolve():
    keys = bip.cited_keys(TEX)
    refs = bip.REFS_OUT.read_text(encoding="utf-8")
    assert re.findall(r"\\bibitem\{(R\d+)\}", refs) == keys
    assert len(keys) == len(set(keys))


def test_unknown_citation_key_is_refused():
    with pytest.raises(ValueError, match="unknown citation"):
        bip.build_refs("\\cite{R3,R999}")


def test_every_ref_has_a_label_and_figures_exist():
    labels = set(re.findall(r"\\label\{([^}]+)\}", TEX))
    for ref in re.findall(r"\\ref\{([^}]+)\}", TEX):
        assert ref in labels, ref
    for fig in re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}", TEX):
        assert (bip.PAPER / fig).is_file(), fig


def test_every_number_comes_from_the_full_draft():
    """Guard against numbers that are not in the full draft (docs/paper_draft.md, built from Chapter IV)."""
    tex = re.sub(r"(?<!\\)%.*", "", TEX)
    tex = re.sub(r"\\(includegraphics|setlength|renewcommand)[^\n]*", "", tex)
    tex = re.sub(r"\\begin\{tabular\}\{[^}]*\}", "", tex)
    source = (ROOT / "docs" / "paper_draft.md").read_text(encoding="utf-8")
    nums = set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", tex))
    missing = sorted(n for n in nums if n not in source and not (n.isdigit() and int(n) < 10) and n != "11480")
    assert missing == []


def test_no_draft_markers_or_internal_ids():
    for bad in ("Δ", "[HF96]", "D208", "D209", "S3.4", "s35/", "TODO"):
        assert bad not in TEX, bad


@pytest.mark.skipif(shutil.which("pdfinfo") is None, reason="pdfinfo not installed")
def test_committed_pdf_fits_the_page_limit():
    pdf = bip.PAPER / "main.pdf"
    assert pdf.is_file()
    assert bip.pages(pdf) <= bip.MAX_PAGES


def test_to_latex_escapes_and_formats():
    s = bip.to_latex('A & B, "T_1 title," in *Venue*, 2025, doi: 10.1/x_y. [Online]. Available: https://a.b/c_d')
    assert r"A \& B" in s and r"``T\_1 title,''" in s and r"\emph{Venue}" in s and r"\url{https://a.b/c_d}" in s


def test_preprints_cite_the_arxiv_id_without_repeating_its_url():
    item = ("A. B, ``T,'' Jan. 2026, arXiv:2601.06112. [Online]. Available: "
            "\\url{https://arxiv.org/abs/2601.06112}")
    assert bip.drop_arxiv_url(item) == "A. B, ``T,'' Jan. 2026, arXiv:2601.06112."
    other = "C. D, ``U,'' 2018. [Online]. Available: \\url{https://example.org/x}"
    assert bip.drop_arxiv_url(other) == other                        # non-arXiv URLs stay
    mismatch = "E, ``V,'' arXiv:1111.11111. [Online]. Available: \\url{https://arxiv.org/abs/2222.22222}"
    assert bip.drop_arxiv_url(mismatch) == mismatch                  # only the same ID is dropped
    refs = bip.build_refs()
    assert "arxiv.org/abs" not in refs and refs.count("arXiv:") >= 7


def test_author_blocks_follow_the_university_format_without_emails():
    tex = bip.MAIN.read_text(encoding="utf-8")
    for name in ("Ashahra A Puspaanggraini", "Natasya F Josy", "Steven Noris", "Hidayaturrahman"):
        assert f"\\IEEEauthorblockN{{{name}}}" in tex
    assert tex.count("Computer Science Department\\\\School of Computer Science\\\\Bina Nusantara University") == 4
    assert "@" not in tex.split("\\maketitle")[0]
    # order is by contribution (decided by the authors), not alphabetical
    order = [tex.index(f"\\IEEEauthorblockN{{{n}}}") for n in
             ("Ashahra A Puspaanggraini", "Natasya F Josy", "Steven Noris", "Hidayaturrahman")]
    assert order == sorted(order)

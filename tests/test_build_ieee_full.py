"""Tests for tools/build_ieee_full.py (the full draft typeset in IEEE format)."""
import importlib.util
import pathlib
import re
import shutil

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_ieee_full", ROOT / "tools" / "build_ieee_full.py")
bif = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bif)
needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="pandoc not installed")


def test_cite_groups_handles_ranges_sections_and_leaves_intervals():
    out = bif.cite_groups("see [14]–[16], [38, Sec. 3.1] and [3]; CI [−1.28, 0.11]; [99]")
    assert "`\\cite{R14,R15,R16}`{=latex}" in out
    assert "`\\cite[Sec. 3.1]{R38}`{=latex}" in out
    assert "`\\cite{R3}`{=latex}" in out
    assert "[−1.28, 0.11]" in out and "[99]" in out          # not a reference: left alone


def test_headings_drop_manual_numbers():
    md = "# I. INTRODUCTION\n## A. Setup\n### 1) RQ1 and RQ3: LLM Agents\n"
    assert bif.headings(md, appendix=False).splitlines() == ["# Introduction", "## Setup", "### RQ1 and RQ3: LLM Agents"]
    assert bif.headings("## Appendix A. Redesign\n### Rules\n", appendix=True).splitlines() == ["# Redesign", "## Rules"]


def test_tables_and_figures_get_captions():
    md = "*Table V. A caption\nover two lines.*\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nNext paragraph.\n"
    out = bif.tables(md)
    assert "Table: A caption over two lines." in out and out.index("| 1 | 2 |") < out.index("Table:")
    assert "Next paragraph." in out


@needs_pandoc
def test_committed_tex_is_up_to_date_and_clean():
    tex = bif.build()
    assert (bif.OUT_DIR / "main.tex").read_text(encoding="utf-8") == tex
    for bad in ("[Δ", "Change log of this draft", "Draft for review", "Table: ", "<!--"):
        assert bad not in tex, bad
    cited = set(re.findall(r"\\bibitem\{(R\d+)\}", tex))
    used = {k for g in re.findall(r"\\cite(?:\[[^\]]*\])?\{([^}]*)\}", tex) for k in g.split(",")}
    assert used == cited
    for name in re.findall(r"\\includegraphics\[[^]]*\]\{(img/[^}]+)\}", tex):
        assert (bif.OUT_DIR / name).is_file(), name
    # all eleven result tables and both appendix tables are floats; all five figures are included
    assert tex.count("\\begin{table") == 13 and len(re.findall(r"\\includegraphics", tex)) == 5

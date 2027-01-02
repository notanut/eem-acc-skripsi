"""Guard for the bilingual study guide (docs/study-guide; HANDOFF working rule 12).

The guide must be renewed with every new code or spec change. These checks make the mechanical part fail loudly:
a new module, notebook, tool or experiment script that is not in chapter 09's map (in both languages), a chapter
that exists in one language only, or a broken relative link. The prose itself still needs a human (or Claude) to
update it.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
GUIDE = REPO / "docs" / "study-guide"
LANGS = ("en", "id")
MAP_FILE = {"en": "09-reference.md", "id": "09-referensi.md"}
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


def _chapters(lang: str) -> dict[str, Path]:
    return {p.name[:2]: p for p in sorted((GUIDE / lang).glob("[0-9][0-9]-*.md"))}


def _tracked(pattern: str) -> list[str]:
    """Files git knows or would add (tracked + untracked-not-ignored) matching `pattern`; filesystem glob outside a checkout."""
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", pattern], cwd=REPO, capture_output=True, text=True,
                             timeout=30, check=True).stdout.split()
        if out:
            return sorted(out)
    except (OSError, subprocess.SubprocessError):
        pass
    return sorted(p.relative_to(REPO).as_posix() for p in REPO.glob(pattern) if p.is_file())


def _must_be_mapped() -> list[str]:
    mods = [m for m in _tracked("src/eem_acc/*.py") + _tracked("src/eem_acc/**/*.py") if not m.endswith("__init__.py")]
    rest = (_tracked("notebooks/*.ipynb") + _tracked("tools/*.py") + _tracked("tools/**/*.py")
            + _tracked("experiments/*.py") + _tracked("experiments/**/*.py"))
    return sorted(set(mods + rest))


def _map_section(lang: str) -> str:
    """Only section 1 of chapter 09 (the map), so a path mentioned elsewhere in the chapter does not count."""
    text = (GUIDE / lang / MAP_FILE[lang]).read_text(encoding="utf-8")
    m = re.search(r"^## 1\..*?(?=^## 2\.)", text, flags=re.S | re.M)
    assert m, f"{lang}/{MAP_FILE[lang]} has no '## 1.' map section followed by '## 2.'"
    return m.group(0)


def test_both_languages_have_the_same_chapters():
    en, idn = _chapters("en"), _chapters("id")
    assert en, "no English chapters found"
    assert sorted(en) == sorted(idn), (sorted(en), sorted(idn))


@pytest.mark.parametrize("lang", LANGS)
def test_every_module_notebook_and_tool_is_in_the_map(lang):
    text = _map_section(lang)
    missing = [p for p in _must_be_mapped() if f"`{p}`" not in text]
    assert not missing, f"add these to {lang}/{MAP_FILE[lang]} (and update the chapters that explain them): {missing}"


@pytest.mark.parametrize("lang", LANGS)
def test_map_lists_no_deleted_module(lang):
    text = _map_section(lang)
    listed = set(re.findall(r"`((?:src/eem_acc|tools|experiments|notebooks|configs)/[\w/.-]+\.(?:py|ipynb|json))`", text))
    gone = sorted(p for p in listed if not (REPO / p).exists())
    assert not gone, f"{lang}/{MAP_FILE[lang]} lists modules that no longer exist: {gone}"


def test_relative_links_resolve():
    files = [GUIDE / "README.md"] + [p for lang in LANGS for p in _chapters(lang).values()]
    broken = []
    for f in files:
        for target in LINK_RE.findall(f.read_text(encoding="utf-8")):
            if "://" in target:
                continue
            if not (f.parent / target).resolve().exists():
                broken.append(f"{f.relative_to(REPO)} -> {target}")
    assert not broken, broken


def test_readme_indexes_every_chapter_and_has_a_sync_log():
    readme = (GUIDE / "README.md").read_text(encoding="utf-8")
    for lang in LANGS:
        for p in _chapters(lang).values():
            assert f"{lang}/{p.name}" in readme, f"README does not link {lang}/{p.name}"
    assert re.search(r"\|\s*\d{4}-\d{2}-\d{2}\s*\|\s*`[0-9a-f]{7,40}`", readme), "sync log row with a commit missing"

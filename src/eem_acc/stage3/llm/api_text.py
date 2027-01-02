"""Tokenizer and embedder for the API-model runs: DeepSeek's own tokenizer and the Qwen study's MiniLM.

Files are downloaded once at pinned revisions, checked against the sha256 values in `configs/api_run.json` and then used
offline. Nothing here needs a GPU or an API key.
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path


class SetupError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _download(url: str, dst: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as r, open(dst, "wb") as fh:
        while block := r.read(1 << 20):
            fh.write(block)


def ensure_files(spec: dict, folder: Path, download=_download, allow_download: bool = True) -> Path:
    """`spec` = {"repo", "revision", "files": {name: sha256}}. Returns the folder with every file present and verified."""
    folder = Path(folder) / f"{spec['repo'].split('/')[-1]}-{spec['revision'][:12]}"
    for name, sha in spec["files"].items():
        dst = folder / name
        if dst.is_file() and sha256_file(dst) == sha:
            continue
        if not allow_download:
            raise SetupError(f"{dst} is missing or changed; run: .venv\\Scripts\\python experiments/run_api.py setup")
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".part")
        download(f"https://huggingface.co/{spec['repo']}/resolve/{spec['revision']}/{name}", tmp)
        got = sha256_file(tmp)
        if got != sha:
            tmp.unlink()
            raise SetupError(f"{name} of {spec['repo']}: sha256 {got}, expected {sha}")
        os.replace(tmp, dst)
    return folder


class DeepSeekTokenizer:
    """Counts with the model's own tokenizer. `count_messages` adds the chat markers: 2 per message and 1 per prompt, which
    equals the prompt tokens Parasail billed in the pilot of 2 January 2027 (system + user prompts)."""

    def __init__(self, folder: Path, revision: str):
        import tokenizers
        tok = tokenizers.Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
        self._tok = tok.compile() if hasattr(tok, "compile") else tok          # tokenizers >= 1.0 encodes after compile()
        self.id = f"deepseek-{revision[:12]}-tokenizers{tokenizers.__version__}"

    def count(self, text: str) -> int:
        return len(self._tok.encode(text, add_special_tokens=False).ids) if text else 0

    def count_messages(self, messages: list[dict]) -> int:
        return sum(self.count(m["content"]) + 2 for m in messages) + 1

    def truncate(self, text: str, n: int) -> str:
        """A character prefix of at most n tokens, by binary search (as `LlamaTokenizer.truncate`)."""
        if n <= 0:
            return ""
        if self.count(text) <= n:
            return text
        lo, hi = 0, len(text)                              # count(text[:lo]) <= n < count(text[:hi])
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.count(text[:mid]) <= n:
                lo = mid
            else:
                hi = mid
        out = text[:lo].rstrip()
        while out and self.count(out) > n:                 # stripping can change how the end is tokenized
            out = out[:-1].rstrip()
        return out


def load_embedder(folder: Path, revision: str):
    """MiniLM on CPU, as in the Qwen study. The CPU code paths must be set before torch is first imported."""
    from .embed import CPU_PATHS_ENV, MiniLMEmbedder
    import sys
    if {k: os.environ.get(k) for k in CPU_PATHS_ENV} != CPU_PATHS_ENV:
        if "torch" in sys.modules:
            raise SetupError("torch was imported before the CPU settings of embed.CPU_PATHS_ENV were set")
        os.environ.update(CPU_PATHS_ENV)
    e = MiniLMEmbedder(revision, path=str(folder))
    if len(e.embed("probe")) != 384:
        raise SetupError("the embedder does not give 384 numbers")
    return e

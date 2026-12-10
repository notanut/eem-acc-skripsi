"""Build notebooks/07_rq1_followup.ipynb: the RQ1 follow-up arm DR on the Colab T4 (docs/rq1_followup_design.md).

Cells 0-6 are notebook 06's settings, setup (cell check D177, pinned commit), wheel, model, load and open cells, with
the session file `stage3/fu/fu_dr.json` and the session id `fu-dr`. Cell 7 stops unless the canary keeps S3.5's
platform epoch, replays a stored C0 test unit at this commit (identity check), then runs the 14 DR units (resumable).
Cell 8 writes the export (`stage3/fu/fu_dr_export.zip`), downloads it and ends the runtime.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import make_nb04 as NB4  # noqa: E402
import make_nb06 as NB6  # noqa: E402

MD_INTRO = """# 07 - RQ1 follow-up: the documentation-refresh arm DR (Stage 3)

Runs the arm DR of `docs/rq1_followup_design.md` on the 14 RQ1 test streams with the S3.5 platform (Qwen2.5-7B-Instruct
4-bit, the same wheel, sampling and embedder): C0 plus the current documentation of an operation after a
non-transient error on it. About 11-15 minutes per stream, so 3-4 GPU-hours in one or two Colab sessions; every
session continues where the last one stopped.

**Every session:** Runtime -> Change runtime type -> **T4 GPU**; open this notebook from the commit-pinned link in the
chat; **Run all**. Keep the tab open. If the runtime is lost, reconnect (T4) and Run all again.

Before the first DR unit the notebook replays one stored C0 test unit at this commit: it must reproduce its stored
result exactly (the DR code changed nothing for C0). It stops with a PAUSE line if that fails or if the canary says the
platform differs from S3.5's. At the end of each session the last cell downloads `fu_dr_export.zip` (also on Drive,
`Skripsi/stage3/fu/`): upload it to the chat once all 14 units are done (the progress line says so).

**Settings (cell 0)** change only when the chat says so."""

SETTINGS = NB6.SETTINGS.replace('CHAIN_FILE = "chain.json"', 'CHAIN_FILE = "fu_dr.json"')
assert 'CHAIN_FILE = "fu_dr.json"' in SETTINGS


def setup_cell() -> str:
    s = NB6.setup_cell()
    assert s.endswith(NB6.BLIND_RULE)
    s = s[: -len(NB6.BLIND_RULE)]
    reps = [('sess_file = Path(DRIVE_ROOT) / "stage3" / "s35" / CHAIN_FILE',
             'sess_file = Path(DRIVE_ROOT) / "stage3" / "fu" / CHAIN_FILE'),
            ('"notebooks" / "06_s35.ipynb"', '"notebooks" / "07_rq1_followup.ipynb"'),
            ("the S3.5 chain's pinned commit", "the follow-up's pinned commit"),
            ('OUT = ROOT / "s35"', 'OUT = ROOT / "fu"'),
            ('"the S3.5 chain was started at another commit', '"the follow-up was started at another commit')]
    for a, b in reps:
        assert s.count(a) >= 1, a
        s = s.replace(a, b)
    assert '"s35"' not in s and "06_s35" not in s, "an S3.5 path is left in the setup cell"
    return s


def open_cell() -> str:
    s = NB6.open_cell()
    for a, b in (('"S3.5 runs on the Colab T4 only"', '"the follow-up runs on the Colab T4 only"'),
                 ('session_id="s35"', 'session_id="fu-dr"')):
        assert a in s, a
        s = s.replace(a, b)
    return s


T_PARAMS = (("docs_wording", "W1"), ("k", 5), ("k_s", 3), ("theta_link", 0.65))   # the S3.5 T phase's RQ1 params

DR = """# 7) The DR units (docs/rq1_followup_design.md): platform epoch, identity check, then 14 units (re-run to continue)
from eem_acc.stage3 import s35 as S35
from eem_acc.stage3.llm import runner as R
from eem_acc.stage3.llm.cache import read_header
from eem_acc.stage3.llm.llama_backend import key_source_from_header, LlamaTokenizer
import hashlib
FU_PHASE = "fu-DR"
T_PARAMS = @T_PARAMS@
assert not IN_COLAB or os.path.ismount("/content/drive"), "Drive is not mounted (the session ended): Run all"
DR_STATE, DR_OUT = None, None
if REPIN or USER_DECISION:
    DR_STATE = "PAUSE: notebook 07 has no re-pin and no user decisions (design section 3): reset cell 0, ask in the chat"
elif STOP:
    DR_STATE = f"PAUSE: {STOP}"
elif SES.epoch != 0:                                     # design section 3: the platform must be S3.5's
    DR_STATE = f"PAUSE: the canary started epoch {SES.epoch} (the platform differs from S3.5's): ask in the chat"
else:
    try:
        VOCAB = Llama(model_path=str(MODEL_PATHS[0]), vocab_only=True, verbose=False)
        if not S.done("identity"):                       # one stored C0 test unit replays identically at this commit
            hits = sorted(p for p in (ROOT / "units").glob("s35-T-*/*-rq1-s2000-C0-p*.json")
                          if "discarded" not in p.name)
            if len(hits) != 1:
                raise RuntimeError(f"expected one stored C0 seed-2000 test unit, found {len(hits)}: ask in the chat")
            ph, uid = hits[0].parent.name, hits[0].stem
            ks = key_source_from_header(read_header(ROOT / "cache" / f"{uid}.jsonl"), VOCAB)
            ok = R.verify_replay(ROOT, ph, uid, ks, LlamaTokenizer(ks))
            S.save("identity", {"unit": uid, "ok": bool(ok), "commit": REPO_COMMIT})
        print("identity check (stored C0 unit replays at this commit):", S.data["identity"])
        if not S.data["identity"]["ok"]:
            DR_STATE = "PAUSE: the stored C0 unit does not replay identically at this commit: ask in the chat"
        else:
            units = [R.Unit(FU_PHASE, "rq1", "test", "rq1", seed, "DR", params=T_PARAMS) for seed in range(2000, 2014)]
            if not (ROOT / "plans" / f"{FU_PHASE}.json").exists():
                sha = {f: hashlib.sha256((Path(REPO_DIR) / f).read_bytes()).hexdigest()
                       for f in ("docs/rq1_followup_design.md", "experiments/analyze_rq1_followup.py")}
                R.write_plan(ROOT, FU_PHASE, units, version=1, frozen_commit=S.data["stamp"]["commit"],
                             meta={"design": "docs/rq1_followup_design.md", "sha256": sha})
            first = SES.runtime not in S.data.get("dr_runtimes", [])        # failed units: retried once per runtime
            if first:
                S.append("dr_runtimes", SES.runtime)
            DR_OUT = RUN.run_phase(FU_PHASE, retry_failed=first)
            DR_STATE = f"{DR_OUT['done']}/{DR_OUT['total']} DR units done, {DR_OUT['failed']} failed"
    except KeyboardInterrupt:
        DR_STATE = "INTERRUPTED (finished units are kept; Run all continues)"
    except Exception as e:
        print(">>>", S35.show_error(e, ROOT), "<<<")
        DR_STATE = f"ERROR: {type(e).__name__}: {e}"
print(">>>", DR_STATE, "<<<")"""

END = """# 8) End of session: export (all DR units finished so far), stop the heartbeat, download, end the runtime
import zipfile
from eem_acc.stage3.llm.ledger import summarise
assert not IN_COLAB or os.path.ismount("/content/drive"), "Drive is not mounted (the session ended): Run all"
try:
    if globals().get("SES") is not None:
        SES.close()
finally:
    pass
EXPORT = OUT / "fu_dr_export.zip"
files_ = sorted(p for p in (ROOT / "units" / "fu-DR").glob("*.json") if "discarded" not in p.name) \\
    if (ROOT / "units" / "fu-DR").exists() else []
with zipfile.ZipFile(EXPORT, "w", zipfile.ZIP_DEFLATED) as z:
    for p in files_:
        z.write(p, f"units/{p.name}")
    plan = ROOT / "plans" / "fu-DR.json"
    if plan.exists():
        z.write(plan, "plan.json")
    z.writestr("session.json", json.dumps({"state": globals().get("DR_STATE"), "commit": REPO_COMMIT,
                                           "identity": S.data.get("identity"), "n_units": len(files_),
                                           "gpu_hours_campaign": summarise(ROOT).get("gpu_hours")}, indent=1))
print(f"export: {EXPORT} ({len(files_)} of 14 DR units)")
if IN_COLAB:
    import shutil
    from google.colab import drive, files
    LOCAL = shutil.copy(EXPORT, "/content/fu_dr_export.zip")
    FLUSHED = False
    try:
        drive.flush_and_unmount()
        FLUSHED = True
    except Exception as e:
        print(f">>> Drive did not flush ({type(e).__name__}: {e}): wait a few minutes before ending the runtime <<<")
    files.download(LOCAL)
if IN_COLAB and RELEASE_RUNTIME and FLUSHED:
    time.sleep(20)
    from google.colab import runtime
    runtime.unassign()"""


def build() -> dict:
    wheel = NB4.s30_cell("Install llama-cpp-python")
    setup, opn = setup_cell(), open_cell()
    dr = DR.replace("@T_PARAMS@", repr(T_PARAMS))
    others = [MD_INTRO, setup, wheel, NB4.MODEL, NB4.LOAD, opn, dr, END]
    nb_version = hashlib.sha256(json.dumps([SETTINGS] + others).encode()).hexdigest()[:12]
    cells = [NB4.cell(MD_INTRO, "markdown"), NB4.cell(SETTINGS.replace("@NB_VERSION@", nb_version)), NB4.cell(setup),
             NB4.cell(wheel), NB4.cell(NB4.MODEL), NB4.cell(NB4.LOAD), NB4.cell(opn), NB4.cell(dr), NB4.cell(END)]
    return {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                                         "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 0}


if __name__ == "__main__":
    out = ROOT / "notebooks" / "07_rq1_followup.ipynb"
    out.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n")
    print(out)
